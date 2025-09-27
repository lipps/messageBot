from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, List, Optional


@dataclass
class Conversation:
    name: str
    control: Any  # UI 自动化句柄引用


@dataclass
class Message:
    uid: str
    conversation: str
    sender: str
    content: str
    timestamp: datetime
    rule_name: Optional[str] = None
    keywords: List[str] = field(default_factory=list)
