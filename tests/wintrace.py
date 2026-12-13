"""Observe process ancestry and actual top-level window events on the test desktop."""
import ctypes as c
from ctypes import wintypes as w
import threading
import time

kernel = c.WinDLL("kernel32")
user = c.WinDLL("user32")
kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
kernel.CloseHandle.argtypes = [w.HANDLE]
user.SetWinEventHook.restype = w.HANDLE
callback = c.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)


class Entry(c.Structure):
    _fields_ = [
        ("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
        ("heap", c.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
        ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD),
        ("name", w.WCHAR * 260),
    ]


def snapshot():
    handle = kernel.CreateToolhelp32Snapshot(2, 0)
    entry = Entry()
    entry.size = c.sizeof(entry)
    result = {}
    try:
        if not kernel.Process32FirstW(w.HANDLE(handle), c.byref(entry)):
            raise c.WinError()
        while True:
            result[entry.pid] = (entry.parent, entry.name.lower())
            if not kernel.Process32NextW(w.HANDLE(handle), c.byref(entry)):
                return result
    finally:
        kernel.CloseHandle(handle)


def interrupt_worker(pid, server):
    # Keep the handle open while verifying the live chain back to our own server.
    kernel.OpenProcess.restype = w.HANDLE
    handle = kernel.OpenProcess(1, False, pid)
    if not handle:
        raise c.WinError()
    try:
        processes = snapshot()
        parent = pid
        for expected in ("rex.exe", "cmd.exe", "windowless.exe"):
            parent, name = processes[parent]
            if name != expected:
                raise RuntimeError("Unexpected worker ancestry")
        if parent != server:
            raise RuntimeError("Worker does not belong to the scratch server")
        if not kernel.TerminateProcess(w.HANDLE(handle), 43):
            raise c.WinError()
    finally:
        kernel.CloseHandle(handle)


class Trace:
    def __init__(self):
        self.processes = snapshot()
        self.events = []
        self.ready = threading.Event()
        threading.Thread(target=self.watch, daemon=True).start()
        assert self.ready.wait(5)

    def watch(self):
        shown = set()

        @callback
        def event(hook, kind, hwnd, obj, child, thread, tick):
            if obj or child or not hwnd:
                return
            if kind == 0x8001:
                if hwnd in shown:
                    shown.remove(hwnd)
                    print(tick, "destroy", hwnd, flush=True)
                return
            if kind != 0x8002:
                return
            name = c.create_unicode_buffer(256)
            user.GetClassNameW(w.HWND(hwnd), name, 256)
            if name.value not in ("CASCADIA_HOSTING_WINDOW_CLASS", "ConsoleWindowClass"):
                return
            pid = w.DWORD()
            user.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
            shown.add(hwnd)
            self.events.append((tick, hwnd, pid.value))
            print(tick, "show", hwnd, name.value, pid.value, flush=True)

        if not user.SetWinEventHook(0x8001, 0x8002, None, event, 0, 0, 0):
            raise c.WinError()
        self.ready.set()
        previous = self.processes
        msg = w.MSG()
        while True:
            while user.PeekMessageW(c.byref(msg), None, 0, 0, 1):
                user.DispatchMessageW(c.byref(msg))
            current = snapshot()
            self.processes.update(current)
            for pid in current.keys() ^ previous.keys():
                parent, name = (current if pid in current else previous)[pid]
                if name in ("cmd.exe", "windowless.exe", "rex.exe", "windowsterminal.exe", "openconsole.exe"):
                    print(kernel.GetTickCount(), "+" if pid in current else "-", pid, parent, name, flush=True)
            previous = current
            time.sleep(.005)
