import logging
import sys


def configure_logging(service_name: str, level: str = 'INFO') -> None:
    """Configure structured logging with consistent output."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format=(
            '{"timestamp":"%(asctime)s","level":"%(levelname)s",'
            '"service":"' + service_name + '","logger":"%(name)s","message":"%(message)s"}'
        ),
        stream=sys.stdout,
    )
