"""
Pluggable Stop/Resume Bridges for Maestro Double-Safety Guardian (Non-Blocking / Zero-Lag):
1. IIQWorksClickBridge (Default - works immediately on iiQWorks.Sim Basic 1.4 without paid add-ons)
2. TCPSocketBridge     (For vcScript in iiQWorks.Sim Advanced OR Ethernet KRL / custom robot listener)
3. OPCUABridge         (For real KUKA LBR iisy 6 R1300 if OPC UA server is active on KR C5 micro)
"""

import ctypes
import json
import socket
import threading
import time
from pathlib import Path
from typing import Optional, Tuple

import pyautogui

try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.0  # Remove pyautogui's default 100ms pause between every call!


def _find_iiqworks_hwnd() -> Optional[int]:
    try:
        user32 = ctypes.windll.user32
        found_hwnd = None

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def enum_cb(hwnd, _lparam):
            nonlocal found_hwnd
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    title = buf.value
                    if "iiQWorks.Sim" in title or "iiQKA.UI" in title:
                        found_hwnd = hwnd
                        return False
            return True

        user32.EnumWindows(enum_cb, 0)
        return found_hwnd
    except Exception:
        return None


class BaseRobotBridge:
    name: str = "base"

    def __init__(self):
        self.is_paused: bool = False

    def pause(self) -> str:
        self.is_paused = True
        return "DRY_RUN_PAUSE"

    def resume(self) -> str:
        self.is_paused = False
        return "DRY_RUN_RESUME"

    def reset_state(self):
        self.is_paused = False


class IIQWorksClickBridge(BaseRobotBridge):
    """
    Works 100% on iiQWorks.Sim Basic 1.4 (and iiQKA.UI virtual SmartPAD).
    Performs the focus + click in a background thread so the camera video loop NEVER lags.
    """

    name = "iiqworks_click"

    def __init__(self, config_path: Path):
        super().__init__()
        self.config_path = config_path
        self.toggle_xy: Optional[Tuple[int, int]] = None
        self.last_click_ts: float = 0.0
        self._click_lock = threading.Lock()
        self._cached_hwnd: Optional[int] = _find_iiqworks_hwnd()
        self.load()

    def load(self):
        if self.config_path.exists():
            try:
                data = json.loads(self.config_path.read_text(encoding="utf-8"))
                if "toggle_xy" in data and data["toggle_xy"]:
                    self.toggle_xy = (int(data["toggle_xy"][0]), int(data["toggle_xy"][1]))
            except Exception:
                pass

    def calibrate_from_cursor(self) -> Tuple[int, int]:
        pos = pyautogui.position()
        self.toggle_xy = (int(pos.x), int(pos.y))
        self.is_paused = False
        self._cached_hwnd = _find_iiqworks_hwnd()
        self.config_path.write_text(
            json.dumps({"toggle_xy": list(self.toggle_xy)}, indent=2),
            encoding="utf-8",
        )
        return self.toggle_xy

    def test_click(self) -> str:
        if not self.toggle_xy:
            return "NOT_CALIBRATED"
        self._safe_click_async(force=True)
        return f"TEST_CLICKED_{self.toggle_xy}"

    def _do_click(self, xy: Tuple[int, int]):
        with self._click_lock:
            try:
                user32 = ctypes.windll.user32
                hwnd = self._cached_hwnd
                if not hwnd or not user32.IsWindow(hwnd):
                    hwnd = _find_iiqworks_hwnd()
                    self._cached_hwnd = hwnd
                if hwnd:
                    user32.SetForegroundWindow(hwnd)
                    time.sleep(0.025)
                old_pos = pyautogui.position()
                pyautogui.moveTo(xy[0], xy[1], duration=0.0)
                time.sleep(0.015)
                pyautogui.mouseDown(xy[0], xy[1])
                time.sleep(0.025)
                pyautogui.mouseUp(xy[0], xy[1])
                pyautogui.moveTo(old_pos.x, old_pos.y, duration=0.0)
            except Exception:
                pass

    def _safe_click_async(self, force: bool = False) -> bool:
        if not self.toggle_xy:
            return False
        now = time.time()
        if not force and (now - self.last_click_ts < 0.35):
            return False
        self.last_click_ts = now
        xy = self.toggle_xy
        threading.Thread(target=self._do_click, args=(xy,), daemon=True).start()
        return True

    def pause(self) -> str:
        if not self.toggle_xy:
            return "NOT_CALIBRATED (press C over iiQWorks Play/Pause button)"
        if self.is_paused:
            return "ALREADY_PAUSED"
        if self._safe_click_async():
            self.is_paused = True
            return f"IIQWORKS_PAUSED_AT_{self.toggle_xy}"
        return "CLICK_DEBOUNCED"

    def resume(self) -> str:
        if not self.toggle_xy:
            self.is_paused = False
            return "NOT_CALIBRATED"
        if not self.is_paused:
            return "ALREADY_RUNNING"
        if self._safe_click_async():
            self.is_paused = False
            return f"IIQWORKS_RESUMED_AT_{self.toggle_xy}"
        return "CLICK_DEBOUNCED"


class TCPSocketBridge(BaseRobotBridge):
    """Sends PAUSE\\n / RESUME\\n over TCP (non-blocking)."""

    name = "tcp_socket"

    def __init__(self, host: str = "127.0.0.1", port: int = 50007):
        super().__init__()
        self.host = host
        self.port = port

    def _send_async(self, msg: str):
        def worker():
            try:
                with socket.create_connection((self.host, self.port), timeout=0.4) as s:
                    s.sendall((msg + "\n").encode("utf-8"))
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def pause(self) -> str:
        if self.is_paused:
            return "ALREADY_PAUSED"
        self.is_paused = True
        self._send_async("PAUSE")
        return f"TCP_SENT_PAUSE_TO_{self.host}:{self.port}"

    def resume(self) -> str:
        if not self.is_paused:
            return "ALREADY_RUNNING"
        self.is_paused = False
        self._send_async("RESUME")
        return f"TCP_SENT_RESUME_TO_{self.host}:{self.port}"


class OPCUABridge(BaseRobotBridge):
    """Ready for real KUKA LBR iisy 6 R1300 if OPC UA is active on KR C5 micro."""

    name = "opcua"

    def __init__(self, endpoint: str, node_id: str):
        super().__init__()
        self.endpoint = endpoint
        self.node_id = node_id
        self.client = None
        self.node = None
        try:
            from opcua import Client  # type: ignore

            self.client = Client(endpoint)
            self.client.connect()
            self.node = self.client.get_node(node_id)
        except Exception as exc:
            print(f"[OPCUABridge] Warning: could not connect to {endpoint}: {exc}")

    def _write_async(self, val: bool):
        if self.node is None:
            return

        def worker():
            try:
                self.node.set_value(val)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def pause(self) -> str:
        if self.is_paused:
            return "ALREADY_PAUSED"
        self.is_paused = True
        self._write_async(True)
        return f"OPCUA_WROTE_True_TO_{self.node_id}"

    def resume(self) -> str:
        if not self.is_paused:
            return "ALREADY_RUNNING"
        self.is_paused = False
        self._write_async(False)
        return f"OPCUA_WROTE_False_TO_{self.node_id}"
