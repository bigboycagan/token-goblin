from app.auth.rate_limiter import LoginRateLimiter


def test_blocks_after_max_attempts():
    rl = LoginRateLimiter(max_attempts=2, window=60)
    rl.record_failure("u")
    rl.record_failure("u")
    assert not rl.allow("u")
