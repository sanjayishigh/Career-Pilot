import logging
import re

SECRET_PATTERNS = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(sb_secret_|sb_publishable_|AIza|ya29\.|ghp_|sk-)[A-Za-z0-9\-._]+"), "[REDACTED_SECRET]"),
    (re.compile(r"(apikey|authorization|access_token|refresh_token|client_secret)\s*[:=]\s*['\"]?[^\s'\";,]+", re.IGNORECASE), r"\1=[REDACTED]"),
]


class SecretRedactingFilter(logging.Filter):
    """Sanitize sensitive tokens, API keys, and OAuth credentials from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern, replacement in SECRET_PATTERNS:
                msg = pattern.sub(replacement, msg)
            record.msg = msg
        if record.args:
            sanitized_args = []
            for arg in record.args if isinstance(record.args, tuple) else (record.args,):
                if isinstance(arg, str):
                    for pattern, replacement in SECRET_PATTERNS:
                        arg = pattern.sub(replacement, arg)
                sanitized_args.append(arg)
            record.args = tuple(sanitized_args)
        return True


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("careerpilot")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactingFilter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


logger = configure_logging()
