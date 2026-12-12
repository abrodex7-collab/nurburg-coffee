import hashlib
from collections import Counter
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Min, Q
from django.utils import timezone

from .models import Competition, Lap, LiveLap, SessionReport


PRACTICE_TYPES = ('P', 'FP')


def standings(competition):
    best_lap = Q(laps__valid=True)
    if competition.mode == Competition.Mode.TIME_ATTACK:
        best_lap &= (
            Q(laps__report__payload__sessionType__in=PRACTICE_TYPES)
            | Q(laps__report__payload__sessionType__isnull=True)
        )
    return (competition.entries.select_related('user')
            .annotate(best=Min('laps__time_ms', filter=best_lap))
            .filter(best__isnull=False).order_by('best', 'pk'))


def race_results(competition):
    """Rank eligible drivers in the order provided by the official race report."""
    reports = SessionReport.objects.filter(
        competition=competition, payload__sessionType='R',
    ).order_by('ends_at', 'pk')
    for report in reports:
        entries = {
            entry.steam_id: entry
            for entry in competition.entries.filter(joined_at__lte=report.ends_at).annotate(
                best=Min('laps__time_ms', filter=Q(laps__valid=True, laps__report=report)),
            )
        }
        late_drivers = set(Lap.objects.filter(report=report).values_list('entry_id', flat=True))
        rows = []
        seen = set()
        for place, line in enumerate(report.payload['sessionResult']['leaderBoardLines'], 1):
            lap_count = line.get('timing', {}).get('lapCount', 0)
            if not isinstance(lap_count, int) or lap_count < 1 or line.get('missingMandatoryPitstop'):
                continue
            for driver in line['car']['drivers']:
                steam_id = driver.get('playerId', '').removeprefix('S')
                entry = entries.get(steam_id)
                if (entry and steam_id not in seen
                        and (entry.joined_at <= report.starts_at or entry.pk in late_drivers)):
                    rows.append((place, entry, lap_count))
                    seen.add(steam_id)
        if rows:
            return rows
    return []


@transaction.atomic
def finalize(competition_id, *, automatic=False):
    competition = Competition.objects.select_for_update().filter(pk=competition_id).first()
    if competition is None:
        return False
    if competition.finalized_at:
        return True
    if competition.ends_at > timezone.now():
        if automatic:
            return False
        raise ValidationError('Соревнование ещё идёт.')
    reports = SessionReport.objects.filter(competition=competition)
    if competition.mode == Competition.Mode.TIME_ATTACK:
        reports = reports.filter(Q(payload__sessionType__in=PRACTICE_TYPES) | Q(payload__sessionType__isnull=True))
    if not reports.exists():
        if automatic:
            return False
        raise ValidationError('Сначала импортируйте отчёт ACC.')
    if competition.mode == Competition.Mode.RACE:
        placements = [(place, entry) for place, entry, _ in race_results(competition)]
        if not placements:
            if automatic:
                return False
            raise ValidationError('Нужен официальный отчёт гонки с результатами участников.')
    else:
        if automatic:
            from .live import unconfirmed_laps

            if unconfirmed_laps().filter(entry__competition=competition, valid=True).exists():
                return False
        placements = list(enumerate(standings(competition), 1))
    for place, entry in placements:
        entry.place = place
    competition.entries.bulk_update([entry for _, entry in placements], ['place'])
    competition.finalized_at = timezone.now()
    competition.save(update_fields=['finalized_at'])
    return True


@transaction.atomic
def import_report(competition_id, filename, starts_at):
    match = re.fullmatch(r'(\d{6}_\d{6})_(?:FP|P|Q|R)\.json', filename)
    if not match:
        raise ValidationError('Укажите имя отчёта ACC из папки results.')
    competition = Competition.objects.select_for_update().get(pk=competition_id)
    if competition.finalized_at:
        raise ValidationError('Итоги уже зафиксированы.')
    try:
        ends_at = timezone.make_aware(datetime.strptime(match[1], '%y%m%d_%H%M%S'))
        with (Path(settings.ACC_RESULTS_DIR) / filename).open('rb') as report_file:
            raw = report_file.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError
        payload = json.loads(raw)
        cars = {line['car']['carId']: line['car']['drivers']
                for line in payload['sessionResult']['leaderBoardLines']}
        if not isinstance(payload['laps'], list):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValidationError('Не удалось прочитать отчёт ACC.') from exc
    if competition.mode == Competition.Mode.TIME_ATTACK and payload.get('sessionType') not in PRACTICE_TYPES:
        raise ValidationError('В Time Attack можно импортировать только отчёт тренировки ACC (P или FP).')
    if payload.get('trackName') != competition.track:
        raise ValidationError(f'Для этого соревнования нужен отчёт с трассы {competition.get_track_display()}.')
    if not competition.starts_at <= starts_at < ends_at <= min(competition.ends_at, timezone.now()):
        raise ValidationError('Сессия должна целиком проходить в пределах соревнования.')
    digest = hashlib.sha256(raw).hexdigest()
    previous = SessionReport.objects.filter(digest=digest).first()
    if previous:
        if previous.competition_id != competition.pk:
            raise ValidationError('Отчёт уже относится к другому соревнованию.')
        return previous, 0

    report = SessionReport.objects.create(
        competition=competition, filename=filename, digest=digest,
        starts_at=starts_at, ends_at=ends_at, payload=payload,
    )
    laps = report_laps(report, cars)
    Lap.objects.bulk_create(laps)
    return report, len(laps)


def report_laps(report, cars=None):
    payload = report.payload
    if cars is None:
        cars = {line['car']['carId']: line['car']['drivers']
                for line in payload['sessionResult']['leaderBoardLines']}
    entries = {entry.steam_id: entry for entry in report.competition.entries.filter(joined_at__lte=report.ends_at)}
    live = LiveLap.objects.filter(
        entry__competition=report.competition, entry__joined_at__gt=report.starts_at,
        started_at__gte=report.starts_at - timedelta(seconds=30),
        started_at__lte=report.ends_at, finished_at__lte=report.ends_at + timedelta(seconds=30),
    )
    source = re.fullmatch(r'nurg-([0-9a-f]{32})', payload.get('metaData') or '')
    if source:
        live = live.filter(source=source[1])
    # For late entrants, the report lacks per-lap timestamps. Use recorded post-registration
    # crossings to limit how many occurrences of that exact lap may be imported.
    late_times = Counter(live.values_list('entry_id', 'time_ms'))
    laps = []
    for lap in reversed(payload['laps']):
        try:
            index = lap['driverIndex']
            if type(index) is not int or index < 0:
                raise ValueError
            steam_id = cars[lap['carId']][index]['playerId'].removeprefix('S')
            entry = entries.get(steam_id)
            time_ms = lap['laptime']
            if type(time_ms) is not int or not 0 < time_ms < 2147483647:
                continue
            if entry:
                key = (entry.pk, time_ms)
                if entry.joined_at > report.starts_at:
                    if not late_times[key]:
                        continue
                    late_times[key] -= 1
                laps.append(Lap(report=report, entry=entry, time_ms=time_ms,
                                sectors=lap.get('splits', []), valid=lap['isValidForBest'] is True))
        except (KeyError, TypeError, IndexError, ValueError, AttributeError) as exc:
            raise ValidationError('В отчёте не удалось определить гонщика или данные круга.') from exc
    return list(reversed(laps))
