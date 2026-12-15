import hashlib
import hmac


def verify_password(password: str, stored_hash: str) -> bool:
    digest = hashlib.sha256(password.encode()).hexdigest()
    return hmac.compare_digest(digest, stored_hash)
