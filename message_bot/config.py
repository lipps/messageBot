from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List


@dataclass
class RuleConfig:
    name: str
    keywords: List[str] = field(default_factory=list)
    requires_all: bool = False
    regex: List[str] = field(default_factory=list)
    webhooks: List[str] = field(default_factory=list)
    cooldown_seconds: int = 0


@dataclass
class NotifierConfig:
    type: str  # wechat_work / feishu
    webhook: str


@dataclass
class BotConfig:
    wechat_exe_path: str
    poll_interval_seconds: int = 60
    recent_message_limit: int = 20
    database_path: str = "data/messages.db"
    daily_summary_hour: int = 9
    rules: List[RuleConfig] = field(default_factory=list)
    notifiers: Dict[str, NotifierConfig] = field(default_factory=dict)
    screenshot_dir: str = "screens"
    conversation_list_search_depth: int = 6
    unread_markers: List[str] = field(default_factory=lambda: ["未读", "未读消息", "(未读)", "未读条数"])
    debug_dump_controls: bool = False

    @classmethod
    def load(cls, path: str) -> "BotConfig":
        import json

        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        rules = [RuleConfig(**payload) for payload in data.get("rules", [])]
        notifiers = {key: NotifierConfig(**value) for key, value in data.get("notifiers", {}).items()}

        cfg = cls(
            wechat_exe_path=data["wechat_exe_path"],
            poll_interval_seconds=data.get("poll_interval_seconds", 60),
            recent_message_limit=data.get("recent_message_limit", 20),
            database_path=data.get("database_path", "data/messages.db"),
            daily_summary_hour=data.get("daily_summary_hour", 9),
            rules=rules,
            notifiers=notifiers,
            screenshot_dir=data.get("screenshot_dir", "screens"),
            conversation_list_search_depth=data.get("conversation_list_search_depth", 6),
            unread_markers=data.get("unread_markers", ["未读", "未读消息", "(未读)", "未读条数"]),
            debug_dump_controls=data.get("debug_dump_controls", False),
        )
        cfg.ensure_directories()
        return cfg

    def ensure_directories(self) -> None:
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.screenshot_dir).mkdir(parents=True, exist_ok=True)
