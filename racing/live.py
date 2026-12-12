import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db.models import Exists, OuterRef
from django.utils import timezone as django_timezone

from .models import Competition, LiveLap, SessionReport, SteamAccount
from .results import race_results, standings

TRACK = re.compile(r'Track (\w+) was set and updated')
CONNECTION = re.compile(r'New connection request: id (\d+) .*?\bS([0-9]{17})\b')
CAR = re.compile(r'Creating new car connection: carId (\d+)')
DISCONNECT = re.compile(r'Removing dead connection (\d+)')
STINT = re.compile(r'Starting stint for car \d+ driver 0 at ([0-9.]+)')
LAP = re.compile(r'Lap carId (\d+), driverId (\d+), lapTime \d+:\d+:\d+, timestampMS ([0-9.]+),')
RESULT = re.compile(r'New laptime: (\d+) for carId (\d+) with lapstates:.*\(raw (\d+)\)')
MAX_LOG_BYTES = 16 * 1024 * 1024


def parse_live_laps(lines, include_invalid=False):
    track = ''
    cars = {}
    pending_connection = None
    stint_start = None
    session_start = None
    completed = None
    laps = []
    for line in lines:
        if match := TRACK.search(line):
            track = match[1]
        elif 'Resetting race weekend' in line:
            cars.clear()
            pending_connection = stint_start = session_start = completed = None
        elif match := CONNECTION.search(line):
            pending_connection = (match[1], match[2])
        elif match := CAR.search(line):
            if pending_connection:
                cars[match[1]] = pending_connection
                pending_connection = None
        elif match := DISCONNECT.search(line):
            cars = {car: owner for car, owner in cars.items() if owner[0] != match[1]}
        elif match := STINT.search(line):
            stint_start = float(match[1])
        elif 'Driver(s) detected, starting session' in line:
            session_start = stint_start
        elif match := LAP.search(line):
            completed = match.groups()
        elif match := RESULT.search(line):
            time_ms, car, flags = match.groups()
            if (completed and completed[:2] == (car, '0') and car in cars
                    and session_start is not None and 0 < int(time_ms) < 2147483647):
                lap = (track, cars[car][1], session_start, float(completed[2]), int(time_ms))
                if include_invalid:
                    laps.append((*lap, flags == '0'))
                elif flags == '0':
                    laps.append(lap)
            completed = None
    return laps


def read_live_laps(legacy_only=False):
    runtime = Path(settings.ACC_CONTROL_DIR)
    try:
        name = (runtime / 'current.log').read_text(encoding='ascii').strip()
    except (OSError, UnicodeError):
        name = ''
    if re.fullmatch(r'acc-[0-9a-f]{32}\.log', name):
        path = runtime / name
    elif settings.ACC_LIVE_LOG:
        path = Path(settings.ACC_LIVE_LOG)
    else:
        return None, []
    if legacy_only and path.with_suffix('.managed').is_file():
        return None, []
    return read_lap_log(path)


def read_lap_log(path, include_invalid=False):
    try:
        stat = path.stat()
        if not 0 < stat.st_size <= MAX_LOG_BYTES:
            return None, []
        started = datetime.fromtimestamp(stat.st_birthtime, timezone.utc)
        key = f'acc-live:{path.name}:{stat.st_birthtime}:{stat.st_mtime_ns}:{stat.st_size}:{include_invalid}'
        laps = cache.get(key)
        if laps is None:
            with path.open('rb') as stream:
                data = stream.read(MAX_LOG_BYTES + 1)
            if len(data) > MAX_LOG_BYTES:
                return None, []
            laps = parse_live_laps(data.decode('utf-8', errors='replace').splitlines(), include_invalid)
            cache.set(key, laps, 30)
        return started, laps
    except (OSError, OverflowError):
        return None, []


def unconfirmed_laps():
    # Log timestamps and report timestamps can differ slightly on ACC.
    tolerance = timedelta(seconds=30)
    official = SessionReport.objects.filter(
        competition_id=OuterRef('entry__competition_id'),
        starts_at__lte=OuterRef('started_at') + tolerance,
        ends_at__gte=OuterRef('finished_at') - tolerance,
        ends_at__gt=OuterRef('started_at'),
    )
    return LiveLap.objects.filter(~Exists(official))


def save_completed_laps(competition, log_path):
    if competition.finalized_at:
        return
    origin, laps = read_lap_log(log_path, include_invalid=True)
    if not laps:
        return
    source = log_path.stem.removeprefix('acc-')
    entries = {entry.steam_id: entry for entry in competition.entries.all()}
    deadline = min(competition.ends_at, django_timezone.now())
    recorded = set(LiveLap.objects.filter(entry__competition=competition, source=source)
                   .values_list('entry_id', 'finished_at'))
    pending = []
    for track, steam_id, start_ms, end_ms, time_ms, valid in laps:
        entry = entries.get(steam_id)
        if not entry or track != competition.track:
            continue
        start = origin + timedelta(milliseconds=start_ms)
        end = origin + timedelta(milliseconds=end_ms)
        if (entry.pk, end) in recorded:
            continue
        lap_start = max(start, end - timedelta(milliseconds=time_ms))
        if competition.starts_at <= start <= end <= deadline and entry.joined_at <= lap_start:
            pending.append(LiveLap(entry=entry, source=source, started_at=start, finished_at=end,
                                   time_ms=time_ms, valid=valid))
    if pending:
        LiveLap.objects.bulk_create(pending, ignore_conflicts=True)


def leaderboard(competition, now):
    if competition.mode == Competition.Mode.RACE:
        rows = race_results(competition)
        names = dict(SteamAccount.objects.filter(
            steam_id__in=[entry.steam_id for _, entry, _ in rows],
        ).values_list('steam_id', 'nickname'))
        return [{'place': place, 'nickname': names.get(entry.steam_id) or 'Ник Steam недоступен',
                 'best': entry.best, 'lap_count': lap_count} for place, entry, lap_count in rows]

    entries = {entry.steam_id: entry for entry in competition.entries.all()}
    times = {entry.steam_id: (entry.best, False) for entry in standings(competition)}
    if not competition.finalized_at:
        for steam_id, time_ms in unconfirmed_laps().filter(
            entry__competition=competition, valid=True,
        ).values_list('entry__steam_id', 'time_ms'):
            if steam_id in entries and (steam_id not in times or time_ms < times[steam_id][0]):
                times[steam_id] = (time_ms, True)
        origin, laps = read_live_laps(legacy_only=True)
        official_windows = list(competition.sessionreport_set.values_list('starts_at', 'ends_at'))
        for track, steam_id, start_ms, end_ms, time_ms in laps:
            entry = entries.get(steam_id)
            if track != competition.track or not entry:
                continue
            start = origin + timedelta(milliseconds=start_ms)
            end = origin + timedelta(milliseconds=end_ms)
            lap_start = max(start, end - timedelta(milliseconds=time_ms))
            if not (competition.starts_at <= start <= end <= min(competition.ends_at, now)
                    and entry.joined_at <= lap_start):
                continue
            if any(first <= end <= last for first, last in official_windows):
                continue
            if steam_id not in times or time_ms < times[steam_id][0]:
                times[steam_id] = (time_ms, True)
    ranked_ids = sorted(times, key=lambda steam_id: (times[steam_id][0], entries[steam_id].pk))[:10]
    nicknames = dict(SteamAccount.objects.filter(steam_id__in=ranked_ids).values_list('steam_id', 'nickname'))
    return [
        {'nickname': nicknames.get(steam_id) or 'Ник Steam недоступен',
         'best': times[steam_id][0], 'provisional': times[steam_id][1]}
        for steam_id in ranked_ids
    ]
