# SPDX-License-Identifier: Apache-2.0
"""Own the connector process even if Windows terminates its background launcher."""
import ctypes
from ctypes import wintypes


class BasicLimitInformation(ctypes.Structure):
    _fields_ = [('perProcessUserTimeLimit', ctypes.c_longlong), ('perJobUserTimeLimit', ctypes.c_longlong),
                ('limitFlags', wintypes.DWORD), ('minimumWorkingSetSize', ctypes.c_size_t),
                ('maximumWorkingSetSize', ctypes.c_size_t), ('activeProcessLimit', wintypes.DWORD),
                ('affinity', ctypes.c_size_t), ('priorityClass', wintypes.DWORD),
                ('schedulingClass', wintypes.DWORD)]


class IOCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in ('readOperationCount', 'writeOperationCount',
                'otherOperationCount', 'readTransferCount', 'writeTransferCount', 'otherTransferCount')]


class ExtendedLimitInformation(ctypes.Structure):
    _fields_ = [('basicLimitInformation', BasicLimitInformation), ('ioInfo', IOCounters),
                ('processMemoryLimit', ctypes.c_size_t), ('jobMemoryLimit', ctypes.c_size_t),
                ('peakProcessMemoryUsed', ctypes.c_size_t), ('peakJobMemoryUsed', ctypes.c_size_t)]


class WindowsJob:
    _KILL_ON_JOB_CLOSE = 0x2000
    _EXTENDED_LIMIT_INFORMATION = 9
    _PROCESS_ACCESS = 0x0100 | 0x0001  # PROCESS_SET_QUOTA | PROCESS_TERMINATE

    def __init__(self):
        self._kernel = ctypes.WinDLL('kernel32', use_last_error=True)

        signatures = (
            ('CreateJobObjectW', [ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE),
            ('SetInformationJobObject', [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD], wintypes.BOOL),
            ('OpenProcess', [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
            ('AssignProcessToJobObject', [wintypes.HANDLE, wintypes.HANDLE], wintypes.BOOL),
            ('CloseHandle', [wintypes.HANDLE], wintypes.BOOL),
        )

        for name, args, result in signatures:
            function = getattr(self._kernel, name)
            function.argtypes = args
            function.restype = result

        self._handle = None

    def __enter__(self):
        self._handle = self._kernel.CreateJobObjectW(None, None)
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())

        limits = ExtendedLimitInformation()
        limits.basicLimitInformation.limitFlags = self._KILL_ON_JOB_CLOSE
        if not self._kernel.SetInformationJobObject(self._handle, self._EXTENDED_LIMIT_INFORMATION,
                                                     ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            self._kernel.CloseHandle(self._handle)
            raise error

        return self

    def assign(self, pid):
        process = self._kernel.OpenProcess(self._PROCESS_ACCESS, False, pid)
        if not process:
            raise ctypes.WinError(ctypes.get_last_error())

        try:
            if not self._kernel.AssignProcessToJobObject(self._handle, process):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            self._kernel.CloseHandle(process)

    def __exit__(self, excType, excValue, traceback):
        self._kernel.CloseHandle(self._handle)
        self._handle = None
