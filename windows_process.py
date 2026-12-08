"""Windows job ownership is installed while the new process is still suspended."""
import ctypes
from ctypes import wintypes as w
import os
import subprocess


if os.name == "nt":
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    native = ctypes.WinDLL("ntdll", use_last_error=True)
    class BasicLimits(ctypes.Structure):
        _fields_ = [("ProcessTime", ctypes.c_int64), ("JobTime", ctypes.c_int64), ("Flags", w.DWORD),
            ("Minimum", ctypes.c_size_t), ("Maximum", ctypes.c_size_t), ("Active", w.DWORD),
            ("Affinity", ctypes.c_size_t), ("Priority", w.DWORD), ("Scheduling", w.DWORD)]
    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in ("ReadOps", "WriteOps", "OtherOps", "ReadBytes", "WriteBytes", "OtherBytes")]
    class ExtendedLimits(ctypes.Structure):
        _fields_ = [("Basic", BasicLimits), ("Io", IoCounters), ("ProcessMemory", ctypes.c_size_t),
            ("JobMemory", ctypes.c_size_t), ("PeakProcess", ctypes.c_size_t), ("PeakJob", ctypes.c_size_t)]
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    kernel.SetInformationJobObject.restype = w.BOOL
    kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    kernel.AssignProcessToJobObject.restype = w.BOOL
    kernel.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
    kernel.TerminateJobObject.restype = w.BOOL
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.CloseHandle.restype = w.BOOL
    native.NtResumeProcess.argtypes = [w.HANDLE]
    native.NtResumeProcess.restype = w.LONG


class OwnedProcess:
    def __init__(self, args, **options):
        if os.name != "nt":
            raise OSError("Native Windows Job Objects are required for tree-spawning recipes.")
        self.job = kernel.CreateJobObjectW(None, None)
        if not self.job:
            raise ctypes.WinError(ctypes.get_last_error())
        self.process = None
        try:
            limits = ExtendedLimits()
            limits.Basic.Flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; no breakaway.
            if not kernel.SetInformationJobObject(self.job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
                raise ctypes.WinError(ctypes.get_last_error())
            options["creationflags"] = options.get("creationflags", 0) | 0x4 | 0x08000000  # suspended, hidden
            options["close_fds"] = True
            self.process = subprocess.Popen(args, **options)
            if not kernel.AssignProcessToJobObject(self.job, w.HANDLE(int(self.process._handle))):
                raise ctypes.WinError(ctypes.get_last_error())
            # NtResumeProcess resumes the suspended initial thread only after assignment.
            # The retained process handle identifies the kernel object, never a reused PID.
            status = native.NtResumeProcess(w.HANDLE(int(self.process._handle)))
            if status != 0:
                raise OSError(f"Native process resume failed (NTSTATUS {status & 0xffffffff:08x}).")
        except BaseException:
            if self.process is not None:
                self.process.kill()
                self.process.wait(timeout=5)
                if self.process.stdout:
                    self.process.stdout.close()
            self.close()
            raise

    def __getattr__(self, name):
        return getattr(self.process, name)

    def kill(self):
        if self.job and not kernel.TerminateJobObject(self.job, 1):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.job:
            job, self.job = self.job, None
            kernel.CloseHandle(job)  # kills all surviving descendants, including on owner crash

    def __del__(self):
        if getattr(self, "job", None):
            self.close()
