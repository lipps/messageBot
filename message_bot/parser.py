import hashlib
import re
from datetime import datetime, timedelta
from typing import List, Tuple

from .models import Message


MESSAGE_HEADER_RE = re.compile(r"^(?P<sender>.+?)\s+(?P<time>\d{1,2}:\d{2})$")


class MessageParser:
    def __init__(self, limit: int):
        self.limit = limit

    def parse(self, raw_text: str, conversation: str) -> List[Message]:
        if not raw_text.strip():
            return []

        chunks = self._split_chunks(raw_text)
        messages: List[Message] = []
        now = datetime.now()

        for sender, hhmm, content in chunks[-self.limit :]:
            timestamp = self._merge_timestamp(now, hhmm)
            uid = self._build_uid(conversation, sender, timestamp, content)
            messages.append(
                Message(
                    uid=uid,
                    conversation=conversation,
                    sender=sender,
                    content=content.strip(),
                    timestamp=timestamp,
                )
            )

        return messages

    def _split_chunks(self, raw_text: str) -> List[Tuple[str, str, str]]:
        lines = raw_text.splitlines()
        chunks: List[Tuple[str, str, str]] = []
        idx = 0
        while idx < len(lines):
            header_line = lines[idx].strip()
            match = MESSAGE_HEADER_RE.match(header_line)
            if not match:
                idx += 1
                continue

            sender = match["sender"].strip()
            hhmm = match["time"]
            idx += 1

            body_lines: List[str] = []
            while idx < len(lines):
                probe = lines[idx].strip()
                if MESSAGE_HEADER_RE.match(probe):
                    break
                body_lines.append(lines[idx])
                idx += 1

            chunks.append((sender, hhmm, "\n".join(body_lines)))
        return chunks

    def _merge_timestamp(self, now: datetime, hhmm: str) -> datetime:
        hour, minute = [int(part) for part in hhmm.split(":")]
        candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if candidate > now + timedelta(minutes=5):
            candidate -= timedelta(days=1)
        return candidate

    def _build_uid(self, conversation: str, sender: str, timestamp: datetime, content: str) -> str:
        digest = hashlib.sha1()
        digest.update(conversation.encode("utf-8"))
        digest.update(sender.encode("utf-8"))
        digest.update(content.encode("utf-8"))
        digest.update(str(int(timestamp.timestamp())).encode("utf-8"))
        return digest.hexdigest()
