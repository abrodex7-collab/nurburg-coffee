import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Competition, LiveLap, SessionReport
from .results import PRACTICE_TYPES, import_report

REPORT_NAME = re.compile(r'(\d{6}_\d{6})_(?:FP|P|Q|R)\.json')
MAX_REPORT_BYTES = 16 * 1024 * 1024


def import_completed_sessions(competition, log_path, seen):
    if competition.finalized_at:
        return
    source = log_path.stem.removeprefix('acc-')
    started = datetime.fromtimestamp(log_path.stat().st_birthtime, timezone.get_default_timezone())
    official = set(SessionReport.objects.values_list('filename', flat=True))
    for path in sorted(Path(settings.ACC_RESULTS_DIR).glob('*.json')):
        match = REPORT_NAME.fullmatch(path.name)
        if path.name in official or not match:
            continue
        try:
            ended = timezone.make_aware(datetime.strptime(match[1], '%y%m%d_%H%M%S'))
            if not max(competition.starts_at, started - timedelta(seconds=1)) <= ended <= competition.ends_at:
                continue
            stat = path.stat()
            signature = (path.name, stat.st_mtime_ns, stat.st_size)
            if signature in seen:
                continue
            with path.open('rb') as stream:
                raw = stream.read(MAX_REPORT_BYTES + 1)
            if len(raw) > MAX_REPORT_BYTES:
                continue
            payload = json.loads(raw)
            if payload.get('metaData') != f'nurg-{source}' or payload.get('trackName') != competition.track:
                seen.add(signature)
                continue
            if competition.mode == Competition.Mode.TIME_ATTACK and payload.get('sessionType') not in PRACTICE_TYPES:
                seen.add(signature)
                continue
            candidates = session_starts(competition, source, payload, ended)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue  # ACC may still be writing the file.
        if not candidates:
            if not payload.get('laps'):
                seen.add(signature)
            continue  # The corresponding log entries may not have been flushed yet.
        if len(candidates) == 1:
            try:
                import_report(competition.pk, path.name, candidates.pop())
            except ValidationError:
                continue
            seen.add(signature)


def session_starts(competition, source, payload, ended):
    cars = {line['car']['carId']: line['car']['drivers']
            for line in payload['sessionResult']['leaderBoardLines']}
    results = set()
    for lap in payload['laps']:
        index = lap['driverIndex']
        if lap['carId'] in cars and 0 <= index < len(cars[lap['carId']]):
            driver = cars[lap['carId']][index]
            results.add((driver['playerId'].removeprefix('S'), lap['laptime']))
    if not results:
        return set()
    candidates = set()
    for steam_id, time_ms, start in LiveLap.objects.filter(
        entry__competition=competition, source=source, started_at__lt=ended,
        finished_at__lte=ended + timedelta(seconds=30), time_ms__in={time for _, time in results},
    ).values_list('entry__steam_id', 'time_ms', 'started_at'):
        if (steam_id, time_ms) in results:
            candidates.add(start)
    return candidates
