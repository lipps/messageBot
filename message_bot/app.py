import logging
import time
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from .automation import WeChatAutomation
from .config import BotConfig
from .models import Message
from .notifier import NotifierSuite
from .parser import MessageParser
from .rules import RuleEngine, RuleMatch
from .storage import MessageRepository
from .summary import build_daily_summary


class MessageBot:
    def __init__(
        self,
        config: BotConfig,
        automation: WeChatAutomation,
        parser: MessageParser,
        rules: RuleEngine,
        notifier: NotifierSuite,
        repository: MessageRepository,
    ):
        self.config = config
        self.automation = automation
        self.parser = parser
        self.rules = rules
        self.notifier = notifier
        self.repository = repository

    def poll_once(self) -> None:
        logging.info("Starting poll cycle")
        try:
            conversations = self.automation.get_unread_conversations()
        except Exception:
            logging.exception("Failed to enumerate conversations")
            return

        for conversation in conversations:
            try:
                raw_text = self.automation.fetch_recent_messages(conversation, self.config.recent_message_limit)
            except Exception:
                logging.exception("Failed to pull messages for %s", conversation.name)
                continue

            messages = self.parser.parse(raw_text, conversation.name)
            for message in messages:
                if self.repository.exists(message.uid):
                    continue
                match = self.rules.evaluate(message)
                if match:
                    message.rule_name = match.name
                    message.keywords = match.keywords + match.regexes
                    self.notifier.dispatch(match, message)
                self.repository.save_message(message)

    def push_daily_summary(self) -> None:
        if not self.config.notifiers:
            logging.info("No notifiers configured; skipping summary")
            return
        summary_text = build_daily_summary(self.repository, hours=24)
        match = RuleMatch(name="每日摘要", notifier_ids=list(self.config.notifiers.keys()), keywords=[], regexes=[])
        message = Message(
            uid=f"summary-{int(time.time())}",
            conversation="系统摘要",
            sender="自动化",
            content=summary_text,
            timestamp=datetime.now(),
            rule_name=match.name,
        )
        self.notifier.dispatch(match, message)
        self.repository.save_message(message)


def run(config: BotConfig, log_level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )
    automation = WeChatAutomation(config)
    parser = MessageParser(config.recent_message_limit)
    rules = RuleEngine(config.rules)
    notifier = NotifierSuite(config.notifiers)
    repository = MessageRepository(config.database_path)
    bot = MessageBot(config, automation, parser, rules, notifier, repository)

    scheduler = BackgroundScheduler()
    scheduler.add_job(bot.poll_once, "interval", seconds=config.poll_interval_seconds, id="poll")
    scheduler.add_job(bot.push_daily_summary, "cron", hour=config.daily_summary_hour, id="summary")
    scheduler.start()

    logging.info("Message bot started. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logging.info("Stopping scheduler...")
    finally:
        scheduler.shutdown()
