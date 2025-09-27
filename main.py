import argparse
import logging
import sys
from pathlib import Path

from message_bot.app import run
from message_bot.config import BotConfig


def main() -> None:
    parser = argparse.ArgumentParser(description="WeChat automation bot")
    parser.add_argument("--config", default="config.json", help="Path to config JSON file")
    parser.add_argument("--log-level", default="INFO", help="Logging level (DEBUG/INFO/WARNING/ERROR)")
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.exists():
        logging.error("Config file %s not found", config_path)
        sys.exit(1)

    try:
        log_level = getattr(logging, args.log_level.upper())
    except AttributeError:
        logging.error("Invalid log level: %s", args.log_level)
        sys.exit(1)

    config = BotConfig.load(str(config_path))
    run(config, log_level=log_level)


if __name__ == "__main__":
    main()
