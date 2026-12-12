"""Stop exactly the Windows process launched for a competition."""
import ctypes
import json
import logging
import sys
from time import sleep
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

import django
from django.db import DatabaseError, connections
from django.utils import timezone

kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel.OpenProcess.restype = wintypes.HANDLE
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.GetProcessTimes.argtypes = [wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)] * 4)]
kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel.WaitForSingleObject.restype = wintypes.DWORD
kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]

WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258
PROCESS_ACCESS = 0x00101001  # synchronize, query limited information, terminate
logger = logging.getLogger(__name__)


def creation_time(handle):
    times = [wintypes.FILETIME() for _ in range(4)]
    if not kernel.GetProcessTimes(handle, *(ctypes.byref(value) for value in times)):
        raise ctypes.WinError(ctypes.get_last_error())
    return (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime


def watch(pid, identity, deadline, competition_id, log_path=None):
    from .auto_import import import_completed_sessions
    from .live import save_completed_laps
    from .models import Competition
    from .results import finalize

    handle = kernel.OpenProcess(PROCESS_ACCESS, False, pid)
    if not handle:
        if ctypes.get_last_error() == 87:  # the PID no longer exists
            return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if creation_time(handle) != identity:
            return
        seen_reports = set()
        exited = False
        while True:
            if exited and log_path is not None:
                latest_path = log_path.parent / f'competition-{competition_id}.json'
                try:
                    latest_log = json.loads(latest_path.read_bytes())['log']
                except (OSError, ValueError, KeyError):
                    latest_log = None
                if latest_log != log_path.name:
                    return
            finished = False
            try:
                competition = Competition.objects.filter(pk=competition_id).first()
                if competition is not None:
                    deadline = competition.ends_at
                    if log_path is not None:
                        save_completed_laps(competition, log_path)
                        import_completed_sessions(competition, log_path, seen_reports)
                        if exited and deadline <= timezone.now():
                            finalized = finalize(competition_id, automatic=True)
                            logger.info('Automatic ACC standings finalized: %s', finalized)
                            finished = True
                elif exited:
                    finished = True
            except (DatabaseError, OSError):
                logger.exception('Could not synchronize ACC data; keeping the last known deadline')
            finally:
                connections.close_all()
            remaining = (deadline - timezone.now()).total_seconds()
            if exited:
                if finished or log_path is None or remaining < -60:
                    return
                sleep(max(1, min(5, remaining)))
                continue
            if remaining <= 0:
                status = kernel.WaitForSingleObject(handle, 0)
                if status != WAIT_OBJECT_0:
                    if status != WAIT_TIMEOUT or not kernel.TerminateProcess(handle, 0):
                        if kernel.WaitForSingleObject(handle, 0) != WAIT_OBJECT_0:
                            raise ctypes.WinError(ctypes.get_last_error())
                    if kernel.WaitForSingleObject(handle, 2000) != WAIT_OBJECT_0:
                        raise ctypes.WinError(ctypes.get_last_error())
                exited = True
                continue
            status = kernel.WaitForSingleObject(handle, max(1, min(2000, int(remaining * 1000))))
            if status == WAIT_OBJECT_0:
                exited = True
                continue
            if status != WAIT_TIMEOUT:
                raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(handle)


if __name__ == '__main__':
    django.setup()
    pid, identity, deadline, competition, *logs = sys.argv[1:]
    watch(int(pid), int(identity), datetime.fromisoformat(deadline), int(competition),
          Path(logs[0]) if logs else None)
