import logging
from logging.config import dictConfig


def setup_logging(log_level: str = "INFO") -> None:

    logging_config = {
        "version": 1,

        "disable_existing_loggers": False,

        "formatters": {
            "default": {
                "format": (
                    "%(asctime)s | "
                    "%(levelname)s | "
                    "%(name)s | "
                    "%(message)s"
                )
            }
        },

        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "default",
                "stream": "ext://sys.stdout"
            }
        },

        "root": {
            "handlers": ["console"],
            "level": log_level.upper()
        }
    }

    dictConfig(logging_config)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)