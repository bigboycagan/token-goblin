from .rate_limiter import LoginRateLimiter
from .passwords import verify_password

limiter = LoginRateLimiter()


def login(user_id: str, password: str, store) -> bool:
    if not limiter.allow(user_id):
        raise PermissionError("too many login attempts")
    user = store.get(user_id)
    if user is None or not verify_password(password, user["hash"]):
        limiter.record_failure(user_id)
        return False
    return True
