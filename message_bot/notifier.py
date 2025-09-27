import logging
from typing import Dict

import requests

from .config import NotifierConfig
from .models import Message
from .rules import RuleMatch


class NotifierSuite:
    def __init__(self, configs: Dict[str, NotifierConfig]):
        self._configs = configs
        self._session = requests.Session()

    def dispatch(self, match: RuleMatch, message: Message) -> None:
        text = self._compose_text(match, message)
        for target_id in match.notifier_ids:
            config = self._configs.get(target_id)
            if not config:
                logging.warning("Notifier %s not configured", target_id)
                continue
            payload = self._build_payload(config.type, text)
            try:
                response = self._session.post(config.webhook, json=payload, timeout=10)
                response.raise_for_status()
            except requests.RequestException as exc:
                logging.exception("Failed to send webhook to %s: %s", target_id, exc)

    def _compose_text(self, match: RuleMatch, message: Message) -> str:
        lines = [
            f"[{match.name}] {message.conversation}",
            f"{message.timestamp:%Y-%m-%d %H:%M} {message.sender}",
            message.content,
        ]
        indicators = match.keywords + match.regexes
        if indicators:
            lines.append(f"命中: {', '.join(indicators)}")
        return "\n".join(lines)

    def _build_payload(self, notifier_type: str, text: str) -> Dict[str, object]:
        if notifier_type == "wechat_work":
            return {"msgtype": "text", "text": {"content": text}}
        if notifier_type == "feishu":
            return {"msg_type": "text", "content": {"text": text}}
        raise ValueError(f"Unsupported notifier type: {notifier_type}")
