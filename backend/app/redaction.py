"""Defense in depth for fictional chat logs; credentials never belong in observability."""

import re
from typing import Any


def redact(value: Any, secrets: tuple[str, ...]) -> Any:
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, "[REDACTED]")
        value = re.sub(r"\$argon2\S+", "[REDACTED PASSWORD HASH]", value)
        value = re.sub(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b", "[REDACTED TOKEN]", value)
        value = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._-]+", r"\1[REDACTED]", value)
        value = re.sub(r"(?i)((?:password|api[_ -]?key|token)\s*[:=]\s*)\S+", r"\1[REDACTED]", value)
        return value
    if isinstance(value, dict):
        return {
            str(key): "[REDACTED]"
            if str(key).lower()
            in {"password", "password_hash", "api_key", "authorization", "token", "jwt_secret"}
            else redact(item, secrets)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item, secrets) for item in value]
    return value
