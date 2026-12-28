# -*- coding: utf-8 -*-
"""RbxHub — เปิดหลายจอ + กัน AFK รายจอ + ดู CPU/RAM
- กด + เพิ่มจอได้ไม่จำกัด (login เองทีละจอ, ไม่ใช้ cookie)
- แต่ละจอเปิด/ปิด anti-AFK ได้ + เลือกโหมด:
    โหมด 1: ซูมเข้า 5 + ออก 5
    โหมด 2: ซูมเข้า 3 + ออก 3 + กระโดด 2 ที
- ต้อง: PySide6 (pip install PySide6), รันแบบ Admin
"""
import ctypes
import json
import os
import queue
import re
import struct
import subprocess
import threading
import time
import sys
import webbrowser
import winsound
from ctypes import wintypes

from PySide6.QtCore import QEvent, QObject, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPalette, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QSizePolicy, QTabWidget, QVBoxLayout, QWidget,
)

import codes as codes_mod

# ================= WinAPI =================
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

MUTEX_NAME = "ROBLOX_singletonMutex"
EVENT_NAME = "ROBLOX_singletonEvent"
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
KEYEVENTF_KEYUP = 0x0002
VK_SPACE = 0x20
VK_W, VK_S = 0x57, 0x53
WHEEL_DELTA = 120
SW_RESTORE = 9
FLASHW_TRAY = 0x0002
PROC_QUERY = 0x1000
ERROR_ALREADY_EXISTS = 183

RETRY_MINUTES = 2
FAIL_ALERT_STREAK = 3
QUIET_SECONDS = 5
QUIET_WAIT = 3
QUIET_TRIES = 3

MODES = {
    "ซูม 5+5": {"notches": 5, "jumps": 0, "walks": 0},
    "ซูม 3+3 + โดด 2": {"notches": 3, "jumps": 2, "walks": 0},
}
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NICK_FILE = os.path.join(BASE_DIR, "nicknames.json")
LAYOUT_FILE = os.path.join(BASE_DIR, "layout.json")
NW = 0x08000000  # CREATE_NO_WINDOW: กันหน้าต่างดำแวบทุกครั้งที่เรียกโปรแกรมconsole

# ---------- ฟอนต์ (Leelawadee UI อ่านไทยชัด) ----------
FONT_TITLE = ("Leelawadee UI", 26, "bold")
FONT_HEAD = ("Leelawadee UI", 16, "bold")
FONT_CARD = ("Leelawadee UI", 17, "bold")
FONT_BODY = ("Leelawadee UI", 13)
FONT_BODY_B = ("Leelawadee UI", 13, "bold")
FONT_SMALL = ("Leelawadee UI", 12)
FONT_PILL = ("Leelawadee UI", 12, "bold")
FONT_BTN = ("Leelawadee UI", 14, "bold")
FONT_BIGBTN = ("Leelawadee UI", 17, "bold")
FONT_BIGBTN_SM = ("Leelawadee UI", 14, "bold")  # ปุ่มคู่เพิ่มจอ (ปกติ/ประหยัด) ให้พอดีความกว้าง 600px
FONT_LOG = ("Leelawadee UI", 12)
FONT_CODE = ("Leelawadee UI", 13, "bold")
FONT_HELP = ("Leelawadee UI", 17)
FONT_HELP_B = ("Leelawadee UI", 18, "bold")

# ---------- ธีม ดำ+เขียวนีออน / สว่าง ----------
NEON = "#00E676"
NEON_DIM = "#00C853"
THEMES = {
    "dark": {"root": "#000000", "card": "#0A0F0B", "card_border": "#1d5c38",
             "pill_bg": "#0A0F0B", "pill_tx": NEON,
             "head": NEON, "body": "#F2F3F7", "muted": "#9AA0B4",
             "log_bg": "#000000", "log_tx": "#00E676"},
}
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_void_p)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_void_p)]


class _INPUT_U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_U)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class FLASHWINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND),
                ("dwFlags", wintypes.DWORD), ("uCount", wintypes.UINT),
                ("dwTimeout", wintypes.DWORD)]


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


def send_wheel(delta: int) -> bool:
    i = INPUT()
    i.type = INPUT_MOUSE
    i.u.mi = MOUSEINPUT(0, 0, wintypes.DWORD(ctypes.c_int32(delta).value),
                        MOUSEEVENTF_WHEEL, 0, None)
    return user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i)) == 1


def send_key(vk: int, hold: float = 0.15) -> tuple:
    scan = user32.MapVirtualKeyW(vk, 0)
    down = INPUT()
    down.type = INPUT_KEYBOARD
    down.u.ki = KEYBDINPUT(vk, scan, 0, 0, None)
    if user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(down)) != 1:
        return False, False
    time.sleep(hold)
    seen = (user32.GetKeyState(vk) & 0x8000) != 0
    up = INPUT()
    up.type = INPUT_KEYBOARD
    up.u.ki = KEYBDINPUT(vk, scan, KEYEVENTF_KEYUP, 0, None)
    if user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(up)) != 1:
        return False, seen
    return True, seen


def click_caption(hwnd: int) -> bool:
    """คลิกที่แถบ title bar (ขอบบนจอ) 1 ทีแล้วคืนเมาส์ที่เดิม
    ปลุกให้หน้าต่างตื่นมารับ input โดยไม่แตะ UI ในเกมเลย
    (title bar ไม่ใช่พื้นที่เกม กดโดนปุ่มซื้อของไม่ได้ 100%)"""
    try:
        r = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return False
        cx = (r.left + r.right) // 2
        cy = r.top + 12  # กลางแถบ title bar (ไม่ใช่กลางจอเกม)
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetCursorPos(cx, cy)
        time.sleep(0.05)
        for flag in (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP):
            i = INPUT()
            i.type = INPUT_MOUSE
            i.u.mi = MOUSEINPUT(0, 0, 0, flag, 0, None)
            if user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i)) != 1:
                user32.SetCursorPos(pt.x, pt.y)
                return False
            time.sleep(0.05)
        user32.SetCursorPos(pt.x, pt.y)
        return True
    except Exception:
        return False


def flash_window(hwnd: int):
    try:
        info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, FLASHW_TRAY, 2, 0)
        user32.FlashWindowEx(ctypes.byref(info))
    except Exception:
        pass


def get_foreground() -> int:
    return user32.GetForegroundWindow()


def get_window_title(hwnd: int) -> str:
    try:
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        return buf.value
    except Exception:
        return ""


def force_foreground(hwnd: int) -> bool:
    user32.ShowWindow(hwnd, SW_RESTORE)
    for _ in range(3):
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.25)
        if get_foreground() == hwnd:
            return True
        try:
            fore = get_foreground()
            t_fore = user32.GetWindowThreadProcessId(fore, None)
            t_me = kernel32.GetCurrentThreadId()
            t_target = user32.GetWindowThreadProcessId(hwnd, None)
            user32.AttachThreadInput(t_me, t_target, True)
            user32.AttachThreadInput(t_fore, t_target, True)
            try:
                user32.SetForegroundWindow(hwnd)
                user32.BringWindowToTop(hwnd)
                time.sleep(0.25)
            finally:
                user32.AttachThreadInput(t_me, t_target, False)
                user32.AttachThreadInput(t_fore, t_target, False)
        except Exception:
            pass
        if get_foreground() == hwnd:
            return True
    return False


def user_idle_ms() -> int:
    lii = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    if not user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0
    return (kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF


def window_state(hwnd: int) -> str:
    try:
        r = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return "?"
        w, h = r.right - r.left, r.bottom - r.top
        mon = "จอ2" if r.left >= 1920 or r.right <= 0 else "จอหลัก"
        mini = "พับอยู่!" if user32.IsIconic(hwnd) else "เปิดอยู่"
        return f"{mon} {w}x{h} {mini}"
    except Exception:
        return "?"


def get_roblox_pids() -> set:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq RobloxPlayerBeta.exe",
             "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=10,
            creationflags=NW).stdout
    except Exception:
        return set()
    pids = set()
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and "RobloxPlayerBeta" in parts[0]:
            try:
                pids.add(int(parts[1]))
            except ValueError:
                pass
    return pids


def _pid_is_roblox(pid: int) -> bool:
    try:
        h = kernel32.OpenProcess(PROC_QUERY, False, pid)
        if not h:
            return True
        try:
            buf = ctypes.create_unicode_buffer(260)
            size = wintypes.DWORD(260)
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return "robloxplayerbeta.exe" in buf.value.lower()
            return True
        finally:
            kernel32.CloseHandle(h)
    except Exception:
        return True


def find_roblox_windows() -> list:
    """คืน [(hwnd, pid)] หน้าต่างเกมที่มองเห็น เรียงตาม hwnd"""
    pids = get_roblox_pids()
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            if "roblox" not in get_window_title(hwnd).lower():
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pid = pid.value
            if pids and pid not in pids:
                return True
            if _pid_is_roblox(pid):
                found.append((hwnd, pid))
        except Exception:
            pass
        return True

    user32.EnumWindows(cb, 0)
    found.sort()
    return found


def file_version(path: str) -> tuple:
    try:
        ver = ctypes.WinDLL("version")
        size = ver.GetFileVersionInfoSizeW(path, None)
        if not size:
            return ()
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(path, 0, size, buf):
            return ()
        ptr, ln = ctypes.c_void_p(), ctypes.c_uint()
        if not ver.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(ln)):
            return ()
        ms, ls = struct.unpack_from("<II", ctypes.string_at(ptr.value, 16)[8:16])
        return (ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF)
    except Exception:
        return ()


def find_player_exe() -> str | None:
    """exe ตัวใหม่สุดจากทุกที่ติดตั้ง (กันหยิบตัวเก่าแล้วโดน updater ฆ่าจอแรก)"""
    roots = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Roblox", "Versions"),
             r"C:\Program Files\Roblox\Versions",
             os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                          "Roblox", "Versions")]
    best, best_key = None, None
    for base in roots:
        if not os.path.isdir(base):
            continue
        try:
            names = os.listdir(base)
        except Exception:
            continue
        for name in names:
            exe = os.path.join(base, name, "RobloxPlayerBeta.exe")
            if not os.path.isfile(exe):
                continue
            try:
                mt = os.path.getmtime(exe)
            except Exception:
                mt = 0
            key = (file_version(exe), mt)
            if best is None or key > best_key:
                best, best_key = exe, key
    return best


def count_roblox() -> int:
    return len(get_roblox_pids())


def load_nicks() -> dict:
    """ชื่อจอที่ตั้งเอง {ลำดับ: ชื่อ} จำข้ามรอบเปิดโปรแกรม"""
    try:
        with open(NICK_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return {str(k): str(v) for k, v in d.items() if v}
    except Exception:
        return {}


def save_nicks(d: dict):
    try:
        with open(NICK_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


# ================= Holder (เปิดหลายจอ) =================
class Holder:
    def __init__(self):
        self.mutex = None
        self.event = None
        self.active = False

    def enable(self) -> tuple:
        """คืน (ok, msg). mutex แบบ OWNED ห้ามปล่อย ไม่งั้นจอใหม่ยึดจอเก่า"""
        if self.active:
            return True, "เปิดอยู่แล้ว"
        self.mutex = kernel32.CreateMutexW(None, True, MUTEX_NAME)
        err = ctypes.get_last_error()
        self.event = kernel32.CreateEventW(None, True, False, EVENT_NAME)
        if not self.mutex or not self.event:
            self.disable()
            return False, "สร้าง mutex ไม่ได้ (รันแบบ Admin ดู)"
        if err == ERROR_ALREADY_EXISTS:
            self.disable()
            return False, "มี Roblox ตัวจริงถืออยู่ ปิดให้หมดก่อน"
        self.active = True
        return True, "เปิดโหมดหลายจอแล้ว"

    def disable(self):
        if self.mutex:
            kernel32.CloseHandle(self.mutex)
            self.mutex = None
        if self.event:
            kernel32.CloseHandle(self.event)
            self.event = None
        self.active = False


# ================= AFK Engine =================
class AfkEngine(threading.Thread):
    def __init__(self, q: queue.Queue):
        super().__init__(daemon=True)
        self.q = q
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.running = False
        self.interval_min = 9
        self.slots: dict = {}  # hwnd -> {enabled, mode, last, fails, alerted, pid}
        self.next_run = 0.0
        self.snooze_until = 0.0
        self._busy = False

    def log(self, msg: str):
        self.q.put(("log", f"{time.strftime('%H:%M:%S')}  {msg}"))

    def _sleep(self, secs: float) -> bool:
        end = time.time() + secs
        while time.time() < end:
            if self._stop.is_set():
                return False
            time.sleep(min(0.2, max(0.0, end - time.time())))
        return not self._stop.is_set()

    def begin(self, mins: int):
        with self._lock:
            self.interval_min = max(1, mins)
            self.running = True
            self.snooze_until = 0.0
            self.next_run = time.time() + self.interval_min * 60
        self.log(f"▶ เริ่มกัน AFK ทุก {self.interval_min} นาที")

    def stop(self, why="⏹ หยุดกัน AFK แล้ว"):
        with self._lock:
            self.running = False
        self.log(why)

    def snooze(self, minutes=60):
        with self._lock:
            self.snooze_until = time.time() + minutes * 60
        self.log(f"💤 พัก {minutes} นาที")

    def test_now(self):
        if self._busy:
            self.log("… กำลังทำรอบอยู่ รอแป๊บ")
            return
        threading.Thread(target=self._cycle, args=("ทดสอบ",), daemon=True).start()

    def shutdown(self):
        self._stop.set()

    def run(self):
        while not self._stop.is_set():
            with self._lock:
                running, nxt, snooze = self.running, self.next_run, self.snooze_until
            now = time.time()
            if running and now >= snooze and now >= nxt:
                self._cycle("auto")
                with self._lock:
                    fails = sum(s["fails"] for s in self.slots.values())
                    gap = RETRY_MINUTES if fails else self.interval_min
                    self.next_run = time.time() + gap * 60
            time.sleep(0.5)

    def _wait_quiet(self) -> bool:
        for i in range(QUIET_TRIES):
            if user_idle_ms() >= QUIET_SECONDS * 1000:
                return True
            self.log(f"… เห็นว่าเพิ่งใช้คอม รอ {QUIET_WAIT} วิ (ครั้งที่ {i + 1})")
            if not self._sleep(QUIET_WAIT):
                return False
        self.log("… รอแล้ว user ยังใช้อยู่ → ยิงฝืนตามเวลา")
        return True

    def _act_window(self, hwnd: int, mode: dict, demo: bool):
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
            time.sleep(0.4)
        if not force_foreground(hwnd):
            return "focus_fail", ""
        if not self._wait_quiet():
            return "focus_fail", ""
        time.sleep(0.8)  # ให้เกมตั้งตัวหลังได้โฟกัส (กัน input แรกโดนกิน)
        note = ""
        # บังคับคลิกขอบ title bar ทุกครั้ง (ปลอดภัย ไม่โดนปุ่มเกม)
        if get_foreground() != hwnd and not force_foreground(hwnd):
            return "focus_fail", ""
        note = "คลิกขอบแล้ว" if click_caption(hwnd) else "คลิกขอบไม่ติด"
        time.sleep(0.3)
        if get_foreground() != hwnd and not force_foreground(hwnd):
            return "focus_fail", ""
        n = max(1, mode["notches"])
        # สำคัญ: Windows ส่งลูกกลิ้งให้หน้าต่าง "ใต้เคอร์เซอร์" (ไม่ใช่โฟกัส!)
        # เลยต้องจอดเมาส์ไว้กลางจอเกมตลอดช่วงซูม แล้วคืนที่เดิมตอนจบ
        saved = POINT()
        user32.GetCursorPos(ctypes.byref(saved))
        r = RECT()
        parked = bool(user32.GetWindowRect(hwnd, ctypes.byref(r)))
        cx = cy = 0
        if parked:
            cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
            user32.SetCursorPos(cx, cy)
            time.sleep(0.1)
        zres = None
        for _ in range(n):
            for delta in (WHEEL_DELTA, -WHEEL_DELTA):
                if get_foreground() != hwnd and not force_foreground(hwnd):
                    zres = ("focus_fail", note)
                    break
                if parked:
                    user32.SetCursorPos(cx, cy)  # ดึงเมาส์กลับมากลางจอทุกแกร๊ก
                if not send_wheel(delta):
                    zres = ("send_fail", note)
                    break
                time.sleep(0.25)
            if zres:
                break
        try:
            user32.SetCursorPos(saved.x, saved.y)  # คืนเมาส์ที่เดิมทันที
        except Exception:
            pass
        if zres:
            return zres
        jumps = (2 if demo else 1) * mode["jumps"]
        for j in range(jumps):
            if j and not self._sleep(1.6):
                return "focus_fail", note
            if get_foreground() != hwnd and not force_foreground(hwnd):
                return "focus_fail", note
            sent, seen = send_key(VK_SPACE, hold=0.15)
            if not sent:
                return "send_fail", note
            note = ((note + "+") if note else "") + ("ปุ่มลงจริง" if seen else "OS ไม่เห็นปุ่มลง")
        flash_window(hwnd)
        if get_foreground() != hwnd:
            return "focus_fail", note
        return "ok", note

    def _cycle(self, kind: str):
        if self._busy:
            return
        self._busy = True
        try:
            wins = find_roblox_windows()
            if not wins:
                self.log("⚠️ ไม่เจอหน้าต่าง Roblox (เปิดเกมไว้ไหม / พับไว้ไหม)")
                return
            self.log(f"— รอบ{kind}: เจอ {len(wins)} จอ —")
            for hwnd, pid in wins:
                st = self.slots.get(hwnd)
                if not st or not st["enabled"] or st.get("power_save"):
                    continue
                mode = MODES.get(st["mode"], MODES["ซูม 5+5"])
                res, note = self._act_window(hwnd, mode, demo=(kind == "ทดสอบ"))
                now_s = time.strftime("%H:%M:%S")
                if res == "ok":
                    st.update(last=now_s, fails=0, alerted=False)
                    self.log(f"✅ {st['name']} ยิงเข้าแล้ว ({note})".rstrip())
                else:
                    st["fails"] += 1
                    st["last"] = now_s
                    self.log(f"⚠️ {st['name']} {'จับจอไม่ติด' if res == 'focus_fail' else 'ยิงไม่เข้า'} → ซ่อมด่วนใน {RETRY_MINUTES} นาที")
                    if st["fails"] >= FAIL_ALERT_STREAK and not st["alerted"]:
                        st["alerted"] = True
                        self.q.put(("alert", f"{st['name']} กัน AFK ไม่สำเร็จ {st['fails']} รอบติด!"))
                self._sleep(0.5)
        finally:
            self._busy = False


# ================= CPU / RAM =================
class StatsThread(threading.Thread):
    """รวม CPU%/RAM ทุกจอ Roblox ทุก 5 วิ (ping เอาออก: เลขอ้างอิงเว็บนอกทำให้สับสน)"""

    def __init__(self, q: queue.Queue):
        super().__init__(daemon=True)
        self.q = q
        self._stop = threading.Event()
        self._prev_cpu: dict = {}

    def run(self):
        while not self._stop.is_set():
            self.q.put(("ram", roblox_ram_mb()))
            total, per_cpu, per_ram = self._roblox_cpu()
            self.q.put(("cpu", total))
            self.q.put(("detail", (per_cpu, per_ram)))
            self.q.put(("sysram", sys_ram()))
            for _ in range(10):
                if self._stop.is_set():
                    return
                time.sleep(0.5)

    def _roblox_cpu(self):
        """%CPU รวม + ราย pid (0-100 เทียบทั้งเครื่อง) และ RAM ราย pid (MB)"""
        try:
            now = time.time()
            total = 0.0
            cur = {}
            per_cpu = {}
            per_ram = {}
            ncpu = os.cpu_count() or 1
            for pid in get_roblox_pids():
                t = proc_cpu_100ns(pid)
                if t is None:
                    continue
                cur[pid] = (now, t)
                if pid in self._prev_cpu:
                    dt = (now - self._prev_cpu[pid][0]) * 1e7
                    if dt > 0:
                        pct = max(0.0, (t - self._prev_cpu[pid][1]) / dt * 100.0 / ncpu)
                        total += pct
                        per_cpu[pid] = round(pct, 1)
                else:
                    per_cpu[pid] = 0.0
                mb = process_ram_mb(pid)
                if mb is not None:
                    per_ram[pid] = mb
            self._prev_cpu = cur
            if not cur:
                return None, {}, {}
            return round(total, 1), per_cpu, per_ram
        except Exception:
            return None, {}, {}

    def shutdown(self):
        self._stop.set()


class DiscoveryThread(threading.Thread):
    """สแกนหน้าต่าง Roblox ในเธรดหลังบ้านทุก 2.5 วิ
    (ของเดิมรันบน UI thread ทุก 1 วิ = ลากย่อ/ขยายจอแล้วกระตุก)"""

    def __init__(self, q: queue.Queue):
        super().__init__(daemon=True)
        self.q = q
        self._stop = threading.Event()
        self._wake = threading.Event()

    def request(self):
        """สั่งสแกนทันที 1 รอบ (หลังกดเปิด/ปิดจอ)"""
        self._wake.set()

    def run(self):
        while not self._stop.is_set():
            try:
                wins = find_roblox_windows()
                cpu = {}
                for _, pid in wins:
                    cpu[pid] = proc_cpu_100ns(pid)
                self.q.put(("windows", (wins, cpu, time.time())))
            except Exception:
                pass
            self._wake.clear()
            self._wake.wait(2.5)

    def shutdown(self):
        self._stop.set()
        self._wake.set()


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


def proc_cpu_100ns(pid: int):
    """เวลาซีพียูสะสมของ process (หน่วย 100ns) ใช้หักลบหา %CPU"""
    try:
        h = kernel32.OpenProcess(PROC_QUERY, False, pid)
        if not h:
            return None
        try:
            cr, ex, ke, us = FILETIME(), FILETIME(), FILETIME(), FILETIME()
            if not kernel32.GetProcessTimes(h, ctypes.byref(cr), ctypes.byref(ex),
                                            ctypes.byref(ke), ctypes.byref(us)):
                return None
            k = (ke.dwHighDateTime << 32) | ke.dwLowDateTime
            u = (us.dwHighDateTime << 32) | us.dwLowDateTime
            return k + u
        finally:
            kernel32.CloseHandle(h)
    except Exception:
        return None


def roblox_ram_mb():
    """RAM รวมทุกจอ Roblox (MB)"""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq RobloxPlayerBeta.exe",
             "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=10,
            creationflags=NW).stdout
    except Exception:
        return None
    kb, hit = 0, False
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 5 and "RobloxPlayerBeta" in parts[0]:
            digits = re.sub(r"\D", "", parts[4])
            if digits:
                kb += int(digits)
                hit = True
    return round(kb / 1024) if hit else None


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def sys_ram():
    """คืน (ใช้ GB, ทั้งหมด GB, %load) ของแรมทั้งเครื่อง"""
    try:
        m = MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        total = m.ullTotalPhys / (1024 ** 3)
        used = (m.ullTotalPhys - m.ullAvailPhys) / (1024 ** 3)
        return (round(used, 1), round(total, 1), int(m.dwMemoryLoad))
    except Exception:
        return None


def move_window(hwnd: int, x: int, y: int, w: int, h: int) -> bool:
    """ย้าย+ปรับขนาดหน้าต่าง (จำ layout / arrange grid)"""
    try:
        return bool(user32.SetWindowPos(hwnd, 0, x, y, w, h,
                                        0x0040 | 0x0004))  # SWP_SHOWWINDOW|SWP_NOZORDER
    except Exception:
        return False


def screen_work_size() -> tuple:
    """ขนาดจอหลัก (กว้าง, สูง) สำหรับ arrange grid"""
    try:
        return (user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))
    except Exception:
        return (1920, 1080)


# ================= โหมดประหยัด =================
class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT),
                ("showCmd", wintypes.UINT), ("ptMinPosition", POINT),
                ("ptMaxPosition", POINT), ("rcNormalPosition", RECT)]


class PROCESS_POWER_THROTTLING_STATE(ctypes.Structure):
    _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG),
                ("StateMask", wintypes.ULONG)]


SW_SHOWNORMAL = 1
SW_SHOWMAXIMIZED = 3
SW_SHOWMINNOACTIVE = 7
POWER_SAVE_W, POWER_SAVE_H = 320, 240
POWER_SAVE_CPU_PCT = 10        # CPU hard cap ต่อจอ (% ของ CPU ทั้งเครื่อง)
POWER_SAVE_TRIM_EVERY = 60     # วินาทีระหว่าง trim RAM ขณะอยู่ในโหมดประหยัด
_PROC_SI, _PROC_QI, _PROC_QLI = 0x0200, 0x0400, 0x1000
_PROC_SET_QUOTA, _PROC_TERMINATE, _PROC_VM_READ = 0x0100, 0x0001, 0x0010
IDLE_PRIORITY_CLASS = 0x00000040
PROCESS_POWER_THROTTLING_CURRENT_VERSION = 1
PROCESS_POWER_THROTTLING_EXECUTION_SPEED = 0x1
ProcessMemoryPriority = 0
ProcessPowerThrottling = 4
MEMORY_PRIORITY_VERY_LOW = 1
MEMORY_PRIORITY_NORMAL = 5
JOB_OBJECT_CPU_RATE_CONTROL_ENABLE = 0x1
JOB_OBJECT_CPU_RATE_CONTROL_HARD_CAP = 0x4
JobObjectCpuRateControlInformation = 15


class JOBOBJECT_CPU_RATE_CONTROL_INFORMATION(ctypes.Structure):
    _fields_ = [("ControlFlags", wintypes.DWORD), ("CpuRate", wintypes.DWORD)]


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


_psk = ctypes.WinDLL("kernel32", use_last_error=True)
_psk.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_psk.OpenProcess.restype = wintypes.HANDLE
_psk.CloseHandle.argtypes = [wintypes.HANDLE]
_psk.CloseHandle.restype = wintypes.BOOL
_psk.GetPriorityClass.argtypes = [wintypes.HANDLE]
_psk.GetPriorityClass.restype = wintypes.DWORD
_psk.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_psk.SetPriorityClass.restype = wintypes.BOOL
_psk.GetProcessInformation.argtypes = [
    wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
_psk.GetProcessInformation.restype = wintypes.BOOL
_psk.SetProcessInformation.argtypes = [
    wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
_psk.SetProcessInformation.restype = wintypes.BOOL
_psk.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
_psk.CreateJobObjectW.restype = wintypes.HANDLE
_psk.SetInformationJobObject.argtypes = [
    wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
_psk.SetInformationJobObject.restype = wintypes.BOOL
_psk.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
_psk.AssignProcessToJobObject.restype = wintypes.BOOL
_psk.K32GetProcessMemoryInfo.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
_psk.K32GetProcessMemoryInfo.restype = wintypes.BOOL
_psk.K32EmptyWorkingSet.argtypes = [wintypes.HANDLE]
_psk.K32EmptyWorkingSet.restype = wintypes.BOOL


def save_window_placement(hwnd: int):
    try:
        wp = WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(WINDOWPLACEMENT)
        if not user32.GetWindowPlacement(hwnd, ctypes.byref(wp)):
            return None
        show = int(wp.showCmd)
        if show not in (SW_SHOWNORMAL, SW_SHOWMAXIMIZED):
            show = SW_SHOWNORMAL
        return {
            "flags": int(wp.flags),
            "showCmd": show,
            "ptMin": (wp.ptMinPosition.x, wp.ptMinPosition.y),
            "ptMax": (wp.ptMaxPosition.x, wp.ptMaxPosition.y),
            "rc": (wp.rcNormalPosition.left, wp.rcNormalPosition.top,
                   wp.rcNormalPosition.right, wp.rcNormalPosition.bottom),
        }
    except Exception:
        return None


def minimize_small_for_power_save(hwnd: int, place) -> bool:
    """ย่อหน้าต่างพร้อมตั้งขนาดตอนคืนจอให้เล็กสุด (ทำครั้งเดียวไม่กระพริบ)"""
    try:
        if not place:
            raise ValueError("no placement")
        wp = WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(WINDOWPLACEMENT)
        if not user32.GetWindowPlacement(hwnd, ctypes.byref(wp)):
            return False
        left, top = place["rc"][0], place["rc"][1]
        wp.showCmd = SW_SHOWMINNOACTIVE
        wp.rcNormalPosition = RECT(left, top,
                                   left + POWER_SAVE_W, top + POWER_SAVE_H)
        return bool(user32.SetWindowPlacement(hwnd, ctypes.byref(wp)))
    except Exception:
        try:
            user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
        except Exception:
            pass
        return False


def restore_window_placement(hwnd: int, place):
    try:
        if not place:
            user32.ShowWindow(hwnd, SW_RESTORE)
            return
        wp = WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(WINDOWPLACEMENT)
        wp.flags = int(place["flags"])
        wp.showCmd = int(place["showCmd"])
        wp.ptMinPosition = POINT(*place["ptMin"])
        wp.ptMaxPosition = POINT(*place["ptMax"])
        l, t, r, b = place["rc"]
        wp.rcNormalPosition = RECT(l, t, r, b)
        if not user32.SetWindowPlacement(hwnd, ctypes.byref(wp)):
            user32.ShowWindow(hwnd, SW_RESTORE)
    except Exception:
        try:
            user32.ShowWindow(hwnd, SW_RESTORE)
        except Exception:
            pass


def enable_hard_cpu_cap(pid: int, percent: int = POWER_SAVE_CPU_PCT):
    """จำกัด CPU ของ process ไม่เกิน percent% ของ CPU ทั้งเครื่อง (Job Object HARD_CAP)
    คืน handle ของ job (ต้อง CloseHandle ตอนเลิกใช้) หรือ None ถ้าทำไม่ได้"""
    if not pid or percent <= 0 or percent >= 100:
        return None
    job = None
    hp = None
    try:
        job = _psk.CreateJobObjectW(None, None)
        if not job:
            return None
        info = JOBOBJECT_CPU_RATE_CONTROL_INFORMATION()
        info.ControlFlags = (JOB_OBJECT_CPU_RATE_CONTROL_ENABLE
                             | JOB_OBJECT_CPU_RATE_CONTROL_HARD_CAP)
        info.CpuRate = int(percent) * 100
        if not _psk.SetInformationJobObject(job, JobObjectCpuRateControlInformation,
                                            ctypes.byref(info), ctypes.sizeof(info)):
            _psk.CloseHandle(job)
            return None
        hp = _psk.OpenProcess(_PROC_SET_QUOTA | _PROC_TERMINATE, False, int(pid))
        if not hp:
            _psk.CloseHandle(job)
            return None
        if not _psk.AssignProcessToJobObject(job, hp):
            _psk.CloseHandle(hp)
            _psk.CloseHandle(job)
            return None
        _psk.CloseHandle(hp)
        return job
    except Exception:
        try:
            if hp:
                _psk.CloseHandle(hp)
            if job:
                _psk.CloseHandle(job)
        except Exception:
            pass
        return None


def release_hard_cpu_cap(job):
    """ปล่อย CPU cap ของ process (ตั้งเป็น 100% ก่อนปิด Job Object) — process ยังทำงานต่อ
    หมายเหตุ: ปิด handle เฉย ๆ ไม่ปล่อย cap เพราะ process ยังเป็นสมาชิก job อยู่"""
    if not job:
        return
    try:
        info = JOBOBJECT_CPU_RATE_CONTROL_INFORMATION()
        info.ControlFlags = (JOB_OBJECT_CPU_RATE_CONTROL_ENABLE
                             | JOB_OBJECT_CPU_RATE_CONTROL_HARD_CAP)
        info.CpuRate = 100 * 100
        _psk.SetInformationJobObject(job, JobObjectCpuRateControlInformation,
                                     ctypes.byref(info), ctypes.sizeof(info))
    except Exception:
        pass
    try:
        _psk.CloseHandle(job)
    except Exception:
        pass


def trim_process_ram(pid: int) -> bool:
    """คืน RAM ที่ process ไม่ได้ใช้คืนระบบ (EmptyWorkingSet)"""
    if not pid:
        return False
    h = None
    try:
        h = _psk.OpenProcess(_PROC_QI | _PROC_SET_QUOTA, False, int(pid))
        if not h:
            return False
        return bool(_psk.K32EmptyWorkingSet(h))
    except Exception:
        return False
    finally:
        if h:
            try:
                _psk.CloseHandle(h)
            except Exception:
                pass


def process_ram_mb(pid: int):
    """RAM ที่ process ใช้อยู่ตอนนี้ (Working Set, MB)"""
    if not pid:
        return None
    h = None
    try:
        h = _psk.OpenProcess(_PROC_QI | _PROC_VM_READ, False, int(pid))
        if not h:
            return None
        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        if not _psk.K32GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
            return None
        return int(round(pmc.WorkingSetSize / (1024 * 1024)))
    except Exception:
        return None
    finally:
        if h:
            try:
                _psk.CloseHandle(h)
            except Exception:
                pass


def enable_process_power_save(pid: int) -> dict:
    """ย่อ CPU แบบ hard cap + ลด priority เป็น Idle + เปิด EcoQoS + ลด memory priority
    + trim RAM (คืนค่าเดิมไว้ตอนปิด)"""
    out = {"priority": None, "eco": None, "mem": None, "job": None, "trim": False}
    if not pid:
        return out
    out["job"] = enable_hard_cpu_cap(pid)
    out["trim"] = trim_process_ram(pid)
    h = _psk.OpenProcess(_PROC_SI | _PROC_QI | _PROC_QLI, False, int(pid))
    if not h:
        return out
    try:
        try:
            prio = int(_psk.GetPriorityClass(h))
            if prio and _psk.SetPriorityClass(h, IDLE_PRIORITY_CLASS):
                out["priority"] = prio
        except Exception:
            pass
        try:
            old = PROCESS_POWER_THROTTLING_STATE()
            old.Version = PROCESS_POWER_THROTTLING_CURRENT_VERSION
            if _psk.GetProcessInformation(
                    h, ProcessPowerThrottling,
                    ctypes.cast(ctypes.byref(old), ctypes.c_void_p),
                    ctypes.sizeof(old)):
                out["eco"] = (int(old.ControlMask), int(old.StateMask))
            st = PROCESS_POWER_THROTTLING_STATE()
            st.Version = PROCESS_POWER_THROTTLING_CURRENT_VERSION
            st.ControlMask = PROCESS_POWER_THROTTLING_EXECUTION_SPEED
            st.StateMask = PROCESS_POWER_THROTTLING_EXECUTION_SPEED
            if _psk.SetProcessInformation(
                    h, ProcessPowerThrottling,
                    ctypes.cast(ctypes.byref(st), ctypes.c_void_p),
                    ctypes.sizeof(st)) and out["eco"] is None:
                out["eco"] = (PROCESS_POWER_THROTTLING_EXECUTION_SPEED, 0)
        except Exception:
            pass
        try:
            oldm = wintypes.ULONG()
            if _psk.GetProcessInformation(
                    h, ProcessMemoryPriority,
                    ctypes.cast(ctypes.byref(oldm), ctypes.c_void_p),
                    ctypes.sizeof(oldm)):
                out["mem"] = int(oldm.value)
            m = wintypes.ULONG(MEMORY_PRIORITY_VERY_LOW)
            if _psk.SetProcessInformation(
                    h, ProcessMemoryPriority,
                    ctypes.cast(ctypes.byref(m), ctypes.c_void_p),
                    ctypes.sizeof(m)) and out["mem"] is None:
                out["mem"] = MEMORY_PRIORITY_NORMAL
        except Exception:
            pass
    finally:
        try:
            _psk.CloseHandle(h)
        except Exception:
            pass
    return out


def restore_process_power_save(pid: int, state: dict):
    state = state or {}
    try:
        release_hard_cpu_cap(state.pop("job", None))
    except Exception:
        pass
    if not pid or not state:
        return
    h = _psk.OpenProcess(_PROC_SI | _PROC_QI | _PROC_QLI, False, int(pid))
    if not h:
        return
    try:
        try:
            prio = state.get("priority")
            if prio:
                _psk.SetPriorityClass(h, int(prio))
        except Exception:
            pass
        try:
            eco = state.get("eco")
            if eco is not None:
                st = PROCESS_POWER_THROTTLING_STATE()
                st.Version = PROCESS_POWER_THROTTLING_CURRENT_VERSION
                st.ControlMask = int(eco[0])
                st.StateMask = int(eco[1])
                _psk.SetProcessInformation(
                    h, ProcessPowerThrottling,
                    ctypes.cast(ctypes.byref(st), ctypes.c_void_p),
                    ctypes.sizeof(st))
        except Exception:
            pass
        try:
            mem = state.get("mem")
            if mem is not None:
                m = wintypes.ULONG(int(mem))
                _psk.SetProcessInformation(
                    h, ProcessMemoryPriority,
                    ctypes.cast(ctypes.byref(m), ctypes.c_void_p),
                    ctypes.sizeof(m))
        except Exception:
            pass
    finally:
        try:
            _psk.CloseHandle(h)
        except Exception:
            pass


# ================= โปรไฟล์ประหยัดตอนเปิดจอใหม่ =================
# Roblox อ่าน FramerateCap (GlobalBasicSettings_13.xml) และ FFlag กราฟิก
# (ClientSettings\ClientAppSettings.json) ตอนเริ่มเกมครั้งเดียว → เขียนก่อน spawn
# แล้วคืนค่าเดิมหลัง ~6 วิ (ระหว่างนั้นเขียนซ้ำถ้า Roblox เขียนทับ)
LAUNCH_FPS_CAP = 15
LAUNCH_GRAPHICS_LEVEL = 1
LAUNCH_GFX_FLAG = "DFIntDebugFRMQualityLevelOverride"
LAUNCH_SETTLE_SEC = 6.0

_ITEM_RE = re.compile(r'<Item\s[^>]*class\s*=\s*"UserGameSettings"[^>]*>', re.I | re.S)
_PROPS_OPEN_RE = re.compile(r'<Properties\s*>', re.I)
_PROPS_CLOSE_RE = re.compile(r'</Properties\s*>', re.I)
_CAP_RE = re.compile(
    r'<(?:int|int64|float|double|token|string)\s+name\s*=\s*"FramerateCap"\s*>'
    r'\s*-?\d+(?:\.\d+)?\s*</(?:int|int64|float|double|token|string)\s*>',
    re.I | re.S)


def roblox_settings_path() -> str:
    return os.path.join(os.environ.get("LOCALAPPDATA", ""), "Roblox",
                        "GlobalBasicSettings_13.xml")


def roblox_fflag_path() -> str:
    return os.path.join(os.environ.get("LOCALAPPDATA", ""), "Roblox",
                        "ClientSettings", "ClientAppSettings.json")


def set_framerate_cap_in_xml(xml: str, cap: int):
    """คืน xml ที่ตั้ง <int name="FramerateCap">cap</int> ใน UserGameSettings
    โดยไม่แตะส่วนอื่น (คืน None ถ้าไม่เจอบล็อก UserGameSettings)"""
    item = _ITEM_RE.search(xml)
    if not item:
        return None
    op = _PROPS_OPEN_RE.search(xml, item.end())
    if not op:
        return None
    cl = _PROPS_CLOSE_RE.search(xml, op.end())
    if not cl:
        return None
    start, end = op.end(), cl.start()
    props = xml[start:end]
    tag = f'<int name="FramerateCap">{int(cap)}</int>'
    matches = list(_CAP_RE.finditer(props))
    if matches:
        out = []
        last = 0
        for i, m in enumerate(matches):
            out.append(props[last:m.start()])
            if i == 0:
                out.append(tag)
            else:
                # ซ้ำ (อาจมีจากเครื่องมืออื่น) — ตัดออกทั้งบรรทัด
                joined = "".join(out)
                trimmed = joined.rstrip(" \t")
                cut = len(trimmed)
                if cut and joined[cut - 1:cut] == "\n":
                    cut -= 1
                    if cut and joined[cut - 1:cut] == "\r":
                        cut -= 1
                out = [joined[:cut]]
            last = m.end()
        out.append(props[last:])
        new_props = "".join(out)
    else:
        nl = "\r\n" if "\r\n" in xml else "\n"
        mtail = re.search(r"[ \t]*\r?\n[ \t]*$", props)
        m_ind = re.search(r"\r?\n([ \t]+)<", props)
        child_indent = m_ind.group(1) if m_ind else "\t\t\t"
        if mtail:
            new_props = (props[:mtail.start()] + nl + child_indent + tag
                         + props[mtail.start():])
        else:
            new_props = props + tag
    return xml[:start] + new_props + xml[end:]


def _atomic_write_text(path: str, text: str) -> bool:
    tmp = None
    try:
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        tmp = f"{path}.rbxhub.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        try:
            os.replace(tmp, path)
        except OSError:
            # ไฟล์อาจถูกเปิดอยู่ — ลองเขียนทับตรง ๆ
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            try:
                os.remove(tmp)
            except Exception:
                pass
        return True
    except Exception:
        try:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False


def _write_fps_cap_file(xml_path: str, cap: int) -> bool:
    try:
        with open(xml_path, "r", encoding="utf-8", newline="") as f:
            xml = f.read()
    except Exception:
        return False
    new_xml = set_framerate_cap_in_xml(xml, cap)
    if new_xml is None:
        return False
    if new_xml == xml:
        return True
    return _atomic_write_text(xml_path, new_xml)


def _write_gfx_flag_file(fflag_path: str, gfx: int) -> bool:
    try:
        if os.path.exists(fflag_path):
            with open(fflag_path, "r", encoding="utf-8", newline="") as f:
                raw = f.read()
            flags = json.loads(raw.lstrip("\ufeff")) if raw.strip() else {}
            if not isinstance(flags, dict):
                return False
        else:
            flags = {}
    except Exception:
        return False
    if flags.get(LAUNCH_GFX_FLAG) == str(int(gfx)):
        return True
    flags[LAUNCH_GFX_FLAG] = str(int(gfx))
    try:
        text = json.dumps(flags, indent=2, ensure_ascii=False) + "\n"
    except Exception:
        return False
    return _atomic_write_text(fflag_path, text)


_launch_lock = threading.Lock()
_launch_state = {
    "active": False, "gen": 0,
    "xml_path": None, "xml_orig": None,
    "fflag_path": None, "fflag_orig": None, "fflag_existed": False,
}


def _restore_launch_files_locked():
    st = _launch_state
    if not st["active"]:
        return
    if st.get("xml_orig") is not None:
        _atomic_write_text(st["xml_path"], st["xml_orig"])
    if st.get("fflag_path"):
        if not st.get("fflag_existed"):
            try:
                if os.path.isfile(st["fflag_path"]):
                    os.remove(st["fflag_path"])
            except Exception:
                pass
        elif st.get("fflag_orig") is not None:
            _atomic_write_text(st["fflag_path"], st["fflag_orig"])
    st["active"] = False
    st["gen"] += 1  # ให้เธรด guard เก่าที่ค้างอยู่เลิกทำงาน


def _launch_guard(gen, xml_path, fflag_path, fps_cap, gfx, settle):
    deadline = time.time() + settle
    while True:
        left = deadline - time.time()
        if left <= 0:
            break
        time.sleep(min(1.0, left))
        with _launch_lock:
            if _launch_state["gen"] != gen:
                return
            # Roblox อาจเขียนไฟล์ทับ (เช่นจออื่นเพิ่งปิด) — เขียนค่าประหยัดกลับ
            _write_fps_cap_file(xml_path, fps_cap)
            _write_gfx_flag_file(fflag_path, gfx)
    with _launch_lock:
        if _launch_state["gen"] != gen:
            return
        _restore_launch_files_locked()


def begin_launch_profile(xml_path=None, fflag_path=None,
                         fps_cap=LAUNCH_FPS_CAP, gfx=LAUNCH_GRAPHICS_LEVEL,
                         settle=LAUNCH_SETTLE_SEC) -> dict:
    """ตั้ง FPS cap + กราฟิก 1 ในไฟล์ Roblox ชั่วคราวก่อน spawn จอใหม่
    แล้วคืนค่าเดิมหลัง settle วินาที (กัน Roblox เขียนทับระหว่างนั้นด้วย)"""
    xml_path = xml_path or roblox_settings_path()
    fflag_path = fflag_path or roblox_fflag_path()
    with _launch_lock:
        st = _launch_state
        if not st["active"]:
            try:
                with open(xml_path, "r", encoding="utf-8", newline="") as f:
                    xml_orig = f.read()
            except Exception:
                xml_orig = None
            fflag_existed = os.path.exists(fflag_path)
            fflag_orig = None
            if fflag_existed:
                try:
                    with open(fflag_path, "r", encoding="utf-8", newline="") as f:
                        fflag_orig = f.read()
                except Exception:
                    fflag_orig = None
            st.update(active=True, xml_path=xml_path, xml_orig=xml_orig,
                      fflag_path=fflag_path, fflag_orig=fflag_orig,
                      fflag_existed=fflag_existed)
        st["gen"] += 1
        gen = st["gen"]
        ok_xml = _write_fps_cap_file(xml_path, int(fps_cap))
        ok_gfx = _write_gfx_flag_file(fflag_path, int(gfx))
    threading.Thread(target=_launch_guard,
                     args=(gen, xml_path, fflag_path, int(fps_cap), int(gfx),
                           max(0.0, float(settle))),
                     daemon=True, name="LaunchProfileGuard").start()
    return {"xml": bool(ok_xml), "fflag": bool(ok_gfx)}


def restore_launch_profile_now():
    with _launch_lock:
        _restore_launch_files_locked()


# ================= UI (PySide6) =================
MODE_NAMES = list(MODES.keys())
ROOT_BG = THEMES["dark"]["root"]
CARD_BG = THEMES["dark"]["card"]
CARD_BORDER = THEMES["dark"]["card_border"]
PILL_BG = THEMES["dark"]["pill_bg"]
HEAD = THEMES["dark"]["head"]
BODY = THEMES["dark"]["body"]
MUTED = "#9aa0b4"
WARN = "#ffce54"
ERR = "#ff5d5d"
OK = "#3ddc84"
POWER_C = "#b388ff"
BTN_BG = "#2FA572"
BTN_HOVER = "#106A43"
_FONT_CACHE: dict = {}


def _qfont(spec) -> QFont:
    key = tuple(spec)
    f = _FONT_CACHE.get(key)
    if f is None:
        f = QFont(str(key[0]))
        f.setPixelSize(int(key[1]))
        f.setBold(any(str(x).lower() == "bold" for x in key[2:]))
        _FONT_CACHE[key] = f
    return f


def _label_style(color: str) -> str:
    return f"color: {color}; background: transparent;"


def _pill_style(color: str) -> str:
    return (f"QLabel {{ background-color: {PILL_BG}; color: {color};"
            " border-radius: 12px; padding: 6px 10px; }")


def _label(text, font, color=BODY, wrap: bool = False, align=None) -> QLabel:
    lab = QLabel(text)
    lab.setFont(_qfont(font))
    lab.setTextFormat(Qt.PlainText)
    lab.setStyleSheet(_label_style(color))
    if wrap:
        lab.setWordWrap(True)
        lab.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    if align is not None:
        lab.setAlignment(align)
    return lab


def _pill(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setFont(_qfont(FONT_PILL))
    lab.setStyleSheet(_pill_style(THEMES["dark"]["pill_tx"]))
    return lab


def _style_button(btn, bg, hover, fg, radius: int = 8, align: str = "center"):
    btn.setStyleSheet(
        f"QPushButton {{ background-color: {bg}; color: {fg}; border: none;"
        f" border-radius: {radius}px; padding: 4px 10px; text-align: {align}; }}"
        f" QPushButton:hover {{ background-color: {hover}; }}"
        f" QPushButton:pressed {{ background-color: {hover}; }}"
        f" QPushButton:disabled {{ background-color: #2a2a2a; color: #777777; }}"
    )


def _btn(text, font=FONT_BODY, command=None, bg=BTN_BG, hover=BTN_HOVER,
         fg="#DCE4EE", width=None, height: int = 30, radius: int = 8,
         expand: bool = False, align: str = "center") -> QPushButton:
    b = QPushButton(text)
    b.setFont(_qfont(font))
    b.setCursor(Qt.PointingHandCursor)
    if width is not None:
        b.setFixedWidth(width)
    if height is not None:
        b.setFixedHeight(height)
    if expand:
        b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    _style_button(b, bg, hover, fg, radius, align)
    if command is not None:
        b.clicked.connect(lambda _=False, fn=command: fn())
    return b


def _card(parent, bg=CARD_BG, radius: int = 12) -> QFrame:
    f = QFrame(parent)
    f.setObjectName("CardFrame")
    f.setStyleSheet(
        f"QFrame#CardFrame {{ background-color: {bg};"
        f" border: 1px solid {CARD_BORDER}; border-radius: {radius}px; }}")
    return f


def _scroll_area(parent, bg=CARD_BG, radius: int = 12, fixed_height=None):
    sa = QScrollArea(parent)
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setStyleSheet(
        f"QScrollArea {{ background-color: {bg}; border: none;"
        f" border-radius: {radius}px; }}")
    inner = QWidget()
    inner.setObjectName("ScrollInner")
    inner.setStyleSheet("QWidget#ScrollInner { background: transparent; }")
    lay = QVBoxLayout(inner)
    lay.setContentsMargins(8, 8, 8, 8)
    lay.setSpacing(6)
    lay.setAlignment(Qt.AlignTop)
    sa.setWidget(inner)
    if fixed_height is not None:
        sa.setFixedHeight(fixed_height)
    return sa, inner, lay


def _clear_layout(lay):
    while lay.count():
        item = lay.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        else:
            child = item.layout()
            if child is not None:
                _clear_layout(child)


def set_text(widget, text: str, **kw):
    """ตั้งข้อความเฉพาะตอนเปลี่ยนจริง (กัน redraw ฟรีๆ ทุก poll)"""
    try:
        if widget.text() != text:
            widget.setText(text)
            color = kw.get("text_color")
            if color is not None:
                widget.setStyleSheet(_label_style(color))
    except Exception:
        pass


class RbxWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.resize_cb = None
        self.close_cb = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.resize_cb:
            self.resize_cb()

    def closeEvent(self, event):
        if self.close_cb:
            cb = self.close_cb
            self.close_cb = None
            cb()
        super().closeEvent(event)


class LogBox(QPlainTextEdit):
    def keyPressEvent(self, event):
        mods = event.modifiers()
        key = event.key()
        if (mods & Qt.ControlModifier) and key in (
                Qt.Key_C, Qt.Key_A, Qt.Key_Insert):
            super().keyPressEvent(event)
        else:
            event.ignore()


def _app_stylesheet() -> str:
    return f"""
QTabWidget::pane {{
    border: 1px solid {CARD_BORDER};
    border-radius: 12px;
    background-color: {ROOT_BG};
    top: -1px;
}}
QTabBar::tab {{
    background-color: {CARD_BG};
    color: {MUTED};
    border: 1px solid {CARD_BORDER};
    border-bottom: none;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    padding: 8px 20px;
    margin-right: 4px;
    font-weight: bold;
}}
QTabBar::tab:selected {{
    background-color: #0d1f16;
    color: {NEON};
}}
QTabBar::tab:hover {{ color: {NEON}; }}
QLineEdit {{
    background-color: #343638;
    color: #DCE4EE;
    border: 2px solid #565B5E;
    border-radius: 6px;
    padding: 3px 8px;
    selection-background-color: {NEON_DIM};
    selection-color: #000000;
}}
QLineEdit:focus {{ border: 2px solid {BTN_BG}; }}
QComboBox {{
    background-color: {BTN_BG};
    color: #DCE4EE;
    border: none;
    border-radius: 6px;
    padding: 4px 10px;
}}
QComboBox:hover {{ background-color: {BTN_HOVER}; }}
QComboBox:disabled {{ background-color: #3a3f55; color: #8b8f9c; }}
QComboBox QAbstractItemView {{
    background-color: #0A0F0B;
    color: {BODY};
    border: 1px solid {CARD_BORDER};
    selection-background-color: #1d5c38;
    selection-color: {BODY};
    outline: 0;
}}
QPlainTextEdit {{
    background-color: #000000;
    color: {NEON};
    border: none;
    border-radius: 8px;
    padding: 6px;
    selection-background-color: #1d5c38;
    selection-color: {BODY};
}}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {CARD_BORDER};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {NEON_DIM}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QCheckBox {{
    color: {BODY};
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 38px;
    height: 20px;
    border-radius: 10px;
    background-color: #4A4D50;
    border: 1px solid #4A4D50;
}}
QCheckBox::indicator:checked {{
    background-color: {BTN_BG};
    border: 1px solid {BTN_BG};
}}
QToolTip {{
    background-color: #0A0F0B;
    color: {BODY};
    border: 1px solid {CARD_BORDER};
    padding: 8px;
}}
QMessageBox, QInputDialog {{
    background-color: {CARD_BG};
}}
QMessageBox QLabel, QInputDialog QLabel {{
    color: {BODY};
}}
QMessageBox QPushButton, QInputDialog QPushButton {{
    background-color: {BTN_BG};
    color: white;
    border: none;
    border-radius: 6px;
    padding: 5px 14px;
    min-width: 70px;
}}
QMessageBox QPushButton:hover, QInputDialog QPushButton:hover {{
    background-color: {BTN_HOVER};
}}
"""


def main():
    holder = Holder()
    q: queue.Queue = queue.Queue()
    engine = AfkEngine(q)
    engine.start()
    stat_thread = StatsThread(q)
    stat_thread.start()
    discovery = DiscoveryThread(q)
    discovery.start()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    pal = app.palette()
    pal.setColor(QPalette.Window, QColor(ROOT_BG))
    pal.setColor(QPalette.WindowText, QColor(BODY))
    pal.setColor(QPalette.Base, QColor(CARD_BG))
    pal.setColor(QPalette.AlternateBase, QColor("#0f1712"))
    pal.setColor(QPalette.Text, QColor(BODY))
    pal.setColor(QPalette.Button, QColor("#1a2b22"))
    pal.setColor(QPalette.ButtonText, QColor(BODY))
    pal.setColor(QPalette.Highlight, QColor(NEON_DIM))
    pal.setColor(QPalette.HighlightedText, QColor("#000000"))
    pal.setColor(QPalette.ToolTipBase, QColor(CARD_BG))
    pal.setColor(QPalette.ToolTipText, QColor(BODY))
    pal.setColor(QPalette.PlaceholderText, QColor("#9B9B9B"))
    app.setPalette(pal)
    app.setFont(_qfont(FONT_BODY))
    app.setStyleSheet(_app_stylesheet())

    def log(msg: str):
        q.put(("log", f"{time.strftime('%H:%M:%S')}  {msg}"))

    root = RbxWindow()
    root.setWindowTitle("RbxHub")
    root.resize(600, 860)
    try:  # เปิดกลางจอหลัก
        _sw, _sh = screen_work_size()
        root.move(max(0, (_sw - 600) // 2), max(0, (_sh - 860) // 2))
    except Exception:
        pass
    root.setMinimumSize(600, 860)  # กันย่อจน UI เบียดเละ
    try:  # บอก Windows ว่านี่คือแอป RbxHub (ทาสก์บาร์จะได้ไม่ไปดึงไอคอน pythonw)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RbxHub.App")
    except Exception:
        pass
    try:  # ไอคอน title bar + ทาสก์บาร์
        _icon = QIcon(os.path.join(BASE_DIR, "logo.ico"))
        if _icon.isNull():
            _icon = QIcon(os.path.join(BASE_DIR, "logo.png"))
        root.setWindowIcon(_icon)
    except Exception:
        pass

    tabs = QTabWidget(root)
    tabs.tabBar().setFont(_qfont(FONT_BODY_B))
    root_lay = QVBoxLayout(root)
    root_lay.setContentsMargins(8, 8, 8, 8)
    root_lay.addWidget(tabs)
    page = QWidget()
    code_page = QWidget()
    help_page = QWidget()
    tabs.addTab(page, "🎮 หลัก")
    tabs.addTab(code_page, "🎁 Code")
    tabs.addTab(help_page, "📖 วิธีใช้")

    # ---- Tab 📖 วิธีใช้ ----
    help_lay = QVBoxLayout(help_page)
    help_lay.setContentsMargins(20, 12, 20, 12)
    help_lay.setSpacing(10)
    help_lay.addWidget(_label("📖 วิธีใช้", FONT_TITLE, HEAD))
    for _step in [
        "1. กดปุ่ม ＋ เพิ่มจอ (ปกติ) หรือ ＋ เพิ่มจอ (ประหยัด) เปิดกี่จอก็ได้ แล้ว login เองทีละจอ\n   (ครั้งแรกโปรแกรมจะปิด Roblox เดิมแล้วเปิดโหมดให้เอง)",
        "2. กดปุ่ม ✏️ ตั้งชื่อจอ เช่น จอหลัก / จอไก่ จะได้ไม่สับสน",
        "3. ในการ์ดแต่ละจอ: กดปุ่ม ANTI AFK ON แล้วเลือกโหมด\n   • ซูม 5+5 = ปลอดภัยสุด ตัวไม่ขยับ\n   • ซูม 3+3 + โดด 2 = เห็นชัดว่ากันติด",
        "4. ตั้งนาที (ปกติ 9) แล้วกด ▶ เริ่ม ปล่อยทิ้งได้เลย",
        "5. ห้าม minimize จอเกม เปิดทิ้งไว้เฉยๆ ได้",
        "6. จัดจอ: ปุ่ม 🧩 2x2/3x2 เรียงอัตโนมัติ หรือจัดเองแล้วกด 💾 จำตำแหน่ง",
        "7. ติ๊ก 🔄 ไว้ถ้าอยากให้เปิดจอใหม่เองตอนหลุด (ได้จอเปล่า ต้อง login ใหม่เอง)",
        "8. ปุ่ม 🔋 โหมดประหยัด ต่อจอ: ย่อจอเล็ก + จำกัด CPU ไม่เกิน 10% + Idle priority/EcoQoS\n   + trim RAM เป็นระยะ (ปิด ANTI AFK ของจอนั้นอัตโนมัติ กดซ้ำเพื่อกลับค่าปกติ)",
        "9. ปุ่ม ＋ เพิ่มจอ (ปกติ) = เปิดจอเล่นเต็ม FPS/กราฟิกตามค่าปกติ • ＋ เพิ่มจอ (ประหยัด) = ตั้ง 15 FPS + กราฟิก 1\n   ให้จอใหม่ชั่วคราว แล้วคืนค่าเดิมหลัง 6 วิ (มีผลเฉพาะจอที่เปิดใหม่เท่านั้น)",
        "10. ในการ์ดแต่ละจอโชว์ CPU% และ RAM ที่จอนั้นใช้อยู่ (อัปเดตทุก 5 วิ)",
        "ทิป: มุมขวาบนดู CPU/RAM รวมทุกจอ • ปุ่ม ❌ ปิดเฉพาะจอนั้น\nช่วงกัน AFK เมาส์จะวูบไปกลางจอเกมแป๊บเดียวแล้วกลับเอง",
    ]:
        help_lay.addWidget(_label(_step, FONT_HELP, BODY, wrap=True))
    help_lay.addStretch(1)

    # ---- Tab 🎁 Code: ค้นหาโค้ดเกม (ไฟล์ codes.py ทำงาน, ไม่แตะระบบเดิม) ----
    code_lay = QVBoxLayout(code_page)
    code_lay.setContentsMargins(16, 12, 16, 12)
    code_lay.setSpacing(6)
    code_title = _label("🎁 ค้นหาโค้ดเกม", FONT_TITLE, HEAD)
    code_title.setContentsMargins(4, 0, 0, 0)
    code_lay.addWidget(code_title)
    coderow = QHBoxLayout()
    coderow.setContentsMargins(4, 0, 4, 0)
    coderow.setSpacing(8)
    code_entry = QLineEdit()
    code_entry.setPlaceholderText("ชื่อเกม...")
    code_entry.setFont(_qfont(FONT_BODY))
    code_entry.setFixedHeight(32)
    coderow.addWidget(code_entry, 1)
    code_search_btn = _btn("🔍 ค้นหา", FONT_BODY_B,
                           command=lambda: do_code_search(),
                           bg=NEON_DIM, hover=NEON, fg="black",
                           width=100, height=32)
    coderow.addWidget(code_search_btn)
    code_lay.addLayout(coderow)
    suggest_frame = QWidget(code_page)
    suggest_lay = QVBoxLayout(suggest_frame)
    suggest_lay.setContentsMargins(4, 0, 4, 0)
    suggest_lay.setSpacing(2)
    suggest_frame.setVisible(False)
    code_lay.addWidget(suggest_frame)
    suggest_timer = QTimer(root)
    suggest_timer.setSingleShot(True)
    suggest_timer.timeout.connect(
        lambda: start_suggest(code_entry.text().strip()))

    def hide_suggest():
        suggest_frame.setVisible(False)

    def pick_suggest(name: str):
        hide_suggest()
        code_entry.setText(name)
        do_code_search()

    def start_suggest(txt: str):
        def worker():
            try:
                items = codes_mod.suggest_games(txt)
            except Exception:
                items = []
            q.put(("codes_suggest", (txt, items)))

        threading.Thread(target=worker, daemon=True).start()

    def on_code_text(_txt=None):
        if suggest_timer.isActive():
            suggest_timer.stop()
        if len(code_entry.text().strip()) < 2:
            hide_suggest()
            return
        suggest_timer.start(400)

    class _CodeEntryFilter(QObject):
        def eventFilter(self, obj, event):
            if obj is code_entry:
                if event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
                    hide_suggest()
                    return True
                if event.type() == QEvent.FocusOut:
                    QTimer.singleShot(150, hide_suggest)
            return super().eventFilter(obj, event)

    _code_filter = _CodeEntryFilter()
    code_entry.installEventFilter(_code_filter)
    code_entry.textEdited.connect(on_code_text)
    code_entry.returnPressed.connect(lambda: do_code_search())
    code_status = _label("", FONT_SMALL, MUTED)
    code_status.setContentsMargins(4, 0, 0, 0)
    code_lay.addWidget(code_status)
    code_results, code_results_inner, code_results_lay = _scroll_area(
        code_page, bg=CARD_BG, radius=12)
    code_lay.addWidget(code_results, 1)

    def clear_codes_ui():
        _clear_layout(code_results_lay)

    def fit_text(s: str, n: int) -> str:
        """ตัดข้อความให้ยาวเท่ากันทุกแถว (เกินเติม …)"""
        s = (s or "").strip()
        return s if len(s) <= n else s[:n - 1] + "…"

    def mark_copied(code: str, lab, btn):
        """ก๊อป + มาร์คว่าใช้โค้ดนี้แล้ว (กดซ้ำก๊อปใหม่ได้ มาร์คไม่หาย)"""
        try:
            QApplication.clipboard().setText(code)
        except Exception:
            pass
        try:
            t = lab.text()
            if not t.startswith("✓ "):
                lab.setText("✓ " + t)
            lab.setStyleSheet(_label_style(NEON))
            btn.setText("✓")
            btn.setFixedWidth(100)
            _style_button(btn, NEON_DIM, NEON, "black")
        except Exception:
            pass
        code_status.setText(f"📋 คัดลอก {code} แล้ว")

    def render_codes(data: dict):
        clear_codes_ui()
        if data.get("error"):
            code_results_lay.addWidget(
                _label("⚠️ " + data["error"], FONT_BODY, BODY))
            return
        head = f"ผลค้น '{data.get('game', '')}'"
        if data.get("cached"):
            head += " (จากที่จำไว้)"
        if data.get("at"):
            head += f" • ค้นเมื่อ {data['at']}"
        code_results_lay.addWidget(_label(head, FONT_BODY_B, HEAD))
        code_results_lay.addWidget(
            _label("โค้ดอาจหมดอายุได้ ลองทีละตัวในเกม", FONT_SMALL, MUTED))
        for site in data.get("results", []):
            f = _card(code_results_inner)
            code_results_lay.addWidget(f)
            cl = QVBoxLayout(f)
            cl.setContentsMargins(12, 8, 12, 8)
            cl.setSpacing(4)
            top2 = QHBoxLayout()
            site_title = _label(site["title"][:60], FONT_BODY_B, HEAD)
            site_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            top2.addWidget(site_title)
            top2.addStretch(1)
            top2.addWidget(_btn("🌐 เปิดเว็บ", FONT_BODY,
                                command=lambda u=site["url"]: webbrowser.open(u),
                                bg="#1F6FEB", hover="#388BFD", fg="white",
                                width=100, height=30))
            cl.addLayout(top2)
            if site.get("error"):
                cl.addWidget(_label("⚠️ " + site["error"], FONT_SMALL, MUTED))
                if not site.get("codes"):
                    continue
            head2 = QGridLayout()
            head2.setHorizontalSpacing(8)
            head2.setColumnMinimumWidth(0, 190)
            head2.setColumnStretch(1, 1)
            head2.setColumnMinimumWidth(2, 100)
            head2.addWidget(_label("CODE", FONT_SMALL, MUTED), 0, 0, Qt.AlignLeft)
            head2.addWidget(_label("ของรางวัล", FONT_SMALL, MUTED), 0, 1, Qt.AlignLeft)
            cl.addLayout(head2)
            for c in site.get("codes", []):
                r = QGridLayout()
                r.setHorizontalSpacing(8)
                r.setColumnMinimumWidth(0, 190)
                r.setColumnStretch(1, 1)
                r.setColumnMinimumWidth(2, 100)
                is_fresh = bool(c.get("fresh") or c.get("flag_new"))
                code_txt = ("🆕 " if is_fresh else "") + fit_text(
                    c["code"], 20 if is_fresh else 22)
                lab = _label(code_txt, FONT_CODE, BODY)
                r.addWidget(lab, 0, 0, Qt.AlignLeft)
                full_rw = (c.get("reward", "") or "").strip()
                rl = _label(fit_text(full_rw, 30), FONT_BODY, MUTED)
                rl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                rl.setToolTip(c["code"] + (f"\n{full_rw}" if full_rw else ""))
                r.addWidget(rl, 0, 1)
                btn = _btn("📋 copy", FONT_BODY, bg=BTN_BG, hover=BTN_HOVER,
                           fg="white", width=100, height=28)
                btn.clicked.connect(
                    lambda _=False, v=c["code"], L=lab, B=btn: mark_copied(v, L, B))
                r.addWidget(btn, 0, 2, Qt.AlignRight)
                cl.addLayout(r)

    def do_code_search():
        hide_suggest()
        game = code_entry.text().strip()
        if not game:
            code_status.setText("พิมพ์ชื่อเกมก่อน")
            return
        code_status.setText(f"⏳ กำลังค้น '{game}' … (10-30 วิ)")
        clear_codes_ui()

        def worker():
            try:
                data = codes_mod.search_codes(game)
            except Exception as e:
                data = {"game": game, "cached": False, "at": "", "results": [],
                        "error": f"ค้นไม่ได้: {e}"}
            q.put(("codes_done", data))

        threading.Thread(target=worker, daemon=True).start()

    def ask_yes_no(title: str, text: str) -> bool:
        return QMessageBox.question(
            root, title, text,
            QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes

    def show_error(title: str, text: str):
        QMessageBox.critical(root, title, text)

    def show_info(title: str, text: str):
        QMessageBox.information(root, title, text)

    # ---- แถบบน: ชื่อ + สถิติ ----
    page_lay = QVBoxLayout(page)
    page_lay.setContentsMargins(16, 10, 16, 6)
    page_lay.setSpacing(4)
    top_w = QWidget(page)
    top_l = QHBoxLayout(top_w)
    top_l.setContentsMargins(0, 0, 0, 0)
    top_l.setSpacing(0)
    try:  # โลโก้หัวโปรแกรม (52px) อยู่ซ้ายสุด
        _pm = QPixmap(os.path.join(BASE_DIR, "logo.png"))
        if not _pm.isNull():
            _logo_lab = QLabel()
            _logo_lab.setPixmap(_pm.scaled(
                52, 52, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            _logo_lab.setFixedSize(52, 52)
            _logo_lab.setAlignment(Qt.AlignCenter)
            _logo_lab.setStyleSheet("background: transparent;")
            top_l.addWidget(_logo_lab)
            top_l.addSpacing(10)
    except Exception:
        pass
    top_l.addWidget(_label("RbxHub", FONT_TITLE, HEAD))
    top_l.addStretch(1)
    page_lay.addWidget(top_w)

    # ---- แถบ dashboard: จำนวนจอ / cpu / ram / แรมเครื่อง ----
    stats_w = QWidget(page)
    stats_l = QHBoxLayout(stats_w)
    stats_l.setContentsMargins(0, 0, 0, 0)
    stats_l.setSpacing(4)
    inst_pill = _pill("● 0 จอ")
    cpu_pill = _pill("● cpu --")
    ram_pill = _pill("● ram --")
    sysram_pill = _pill("● แรมเครื่อง --")
    for _p in (inst_pill, cpu_pill, ram_pill, sysram_pill):
        stats_l.addWidget(_p)
    stats_l.addStretch(1)
    page_lay.addWidget(stats_w)

    count_line = _label("", FONT_HEAD, MUTED)
    count_line.setAlignment(Qt.AlignCenter)
    page_lay.addWidget(count_line)

    # ---- การ์ดจอเกม (เลื่อนดูได้ กด + เพิ่มไม่จำกัด) ----
    cards, cards_inner, cards_lay = _scroll_area(
        page, bg=CARD_BG, radius=12, fixed_height=220)
    page_lay.addWidget(cards)
    widgets: dict = {}  # hwnd -> {frame, title, info, status, afk_btn, mode_combo, save_btn}

    nicks = load_nicks()

    def name_of(idx: int) -> str:
        return nicks.get(str(idx), f"จอที่ {idx}")

    def add_card(hwnd: int, pid: int, idx: int):
        f = _card(cards_inner)
        v = QVBoxLayout(f)
        v.setContentsMargins(12, 8, 12, 8)
        v.setSpacing(4)
        r1 = QHBoxLayout()
        r1.setSpacing(8)
        title = _label(name_of(idx), FONT_CARD, HEAD)
        info = _label("", FONT_SMALL, MUTED)
        info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        r1.addWidget(title)
        r1.addWidget(info, 1)
        edit_btn = _btn("✏️", ("Segoe UI Emoji", 14),
                        command=lambda h=hwnd: rename_window(h),
                        bg="#3a3f55", hover=BTN_HOVER, fg="#DCE4EE",
                        width=42, height=28)
        close_btn = _btn("❌", FONT_BODY,
                         command=lambda h=hwnd: close_window(h),
                         bg="#5a2d2d", hover="#7a3d3d", fg=BODY,
                         width=38, height=28)
        r1.addWidget(edit_btn)
        r1.addWidget(close_btn)
        v.addLayout(r1)
        r2 = QHBoxLayout()
        r2.setSpacing(8)
        afk_btn = _btn("ANTI AFK OFF", FONT_BODY_B,
                       command=lambda h=hwnd: toggle_afk(h),
                       bg="#3a3f55", hover="#4a5068", fg="#DCE4EE",
                       width=140, height=28)
        mode_combo = QComboBox()
        mode_combo.addItems(MODE_NAMES)
        mode_combo.setCurrentIndex(0)
        mode_combo.setFont(_qfont(FONT_BODY))
        mode_combo.setFixedWidth(150)
        mode_combo.setFixedHeight(28)
        mode_combo.currentTextChanged.connect(
            lambda _v, h=hwnd: sync_slot(h))
        save_btn = _btn("โหมดประหยัด OFF", FONT_BODY_B,
                        command=lambda h=hwnd: toggle_power_save(h),
                        bg="#3a3f55", hover="#4a5068", fg="#DCE4EE",
                        width=165, height=28)
        status = _label("", FONT_SMALL, MUTED)
        status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        usage = _label("CPU -- • RAM --", FONT_SMALL, MUTED)
        r2.addWidget(afk_btn)
        r2.addWidget(mode_combo)
        r2.addWidget(save_btn)
        r2.addStretch(1)
        v.addLayout(r2)
        r3 = QHBoxLayout()
        r3.setSpacing(8)
        r3.addWidget(status, 1)
        r3.addWidget(usage)
        v.addLayout(r3)
        cards_lay.addWidget(f)
        widgets[hwnd] = {"frame": f, "title": title, "info": info,
                         "status": status, "usage": usage, "afk_btn": afk_btn,
                         "mode_combo": mode_combo, "save_btn": save_btn,
                         "power_save": False, "idx": idx,
                         "pid": pid, "born": time.time(), "active_at": time.time(),
                         "cpu_last": None, "cpu_now": None, "ram_now": None,
                         "ps_trim_at": 0.0}
        engine.slots[hwnd] = {"enabled": False, "mode": MODE_NAMES[0],
                              "last": "-", "fails": 0, "alerted": False,
                              "power_save": False, "pid": pid, "name": name_of(idx)}

    def sync_slot(hwnd: int):
        w = widgets.get(hwnd)
        st = engine.slots.get(hwnd)
        if not w or not st:
            return
        st["mode"] = w["mode_combo"].currentText()
        paint_slot(hwnd)

    def toggle_afk(hwnd: int):
        w = widgets.get(hwnd)
        st = engine.slots.get(hwnd)
        if not st or (w and w.get("power_save")):
            return
        st["enabled"] = not st["enabled"]
        paint_slot(hwnd)
        log(f"{'🟢 เปิด' if st['enabled'] else '⚫ ปิด'} AFK {st['name']}")

    def apply_power_save(hwnd: int, w: dict, on: bool, log_it: bool = False):
        st = engine.slots.get(hwnd)
        pid = int(st["pid"] if st else w.get("pid", 0))
        name = st["name"] if st else w.get("title", "")
        if on:
            if st and st.get("enabled"):
                st["enabled"] = False
                if log_it:
                    log(f"⚫ ปิด AFK {name} (เข้าโหมดประหยัด)")
            place = save_window_placement(hwnd)
            w["ps_place"] = place
            minimize_small_for_power_save(hwnd, place)
            w["ps_proc"] = enable_process_power_save(pid)
            w["ps_trim_at"] = time.time()
            w["power_save"] = True
            if st:
                st["power_save"] = True
            if log_it:
                log(f"🔋 {name} เปิดโหมดประหยัด (ย่อจอ {POWER_SAVE_W}x{POWER_SAVE_H} + CPU ≤{POWER_SAVE_CPU_PCT}% + Idle/EcoQoS + trim RAM)")
                if not (w["ps_proc"] or {}).get("job"):
                    log(f"⚠️ จำกัด CPU {name} ไม่สำเร็จ (ใช้ priority/EcoQoS แทน)")
        else:
            restore_window_placement(hwnd, w.pop("ps_place", None))
            restore_process_power_save(pid, w.pop("ps_proc", None))
            w["power_save"] = False
            if st:
                st["power_save"] = False
            if log_it:
                log(f"🔋 {name} ปิดโหมดประหยัด (คืนค่าปกติ)")

    def toggle_power_save(hwnd: int):
        w = widgets.get(hwnd)
        st = engine.slots.get(hwnd)
        if not w or not st:
            return
        on = not w.get("power_save", False)
        apply_power_save(hwnd, w, on, log_it=True)
        paint_slot(hwnd)

    def clear_power_save(hwnd: int):
        w = widgets.get(hwnd)
        if w and w.get("power_save"):
            apply_power_save(hwnd, w, False, log_it=False)

    def rename_window(hwnd: int):
        w = widgets.get(hwnd)
        st = engine.slots.get(hwnd)
        if not w or not st:
            return
        name, ok = QInputDialog.getText(
            root, "ตั้งชื่อจอ",
            f"ตั้งชื่อ {st['name']} (เช่น จอหลัก / จอไก่):")
        if not ok:
            return
        name = (name or "").strip()
        if not name:
            return
        nicks[str(w["idx"])] = name
        save_nicks(nicks)
        st["name"] = name
        set_text(w["title"], name)
        log(f"✏️ ตั้งชื่อจอที่ {w['idx']} = {name}")

    def close_window(hwnd: int):
        st = engine.slots.get(hwnd)
        if not st:
            return
        if not ask_yes_no("ปิดจอ", f"ปิด {st['name']} (pid {st['pid']})?"):
            return
        intentional_close_until[0] = time.time() + 15
        subprocess.run(["taskkill", "/F", "/PID", str(st["pid"])],
                       capture_output=True, timeout=15, creationflags=NW)
        log(f"❌ ปิด {st['name']} แล้ว")
        QTimer.singleShot(1500, discovery.request)

    # ---- จัดการหน้าต่างหลายจอ ----
    intentional_close_until = [0.0]  # เวลาที่การหายไปของจอ = เราตั้งใจปิดเอง

    def ordered_hwnds():
        return sorted(widgets.keys())

    def focus_all():
        wins = ordered_hwnds()
        if not wins:
            return
        for hwnd in wins:
            clear_power_save(hwnd)
            try:
                user32.ShowWindow(hwnd, SW_RESTORE)
            except Exception:
                pass
        force_foreground(wins[-1])
        log(f"🔍 ดึง {len(wins)} จอขึ้นหน้าแล้ว")

    def minimize_all():
        for hwnd in ordered_hwnds():
            try:
                user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
            except Exception:
                pass
        log("📥 พับทุกจอแล้ว")

    def close_all():
        if not widgets:
            return
        if not ask_yes_no("ปิดทั้งหมด", f"ปิด Roblox ทั้ง {len(widgets)} จอ?"):
            return
        intentional_close_until[0] = time.time() + 15
        subprocess.run(["taskkill", "/F", "/IM", "RobloxPlayerBeta.exe"],
                       capture_output=True, timeout=15, creationflags=NW)
        log("❌ ปิดทุกจอแล้ว")
        QTimer.singleShot(1500, discovery.request)

    def arrange_fixed():
        """เรียงทุกจอขนาด 816x638 ต่อกันซ้ายไปขวา ขึ้นแถวใหม่เมื่อเต็ม"""
        wins = ordered_hwnds()
        if not wins:
            return
        W, H = 816, 638
        sw, sh = screen_work_size()
        cols = max(1, sw // W)
        for i, hwnd in enumerate(wins):
            r, c = divmod(i, cols)
            clear_power_save(hwnd)
            try:
                user32.ShowWindow(hwnd, SW_RESTORE)
            except Exception:
                pass
            move_window(hwnd, c * W, r * H, W, H)
        log(f"🧩 เรียง {len(wins)} จอขนาด 816x638 แล้ว")

    def save_layout():
        data = {}
        for i, hwnd in enumerate(ordered_hwnds(), start=1):
            try:
                r = RECT()
                if user32.GetWindowRect(hwnd, ctypes.byref(r)):
                    data[str(i)] = [r.left, r.top, r.right - r.left, r.bottom - r.top]
            except Exception:
                pass
        try:
            with open(LAYOUT_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f)
            log(f"💾 จำตำแหน่ง+ขนาด {len(data)} จอแล้ว")
        except Exception as e:
            show_error("บันทึกไม่ได้", str(e))

    def restore_layout():
        try:
            with open(LAYOUT_FILE, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            show_info("ไม่มี layout", "ยังไม่เคยจำ กดจำตำแหน่งก่อน")
            return
        n = 0
        for i, hwnd in enumerate(ordered_hwnds(), start=1):
            rc = data.get(str(i))
            if not rc:
                continue
            clear_power_save(hwnd)
            try:
                user32.ShowWindow(hwnd, SW_RESTORE)
            except Exception:
                pass
            if move_window(hwnd, rc[0], rc[1], rc[2], rc[3]):
                n += 1
        log(f"📐 วางกลับ {n} จอตามที่จำไว้")

    def paint_slot(hwnd: int):
        w = widgets.get(hwnd)
        st = engine.slots.get(hwnd)
        if not w or not st:
            return
        ps = bool(w.get("power_save"))
        if w.get("save_shown") != ps:
            w["save_shown"] = ps
            w["save_btn"].setText("โหมดประหยัด ON" if ps else "โหมดประหยัด OFF")
            _style_button(w["save_btn"],
                          "#6f42c1" if ps else "#3a3f55",
                          "#8a5cf6" if ps else "#4a5068",
                          "white" if ps else "#DCE4EE")
            w["afk_btn"].setEnabled(not ps)
            w["mode_combo"].setEnabled(not ps)
        on = st["enabled"]
        if w.get("afk_on") != on:
            w["afk_on"] = on
            w["afk_btn"].setText("ANTI AFK ON" if on else "ANTI AFK OFF")
            _style_button(w["afk_btn"],
                          "#00C853" if on else "#3a3f55",
                          "#00E676" if on else "#4a5068",
                          "black" if on else "#DCE4EE")
        age = time.time() - w.get("born", time.time())
        if ps:
            set_text(w["status"],
                     f"🔋 โหมดประหยัด — ย่อจอไว้ • CPU ≤{POWER_SAVE_CPU_PCT}% • trim RAM",
                     text_color=POWER_C)
        elif age < 25:
            set_text(w["status"], "⏳ กำลังเปิด…", text_color=WARN)
        elif not on:
            set_text(w["status"], "", text_color=MUTED)
        elif st["fails"]:
            set_text(w["status"], f"🔴 ล้ม {st['fails']} รอบติด (ล่าสุด {st['last']})",
                     text_color=ERR)
        elif st["last"] == "-":
            set_text(w["status"], "")
        elif time.time() - w.get("active_at", time.time()) > 180:
            set_text(w["status"], f"⚠ นิ่งนาน 3+ นาที (ล่าสุด {st['last']})",
                     text_color=WARN)
        else:
            set_text(w["status"], f"🟢 สำเร็จ ล่าสุด {st['last']}", text_color=OK)

    def fmt_uptime(sec: float) -> str:
        sec = max(0, int(sec))
        return f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"

    def apply_windows(wins: list, cpu_map: dict, ts: float):
        now = ts
        seen = set()
        for i, (hwnd, pid) in enumerate(wins, start=1):
            seen.add(hwnd)
            if hwnd not in widgets:
                add_card(hwnd, pid, i)
            else:
                widgets[hwnd]["idx"] = i
                engine.slots[hwnd]["name"] = name_of(i)
                engine.slots[hwnd]["pid"] = pid
                set_text(widgets[hwnd]["title"], name_of(i))
            # เก็บ activity (cpu ขยับ = เกมยังเป็น) — ค่า cpu มาจากเธรดสแกนแล้ว
            cum = cpu_map.get(pid)
            w = widgets[hwnd]
            if w.get("power_save") and not user32.IsIconic(hwnd):
                apply_power_save(hwnd, w, False, log_it=False)
                log(f"🔋 ปิดโหมดประหยัด {engine.slots[hwnd]['name']} (หน้าต่างถูกเปิดขึ้นมา)")
            if cum is not None:
                if w["cpu_last"] is not None and cum > w["cpu_last"]:
                    w["active_at"] = now
                w["cpu_last"] = cum
            up = fmt_uptime(now - w.get("born", now))
            set_text(widgets[hwnd]["info"],
                     f"pid {pid} • {window_state(hwnd)} • ⏱ {up}")
            cpu_txt = "--" if w.get("cpu_now") is None else f"{w['cpu_now']:.1f}%"
            ram_txt = "--" if w.get("ram_now") is None else f"{w['ram_now']} MB"
            set_text(w.get("usage"), f"CPU {cpu_txt} • RAM {ram_txt}")
            paint_slot(hwnd)
        for hwnd in list(widgets.keys()):
            if hwnd not in seen:
                name = widgets[hwnd]["title"].text()
                w_old = widgets[hwnd]
                if w_old.get("power_save"):
                    try:
                        st_old = engine.slots.get(hwnd) or {}
                        restore_process_power_save(
                            int(st_old.get("pid", w_old.get("pid", 0))),
                            w_old.get("ps_proc"))
                    except Exception:
                        pass
                cards_lay.removeWidget(widgets[hwnd]["frame"])
                widgets[hwnd]["frame"].deleteLater()
                del widgets[hwnd]
                engine.slots.pop(hwnd, None)
                if now < intentional_close_until[0]:
                    continue  # เราตั้งใจปิดเอง ไม่ต้องเตือน
                q.put(("alert", f"{name} หายไป (ปิด/แครช/หลุด) — กด ＋ เปิดใหม่เอง"))

    # ---- ปุ่ม + เพิ่มจอ ----
    def ensure_holder() -> bool:
        """เปิดโหมดหลายจอ (ปิด Roblox เดิมก่อนถ้ามี) คืน True ถ้าพร้อมเปิดจอ"""
        if holder.active:
            return True
        if count_roblox() > 0:
            if not ask_yes_no(
                    "ยังเปิด Roblox อยู่",
                    "ต้องปิด Roblox เดิมก่อนแล้วเปิดใหม่ทั้งหมด\n\nกด Yes เพื่อปิดทั้งหมดตอนนี้"):
                return False
            intentional_close_until[0] = time.time() + 15
            subprocess.run(["taskkill", "/F", "/IM", "RobloxPlayerBeta.exe"],
                           capture_output=True, timeout=15, creationflags=NW)
            time.sleep(1)
            if count_roblox() > 0:
                show_error("ปิดไม่หมด", "ยังมี Roblox ค้างอยู่ ปิดให้หมดก่อน")
                return False
        ok, msg = holder.enable()
        if not ok:
            show_error("เปิดโหมดไม่ได้", msg)
            return False
        log("✅ " + msg)
        return True

    def launch_one(profile: bool = True) -> bool:
        exe = find_player_exe()
        if not exe:
            show_error("ไม่เจอ Roblox", "ลง Roblox ตัวปกติก่อน 1 รอบ")
            return False
        prof = {"xml": False, "fflag": False}
        if profile:
            try:
                prof = begin_launch_profile()
            except Exception:
                pass
        else:
            # กันเคสกด "ประหยัด" แล้วรีบกด "ปกติ" ภายใน 6 วิ — คืนไฟล์ก่อนจอปกติจะอ่านค่า
            try:
                restore_launch_profile_now()
            except Exception:
                pass
        try:
            subprocess.Popen([exe, "--app"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, close_fds=False,
                             creationflags=NW)
        except Exception as e:
            if profile:
                try:
                    restore_launch_profile_now()
                except Exception:
                    pass
            show_error("เปิดไม่ติด", str(e))
            return False
        v = file_version(exe)
        vtxt = ".".join(map(str, v)) if v else "?"
        if profile:
            bits = []
            if prof.get("xml"):
                bits.append(f"{LAUNCH_FPS_CAP} FPS")
            if prof.get("fflag"):
                bits.append(f"กราฟิก {LAUNCH_GRAPHICS_LEVEL}")
            extra = f" • {' + '.join(bits)}" if bits else ""
            log(f"🚀 เปิดจอใหม่แล้ว (Roblox v{vtxt}){extra} login เองในจอนั้นได้เลย")
            if not bits:
                log("⚠️ ตั้งค่า FPS/กราฟิกตอนเปิดจอไม่สำเร็จ — เปิดด้วยค่าเดิมของ Roblox")
        else:
            log(f"🚀 เปิดจอใหม่แล้ว (Roblox v{vtxt}) • ค่าปกติ (ไม่จำกัด FPS/กราฟิก) login เองในจอนั้นได้เลย")
        return True

    def add_window(profile: bool = True):
        if not ensure_holder():
            return
        if launch_one(profile):
            QTimer.singleShot(3000, discovery.request)

    add_row = QHBoxLayout()
    add_row.setSpacing(8)
    add_normal_btn = _btn("＋  เพิ่มจอ (ปกติ)", FONT_BIGBTN_SM,
                          command=lambda: add_window(False),
                          bg=NEON_DIM, hover=NEON, fg="black",
                          height=52, radius=12, expand=True)
    add_power_btn = _btn("＋  เพิ่มจอ (ประหยัด)", FONT_BIGBTN_SM,
                         command=lambda: add_window(True),
                         bg="#6f42c1", hover="#8a5cf6", fg="white",
                         height=52, radius=12, expand=True)
    add_row.addWidget(add_normal_btn, 1)
    add_row.addWidget(add_power_btn, 1)
    page_lay.addLayout(add_row)

    # ---- จัดการหน้าต่าง ----
    page_lay.addWidget(_label("🪟 จัดการหน้าต่าง", FONT_HEAD, HEAD))
    mg1 = QHBoxLayout()
    mg1.setSpacing(6)
    mg1.addWidget(_btn("🔍 โฟกัสทั้งหมด", FONT_BODY, command=focus_all,
                       height=30, expand=True), 1)
    mg1.addWidget(_btn("📥 พับทั้งหมด", FONT_BODY, command=minimize_all,
                       height=30, expand=True), 1)
    mg1.addWidget(_btn("❌ ปิดทั้งหมด", FONT_BODY, command=close_all,
                       bg="#5a2d2d", hover="#7a3d3d", fg=BODY,
                       height=30, expand=True), 1)
    page_lay.addLayout(mg1)
    mg2 = QHBoxLayout()
    mg2.setSpacing(6)
    mg2.addWidget(_btn("🧩 เรียงจอ 816x638", FONT_BODY,
                       command=arrange_fixed, height=30, expand=True), 1)
    mg2.addWidget(_btn("💾 จำตำแหน่ง", FONT_BODY,
                       command=save_layout, height=30, expand=True), 1)
    mg2.addWidget(_btn("📐 วางตามจำ", FONT_BODY,
                       command=restore_layout, height=30, expand=True), 1)
    page_lay.addLayout(mg2)

    # ---- แถวควบคุม AFK ----
    page_lay.addWidget(_label("⏱ ควบคุม Anti-AFK", FONT_HEAD, HEAD))
    ctl = QHBoxLayout()
    ctl.setSpacing(6)
    ctl.addWidget(_label("ทุก", FONT_BODY, BODY))
    interval_entry = QLineEdit("9")
    interval_entry.setFont(_qfont(FONT_BODY))
    interval_entry.setAlignment(Qt.AlignCenter)
    interval_entry.setFixedWidth(50)
    interval_entry.setFixedHeight(30)
    ctl.addWidget(interval_entry)
    ctl.addWidget(_label("นาที", FONT_BODY, BODY))
    ctl.addSpacing(2)
    ctl.addWidget(_btn("▶ เริ่ม", FONT_BODY_B,
                       command=lambda: engine.begin(int(interval_entry.text() or 9)),
                       bg=NEON_DIM, hover=NEON, fg="black",
                       width=90, height=30))
    ctl.addWidget(_btn("⏹ หยุด", FONT_BODY_B, command=engine.stop,
                       bg=NEON_DIM, hover=NEON, fg="black",
                       width=90, height=30))
    ctl.addStretch(1)
    page_lay.addLayout(ctl)
    ctl2 = QHBoxLayout()
    ctl2.addWidget(_btn("⚡ ทดสอบทันที", FONT_BODY_B, command=engine.test_now,
                        bg=NEON_DIM, hover=NEON, fg="black",
                        height=30, expand=True))
    page_lay.addLayout(ctl2)

    # ---- log ----
    logbox = LogBox()
    logbox.setReadOnly(True)
    logbox.setFont(_qfont(FONT_LOG))
    logbox.setCursorWidth(0)
    logbox.setFocusPolicy(Qt.ClickFocus)
    logbox.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    logbox.setMinimumHeight(70)
    page_lay.addWidget(logbox, 1)

    def push_log(line: str):
        logbox.appendPlainText(line)
        if logbox.blockCount() > 80:
            cur = QTextCursor(logbox.document())
            cur.movePosition(QTextCursor.Start)
            for _ in range(19):
                cur.movePosition(QTextCursor.NextBlock, QTextCursor.KeepAnchor)
            cur.removeSelectedText()
        sb = logbox.verticalScrollBar()
        sb.setValue(sb.maximum())

    logbar = QHBoxLayout()
    logbar.setSpacing(8)
    beep_cb = QCheckBox("🔔 เสียงเตือน")
    beep_cb.setFont(_qfont(FONT_BODY))
    beep_cb.setChecked(True)
    logbar.addWidget(beep_cb)
    logbar.addStretch(1)

    def copy_log():
        try:
            QApplication.clipboard().setText(logbox.toPlainText())
        except Exception:
            pass
        push_log("📋 คัดลอก log แล้ว")

    logbar.addWidget(_btn("📋 คัดลอก log", FONT_BODY, command=copy_log,
                          bg=BTN_BG, hover=BTN_HOVER, fg="white",
                          width=120, height=30))
    page_lay.addLayout(logbar)

    # หยุดงานวาดทั้งหมดขณะกำลังลากย่อ/ขยาย (Configure มาติดๆ = กำลังลาก)
    resize_state = [0.0]
    root.resize_cb = lambda: resize_state.__setitem__(0, time.time())
    poll_timer = QTimer(root)
    poll_timer.setSingleShot(True)

    _alert_cd = [0.0]
    _res_cd = [0.0]
    _mon = {"cpu": None, "load": None, "hot": 0}

    def poll():
        if time.time() - resize_state[0] < 0.5:
            poll_timer.start(200)  # กำลังลากขอบจอ: พักงานวาด ปล่อยให้เฟรมตามเมาส์
            return
        try:
            _poll_inner()
        except Exception as e:
            # กัน error รอบเดียวฆ่าวงรอบทั้งหมด (เคยทำให้ suggest/นับถอยหลังหยุด)
            push_log(f"⚠️ รอบนี้ข้ามเพื่อกันค้าง: {e}")
        poll_timer.start(500)

    def _poll_inner():
        try:
            while True:
                kind, payload = q.get_nowait()
                if kind == "log":
                    push_log(payload)
                elif kind == "alert":
                    push_log("🔴 " + payload)
                    try:
                        if beep_cb.isChecked():
                            winsound.MessageBeep()
                    except Exception:
                        pass
                    if time.time() - _alert_cd[0] > 300:
                        _alert_cd[0] = time.time()
                        QMessageBox.warning(root, "RbxHub แจ้งเตือน", payload)
                elif kind == "cpu":
                    _mon["cpu"] = payload
                    if payload is None:
                        set_text(cpu_pill, "● cpu --")
                    else:
                        color = OK if payload < 50 else (WARN if payload < 85 else ERR)
                        cpu_pill.setText(f"● cpu {payload}%")
                        cpu_pill.setStyleSheet(_pill_style(color))
                elif kind == "ram":
                    if payload is None:
                        set_text(ram_pill, "● ram --")
                    else:
                        set_text(ram_pill, f"● ram {payload} MB")
                elif kind == "sysram":
                    if payload is None:
                        set_text(sysram_pill, "● แรมเครื่อง --")
                    else:
                        used, total, load = payload
                        _mon["load"] = load
                        color = OK if load < 75 else (WARN if load < 90 else ERR)
                        sysram_pill.setText(f"● แรม {used}/{total} GB")
                        sysram_pill.setStyleSheet(_pill_style(color))
                elif kind == "detail":
                    per_cpu, per_ram = payload
                    for hwnd, w in list(widgets.items()):
                        st = engine.slots.get(hwnd)
                        pid = int(st["pid"] if st else w.get("pid", 0))
                        w["cpu_now"] = per_cpu.get(pid)
                        w["ram_now"] = per_ram.get(pid)
                elif kind == "windows":
                    wins, cpu_map, _ts = payload
                    apply_windows(wins, cpu_map, time.time())
                elif kind == "codes_suggest":
                    txt, items = payload
                    _clear_layout(suggest_lay)
                    if txt == code_entry.text().strip() and items:
                        for name, playing in items:
                            if playing >= 1000:
                                sub = f" ({playing // 1000}k คนเล่น)"
                            elif playing:
                                sub = f" ({playing} คนเล่น)"
                            else:
                                sub = ""
                            suggest_lay.addWidget(_btn(
                                name + sub, FONT_BODY,
                                command=lambda v=name: pick_suggest(v),
                                bg="#1a2b22", hover="#24402f", fg=BODY,
                                height=30, expand=True, align="left"))
                        suggest_frame.setVisible(True)
                    else:
                        hide_suggest()
                elif kind == "codes_done":
                    render_codes(payload)
                    if payload.get("error"):
                        code_status.setText("⚠️ " + payload["error"])
                    else:
                        n = sum(len(s.get("codes", [])) for s in payload.get("results", []))
                        code_status.setText(
                            f"✅ เจอ {n} โค้ด จาก {len(payload.get('results', []))} เว็บ"
                            + (" (จากที่จำไว้)" if payload.get("cached") else ""))
        except queue.Empty:
            pass
        set_text(inst_pill, f"● {len(widgets)} จอ")
        # เตือน CPU/RAM สูงผิดปกติ (ต้องสูง 2 รอบติดกัน + คูลดาวน์ 10 นาที)
        _hot = ((_mon["cpu"] or 0) > 85) or ((_mon["load"] or 0) > 90)
        _mon["hot"] = _mon["hot"] + 1 if _hot else 0
        if _mon["hot"] >= 2:
            _mon["hot"] = 0
            if time.time() - _res_cd[0] > 600:
                _res_cd[0] = time.time()
                q.put(("alert", f"ทรัพยากรสูงผิดปกติ (cpu {_mon['cpu']}% / แรมเครื่อง {_mon['load']}%) — ลองลดกราฟิก/ปิดจอที่ไม่ใช้"))
        # trim RAM ซ้ำเป็นระยะระหว่างอยู่ในโหมดประหยัด
        now_t = time.time()
        for hwnd, w in list(widgets.items()):
            if not w.get("power_save"):
                continue
            if now_t - w.get("ps_trim_at", 0.0) < POWER_SAVE_TRIM_EVERY:
                continue
            st = engine.slots.get(hwnd)
            pid = int(st["pid"] if st else w.get("pid", 0))
            trim_process_ram(pid)
            w["ps_trim_at"] = now_t
        for hwnd in list(widgets.keys()):
            paint_slot(hwnd)
        if not engine.running:
            set_text(count_line, "", text_color=MUTED)
        elif time.time() < engine.snooze_until:
            left = int(engine.snooze_until - time.time())
            set_text(count_line, f"พักอยู่ เหลือ {left // 60:02d}:{left % 60:02d}",
                     text_color=MUTED)
        else:
            left = max(0, int(engine.next_run - time.time()))
            set_text(count_line, f"รอบกัน AFK ต่อไปใน {left // 60:02d}:{left % 60:02d}",
                     text_color=WARN)

    cleaned = [False]

    def cleanup():
        if cleaned[0]:
            return
        cleaned[0] = True
        try:
            restore_launch_profile_now()
        except Exception:
            pass
        for hwnd, w in list(widgets.items()):
            if w.get("power_save"):
                try:
                    apply_power_save(hwnd, w, False, log_it=False)
                except Exception:
                    pass
        try:
            engine.stop("⏹ ปิด Hub")
        except Exception:
            pass
        try:
            engine.shutdown()
        except Exception:
            pass
        try:
            stat_thread.shutdown()
        except Exception:
            pass
        try:
            discovery.shutdown()
        except Exception:
            pass
        try:
            holder.disable()
        except Exception:
            pass

    def on_close():
        cleanup()

    root.close_cb = on_close
    app.aboutToQuit.connect(cleanup)
    poll_timer.timeout.connect(poll)
    poll_timer.start(1000)
    root.show()
    app.exec()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        try:
            with open(os.path.join(BASE_DIR, "hub_error.log"), "a", encoding="utf-8") as f:
                f.write(time.strftime("[%Y-%m-%d %H:%M:%S]\n") + traceback.format_exc() + "\n")
        except Exception:
            pass
        raise
