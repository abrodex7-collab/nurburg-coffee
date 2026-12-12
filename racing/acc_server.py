import csv
import json
import msvcrt
import os
from contextlib import contextmanager
import re
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from .acc_watchdog import creation_time
from .models import Competition


def time_attack_overtime(competition):
    # Leave enough time for a driver who started a lap just before the timer expired.
    return 600 if competition.track == 'nurburgring_24h' else 180


def validate_time_attack_window(competition, now):
    if now < competition.starts_at:
        raise ValidationError('Запусти Time Attack после начала соревнования, иначе ACC может начать сессию раньше зачётного окна.')
    remaining = competition.ends_at - now
    required = timedelta(minutes=competition.session_minutes,
                         seconds=time_attack_overtime(competition) + 30)
    if remaining < required:
        minutes, seconds = divmod(int(required.total_seconds()), 60)
        raise ValidationError(
            f'До окончания нужно оставить не меньше {minutes} мин. {seconds} сек.: '
            'основная сессия, время на последний круг и сохранение отчёта.'
        )


def competition_config(competition, server_config, event_config, driver_ids):
    if competition.car_model is not None and not driver_ids:
        raise ValidationError('Для монокласса нужна хотя бы одна заявка со Steam.')
    if competition.car_model is not None and any(not re.fullmatch(r'[0-9]{17}', driver) for driver in driver_ids):
        raise ValidationError('Одна из заявок содержит некорректный SteamID.')
    server_config.update(
        carGroup=competition.car_group if competition.car_model is None else 'FreeForAll',
        dumpLeaderboards=1, randomizeTrackWhenEmpty=0, centralEntryListPath='',
    )
    session = {'hourOfDay': 12, 'dayOfWeekend': 2, 'timeMultiplier': 1}
    if competition.mode == Competition.Mode.RACE:
        sessions = [
            {**session, 'sessionType': 'Q', 'sessionDurationMinutes': competition.qualifying_minutes},
            {**session, 'hourOfDay': 14, 'sessionType': 'R',
             'sessionDurationMinutes': competition.session_minutes},
        ]
    else:
        sessions = [{**session, 'sessionType': 'P', 'sessionDurationMinutes': competition.session_minutes}]
        event_config['sessionOverTimeSeconds'] = time_attack_overtime(competition)
    event_config.update(track=competition.track, sessions=sessions)
    entries = []
    if competition.car_model is not None:
        entries = [{'drivers': [{'playerID': f'S{driver}'}], 'raceNumber': -1,
                    'forcedCarModel': competition.car_model} for driver in driver_ids]
    return {
        'settings.json': server_config,
        'event.json': event_config,
        'entrylist.json': {'entries': entries, 'forceEntryList': int(competition.car_model is not None)},
    }


def write_config(path, data):
    temp = path.with_suffix('.json.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-16')
    temp.replace(path)


@contextmanager
def server_lock(runtime):
    runtime.mkdir(parents=True, exist_ok=True)
    with (runtime / 'launch.lock').open('a+b') as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise ValidationError('Другая операция с ACC уже выполняется.') from exc
        yield


def stop_server():
    executable = Path(settings.ACC_SERVER_DIR).resolve() / 'accServer.exe'
    command = """
$ErrorActionPreference = 'Stop'
$servers = @(Get-Process -Name accServer -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -eq $env:NURBURG_ACC_EXECUTABLE })
if ($servers.Count -eq 0) { exit 10 }
if ($servers.Count -gt 1) { exit 11 }
$servers[0] | Stop-Process -ErrorAction Stop
if (-not $servers[0].WaitForExit(5000)) { exit 12 }
"""
    with server_lock(Path(settings.ACC_CONTROL_DIR)):
        result = subprocess.run(
            ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
            env={**os.environ, 'NURBURG_ACC_EXECUTABLE': str(executable)},
            capture_output=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    if result.returncode == 10:
        return False
    if result.returncode == 11:
        raise ValidationError('Найдено несколько экземпляров ACC. Останови нужный процесс вручную.')
    if result.returncode:
        raise ValidationError('Windows не удалось остановить сервер ACC.')
    return True


def launch_competition(competition):
    if competition.finalized_at or competition.ends_at <= timezone.now():
        raise ValidationError('Соревнование уже завершилось.')
    if competition.mode == Competition.Mode.RACE:
        start = max(timezone.now(), competition.starts_at)
        nominal = timedelta(minutes=competition.qualifying_minutes + competition.session_minutes)
        if start + nominal + timedelta(seconds=30) >= competition.ends_at:
            raise ValidationError('До окончания соревнования не хватит времени на квалификацию и гонку.')
    server_dir = Path(settings.ACC_SERVER_DIR)
    runtime = Path(settings.ACC_CONTROL_DIR)
    executable = server_dir / 'accServer.exe'
    if not executable.is_file():
        raise ValidationError('Исполняемый файл ACC Dedicated Server не найден.')
    with server_lock(runtime):
        active = subprocess.run(
            ['tasklist.exe', '/FI', 'IMAGENAME eq accServer.exe', '/FO', 'CSV', '/NH'],
            capture_output=True, text=True, check=True, timeout=8,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if any(row and row[0].lower() == 'accserver.exe' for row in csv.reader(active.stdout.splitlines())):
            raise ValidationError('ACC уже запущен. Сначала штатно останови текущую сессию.')
        cfg = server_dir / 'cfg'
        server_config = json.loads((cfg / 'settings.json').read_bytes())
        event_config = json.loads((cfg / 'event.json').read_bytes())
        if competition.mode == Competition.Mode.TIME_ATTACK:
            validate_time_attack_window(competition, timezone.now())
        config = competition_config(
            competition, server_config, event_config,
            list(competition.entries.order_by('pk').values_list('steam_id', flat=True)),
        )
        (server_dir / 'results').mkdir(exist_ok=True)
        originals = {name: (cfg / name).read_bytes() if (cfg / name).exists() else None for name in config}
        run_id = uuid4().hex
        config['event.json']['metaData'] = f'nurg-{run_id}'
        log_path = runtime / f'acc-{run_id}.log'
        try:
            for name, data in config.items():
                write_config(cfg / name, data)
            with log_path.open('xb') as log:
                process = subprocess.Popen(
                    [str(executable)], cwd=server_dir, stdin=subprocess.DEVNULL, stdout=log,
                    stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                )
            try:
                code = process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                latest = runtime / f'competition-{competition.pk}.json'
                write_config(latest, {'log': log_path.name})
                with (runtime / f'watchdog-{run_id}.log').open('xb') as watcher_log:
                    watcher = subprocess.Popen(
                        [sys.executable, '-B', '-m', 'racing.acc_watchdog', str(process.pid),
                         str(creation_time(int(process._handle))), competition.ends_at.isoformat(),
                         str(competition.pk), str(log_path)],
                        cwd=settings.BASE_DIR,
                        env={**os.environ, 'DJANGO_SETTINGS_MODULE': 'config.settings'},
                        stdin=subprocess.DEVNULL, stdout=watcher_log, stderr=subprocess.STDOUT,
                        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS,
                    )
                try:
                    watcher.wait(timeout=.3)
                except subprocess.TimeoutExpired:
                    log_path.with_suffix('.managed').touch()
                    (runtime / 'current.log').write_text(log_path.name, encoding='ascii')
                    return process.pid
                if process.poll() is not None or competition.ends_at <= timezone.now():
                    raise ValidationError('Соревнование закончилось во время запуска ACC.')
                raise ValidationError('Не удалось запустить автоостановку ACC. Проверь журнал.')

            raise ValidationError(f'ACC завершился при запуске (код {code}). Проверь журнал.')
        except (OSError, ValidationError):
            if 'process' in locals() and process.poll() is None:
                process.terminate()
                process.wait(timeout=5)
            for name, original in originals.items():
                path = cfg / name
                if original is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(original)
            raise
