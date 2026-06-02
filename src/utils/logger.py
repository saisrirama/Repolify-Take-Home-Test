import structlog
import logging

# Configure Python standard logging to emit to stdout
logging.basicConfig(
    format="%(message)s",
    level=logging.INFO,
)

# Configure structlog to output JSON for structured logging
structlog.configure(
    processors=[
        structlog.processors.JSONRenderer()
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

# Export a ready‑to‑use logger instance
logger = structlog.get_logger()
