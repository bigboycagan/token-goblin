"""Token-bucket rate limiter used by the login endpoint."""
import time

from .config import LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS


class LoginRateLimiter:
    def __init__(self, max_attempts=LOGIN_MAX_ATTEMPTS, window=LOGIN_WINDOW_SECONDS):
        self.max_attempts = max_attempts
        self.window = window
        self._attempts = {}

    def allow(self, user_id: str) -> bool:
        now = time.time()
        recent = [t for t in self._attempts.get(user_id, []) if now - t < self.window]
        self._attempts[user_id] = recent
        return len(recent) < self.max_attempts

    def record_failure(self, user_id: str) -> None:
        self._attempts.setdefault(user_id, []).append(time.time())
