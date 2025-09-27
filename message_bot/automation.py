import logging
import subprocess
import time
from collections import deque
from pathlib import Path
from typing import Deque, Iterable, List, Optional, Tuple

import pyperclip
import uiautomation as uia
from pywinauto import Application
from pywinauto.application import ProcessNotFoundError
from pywinauto.findwindows import ElementNotFoundError

from .config import BotConfig
from .models import Conversation


class WeChatAutomation:
    WECHAT_MAIN_CLASS = "WeChatMainWndForPC"

    def __init__(self, config: BotConfig):
        self.config = config
        self.app: Optional[Application] = None
        self.main_window: Optional[uia.WindowControl] = None

    def ensure_running(self) -> None:
        if self.main_window and self.main_window.Exists(0, 0):
            return

        exe = Path(self.config.wechat_exe_path)
        if not exe.exists():
            raise FileNotFoundError(f"WeChat executable not found: {exe}")

        try:
            self.app = Application(backend="uia").connect(class_name=self.WECHAT_MAIN_CLASS)
        except (ElementNotFoundError, ProcessNotFoundError):
            logging.info("Launching WeChat client: %s", exe)
            subprocess.Popen([str(exe)], cwd=str(exe.parent))
            time.sleep(5)
            self.app = Application(backend="uia").connect(class_name=self.WECHAT_MAIN_CLASS)

        self.main_window = uia.WindowControl(ClassName=self.WECHAT_MAIN_CLASS)
        if not self.main_window.Exists(5, 0.5):
            raise RuntimeError("WeChat main window not found; ensure the account is logged in.")

    def get_unread_conversations(self) -> List[Conversation]:
        self.ensure_running()
        assert self.main_window is not None

        self.main_window.SetFocus()
        time.sleep(0.2)

        list_control = self._resolve_conversation_root()
        if not list_control:
            logging.error("Conversation list control could not be located")
            if self.config.debug_dump_controls:
                self._dump_control_tree(self.main_window, depth=0, max_depth=4)
                self._capture_window_snapshot("no_list")
            return []

        markers = set(self.config.unread_markers or ["未读", "未读消息"])
        conversations = self._collect_unread(list_control, markers)

        if not conversations:
            logging.info("Primary scan found no unread items, attempting fallback search")
            conversations = self._fallback_unread_scan(markers)

        if not conversations and self.config.debug_dump_controls:
            self._dump_control_tree(list_control, depth=0, max_depth=3)
            self._capture_window_snapshot("no_unread")

        logging.info("Detected %d unread conversations", len(conversations))
        return conversations

    def fetch_recent_messages(self, conversation: Conversation, limit: int) -> str:
        self.ensure_running()
        assert self.main_window is not None
        logging.info("Opening conversation: %s", conversation.name)

        conversation.control.Click()
        time.sleep(0.5)
        uia.SendKeys("^a", waitTime=0.1)
        time.sleep(0.1)
        uia.SendKeys("^c", waitTime=0.1)
        time.sleep(0.2)

        clipboard_text = pyperclip.paste()
        if not clipboard_text:
            logging.info("Conversation %s clipboard empty, retrying", conversation.name)
            time.sleep(0.5)
            uia.SendKeys("^c", waitTime=0.1)
            clipboard_text = pyperclip.paste()

        return clipboard_text

    def _resolve_conversation_root(self) -> Optional[uia.Control]:
        assert self.main_window is not None
        depth = max(1, self.config.conversation_list_search_depth)

        list_control = self.main_window.ListControl(searchDepth=depth)
        if list_control and list_control.Exists(1, 0.2):
            return list_control

        candidate = self.main_window.Control(ClassName="ListBoxWnd", searchDepth=depth)
        if candidate and candidate.Exists(1, 0.2):
            return candidate

        for name_hint in ("会话", "聊天", "Contacts", "Chats"):
            candidate = self.main_window.Control(Name=name_hint, searchDepth=depth)
            if candidate and candidate.Exists(1, 0.2):
                return candidate

        return None

    def _collect_unread(self, root: uia.Control, markers: Iterable[str]) -> List[Conversation]:
        conversations: List[Conversation] = []
        for control in root.GetChildren():
            name = (control.Name or "").strip()
            if not name:
                continue
            is_unread = any(marker in name for marker in markers)
            if not is_unread:
                is_unread = self._check_legacy_marker(control, markers)
            if is_unread:
                cleaned_name = self._strip_markers(name, markers)
                conversations.append(Conversation(name=cleaned_name, control=control))
        return conversations

    def _fallback_unread_scan(self, markers: Iterable[str]) -> List[Conversation]:
        assert self.main_window is not None
        conversations: List[Conversation] = []
        queue: Deque[Tuple[uia.Control, int]] = deque([(self.main_window, 0)])
        max_depth = max(2, self.config.conversation_list_search_depth + 1)
        seen = set()

        while queue:
            control, depth = queue.popleft()
            if depth > max_depth:
                continue

            try:
                handle = control.NativeWindowHandle
            except Exception:
                handle = id(control)

            if handle in seen:
                continue
            seen.add(handle)

            name = (control.Name or "").strip()
            class_name = control.ClassName or ""
            if isinstance(control, uia.ListItemControl) or "List" in class_name:
                if any(marker in name for marker in markers) or self._check_legacy_marker(control, markers):
                    cleaned_name = self._strip_markers(name, markers)
                    conversations.append(Conversation(name=cleaned_name, control=control))
                    if len(conversations) >= 20:
                        break

            try:
                children = control.GetChildren()
            except Exception as exc:  # pragma: no cover - UI automation quirk
                logging.debug("Failed to get children for control %s: %s", name or class_name, exc)
                continue

            for child in children:
                queue.append((child, depth + 1))

        return conversations

    def _check_legacy_marker(self, control: uia.Control, markers: Iterable[str]) -> bool:
        try:
            legacy = control.GetLegacyIAccessiblePattern()
        except Exception:
            legacy = None
        if not legacy:
            return False
        legacy_name = (legacy.Name or "").strip()
        return any(marker in legacy_name for marker in markers)

    def _strip_markers(self, name: str, markers: Iterable[str]) -> str:
        cleaned = name
        for marker in markers:
            cleaned = cleaned.replace(marker, "")
        return cleaned.strip()

    def _dump_control_tree(self, control: uia.Control, depth: int, max_depth: int) -> None:
        try:
            name = control.Name or ""
            class_name = control.ClassName or ""
            rect = control.BoundingRectangle
            logging.debug(
                "%s%s (%s) rect=%s",
                "  " * depth,
                name,
                class_name,
                rect,
            )
        except Exception:
            logging.debug("%s<unavailable>", "  " * depth)
            return

        if depth >= max_depth:
            return

        try:
            for child in control.GetChildren():
                self._dump_control_tree(child, depth + 1, max_depth)
        except Exception as exc:  # pragma: no cover - UI automation quirk
            logging.debug("%s<failed to enumerate children: %s>", "  " * (depth + 1), exc)

    def _capture_window_snapshot(self, suffix: str) -> None:
        if not self.config.screenshot_dir:
            return
        assert self.main_window is not None
        output_dir = Path(self.config.screenshot_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"wechat-{suffix}-{int(time.time())}.png"
        try:
            self.main_window.CaptureToImage(str(path))
            logging.info("Window snapshot saved: %s", path)
        except Exception as exc:
            logging.debug("Failed to capture window snapshot: %s", exc)
