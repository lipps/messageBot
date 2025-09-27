import logging
import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .config import RuleConfig
from .models import Message


@dataclass
class RuleMatch:
    name: str
    notifier_ids: List[str]
    keywords: List[str]
    regexes: List[str]


class RuleEngine:
    def __init__(self, rules: List[RuleConfig]):
        self._rules: List[Tuple[RuleConfig, List[re.Pattern]]] = []
        for rule in rules:
            compiled = [re.compile(pattern) for pattern in rule.regex]
            self._rules.append((rule, compiled))
        self._last_fired: Dict[str, float] = {}

    def evaluate(self, message: Message) -> Optional[RuleMatch]:
        content = message.content
        for rule, regexes in self._rules:
            kw_hits = [kw for kw in rule.keywords if kw in content]
            regex_hits = [pattern.pattern for pattern in regexes if pattern.search(content)]

            kw_condition = True
            if rule.keywords:
                if rule.requires_all:
                    kw_condition = len(kw_hits) == len(rule.keywords)
                else:
                    kw_condition = len(kw_hits) > 0

            regex_condition = True
            if regexes:
                regex_condition = len(regex_hits) > 0

            trigger = kw_condition and regex_condition

            if not trigger:
                continue

            if not rule.webhooks:
                logging.warning("Rule %s has no webhook targets; skipping", rule.name)
                continue

            now = time.time()
            last = self._last_fired.get(rule.name, 0.0)
            if rule.cooldown_seconds and now - last < rule.cooldown_seconds:
                continue

            self._last_fired[rule.name] = now
            return RuleMatch(
                name=rule.name,
                notifier_ids=rule.webhooks,
                keywords=kw_hits,
                regexes=regex_hits,
            )
        return None
