"""Logging configuration for the application."""

import logging


def configure_logging(level: str) -> None:
    """Send application logs to the console in one consistent format."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
