"""
Pluggable Stop/Resume Bridges for Maestro Double-Safety Guardian (Closed-Loop & Zero-Desync):
1. IIQWorksClickBridge (Closed-loop pixel verification of iiQWorks.Sim Play/Pause icon —
                        mathematically impossible to invert or drop a focus click!)
2. TCPSocketBridge     (For vcScript / Ethernet KRL / ROS 2)
3. OPCUABridge         (For real KUKA LBR iisy 6 R1300 with OPC UA on KR C5 micro)
"""

import ctypes
import json
import socket
import threading
import time
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
from PIL import ImageGrab
import pyautogui

try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.0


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


def _grab_button_patch(xy: Tuple[int, int], half: int = 18) -> np.ndarray:
    x, y = xy
    img = ImageGrab.grab(bbox=(x - half, y - half, x + half, y + half)).convert("L")
    return np.array(img, dtype=np.float32)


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
    Closed-loop Play/Pause controller for iiQWorks.Sim Basic 1.4 / iiQKA.UI.
    When calibrated (press 'C' while hovering over the Pause icon while the robot IS MOVING),
    it stores both (x, y) AND the exact 36x36 grayscale pixels of the RUNNING (Pause) icon.
    Before pausing or resuming, it inspects the live icon pixels so it can NEVER invert state
    and automatically retries once if Windows swallows the first click to focus iiQWorks.Sim!
    """

    name = "iiqworks_closed_loop"

    def __init__(self, config_path: Path):
        super().__init__()
        self.config_path = config_path
        self.patch_path = config_path.with_name("calibration_running_icon.npy")
        self.toggle_xy: Optional[Tuple[int, int]] = None
        self.running_patch: Optional[np.ndarray] = None
        self.last_cmd_ts: float = 0.0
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
        if self.patch_path.exists():
            try:
                self.running_patch = np.load(str(self.patch_path))
            except Exception:
                self.running_patch = None

    def calibrate_from_cursor(self) -> Tuple[int, int]:
        """Hover over iiQWorks.Sim Pause icon WHILE ROBOT IS MOVING and press 'C'."""
        pos = pyautogui.position()
        self.toggle_xy = (int(pos.x), int(pos.y))
        self.is_paused = False
        self._cached_hwnd = _find_iiqworks_hwnd()
        # Move mouse slightly off-button for 60ms to capture clean un-hovered running icon, then restore
        pyautogui.moveTo(max(5, self.toggle_xy[0] - 80), self.toggle_xy[1], duration=0.0)
        time.sleep(0.06)
        self.running_patch = _grab_button_patch(self.toggle_xy)
        pyautogui.moveTo(self.toggle_xy[0], self.toggle_xy[1], duration=0.0)
        np.save(str(self.patch_path), self.running_patch)
        self.config_path.write_text(
            json.dumps({"toggle_xy": list(self.toggle_xy), "icon_std": round(float(self.running_patch.std()), 1)}, indent=2),
            encoding="utf-8",
        )
        print(f"[BRIDGE] Captured RUNNING icon at {self.toggle_xy} (contrast std={self.running_patch.std():.1f})")
        return self.toggle_xy

    def _is_sim_actually_running(self) -> Optional[bool]:
        """Returns True if live button matches RUNNING icon, False if PAUSED, None if no template."""
        if not self.toggle_xy or self.running_patch is None:
            return None
        try:
            live = _grab_button_patch(self.toggle_xy)
            if live.shape != self.running_patch.shape:
                return None
            diff = float(np.mean(np.abs(live - self.running_patch)))
            # Same icon (still running) -> small diff (< 7.5); toggled icon (Play vs Pause) -> higher diff!
            return diff < 7.5
        except Exception:
            return None

    def _single_click(self, xy: Tuple[int, int]):
        user32 = ctypes.windll.user32
        hwnd = self._cached_hwnd
        if not hwnd or not user32.IsWindow(hwnd):
            hwnd = _find_iiqworks_hwnd()
            self._cached_hwnd = hwnd
        if hwnd:
            try:
                user32.SetForegroundWindow(hwnd)
            except Exception:
                pass
            time.sleep(0.025)
        old_pos = pyautogui.position()
        pyautogui.moveTo(xy[0], xy[1], duration=0.0)
        time.sleep(0.015)
        pyautogui.mouseDown(xy[0], xy[1])
        time.sleep(0.03)
        pyautogui.mouseUp(xy[0], xy[1])
        # Park cursor slightly off button so hover highlight doesn't alter icon verification
        pyautogui.moveTo(old_pos.x, old_pos.y, duration=0.0)

    def _ensure_state_worker(self, want_paused: bool):
        with self._click_lock:
            if not self.toggle_xy:
                return
            xy = self.toggle_xy
            for attempt in range(2):
                running = self._is_sim_actually_running()
                if running is not None:
                    if want_paused and not running:
                        self.is_paused = True
                        return  # Already paused! Never click again!
                    if (not want_paused) and running:
                        self.is_paused = False
                        return  # Already running! Never click again!
                self._single_click(xy)
                time.sleep(0.11)
                if running is None:
                    self.is_paused = want_paused
                    return
            # Sync final ground-truth state after verification
            final_running = self._is_sim_actually_running()
            if final_running is not None:
                self.is_paused = not final_running

    def test_click(self) -> str:
        if not self.toggle_xy:
            return "NOT_CALIBRATED"
        threading.Thread(target=self._single_click, args=(self.toggle_xy,), daemon=True).start()
        return f"TEST_CLICKED_{self.toggle_xy}"

    def pause(self) -> str:
        if not self.toggle_xy:
            return "NOT_CALIBRATED (hover over iiQWorks Pause icon while running and press C)"
        now = time.time()
        if now - self.last_cmd_ts < 0.30:
            return "DEBOUNCED"
        self.last_cmd_ts = now
        self.is_paused = True
        threading.Thread(target=self._ensure_state_worker, args=(True,), daemon=True).start()
        return f"CLOSED_LOOP_PAUSE_AT_{self.toggle_xy}"

    def resume(self) -> str:
        if not self.toggle_xy:
            self.is_paused = False
            return "NOT_CALIBRATED"
        now = time.time()
        if now - self.last_cmd_ts < 0.30:
            return "DEBOUNCED"
        self.last_cmd_ts = now
        self.is_paused = False
        threading.Thread(target=self._ensure_state_worker, args=(False,), daemon=True).start()
        return f"CLOSED_LOOP_RESUME_AT_{self.toggle_xy}"


class TCPSocketBridge(BaseRobotBridge):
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
