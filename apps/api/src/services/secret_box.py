"""Encrypt the API keys people save, so a copy of the database alone doesn't leak them."""

import base64
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken


class SecretBox:
    """Fernet (AES-128-CBC + HMAC-SHA256) keyed from ENCRYPTION_SECRET."""

    def __init__(self, secret: str) -> None:
        digest = hashlib.sha256(b"expense-simple/api-keys/" + secret.encode()).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(digest))
        self._marker = hashlib.sha256(b"expense-simple/key-ids/" + secret.encode()).digest()

    def seal(self, plaintext: str) -> str:
        """Encrypt a secret for storage."""
        return self._fernet.encrypt(plaintext.encode()).decode()

    def open(self, token: str) -> str | None:
        """Decrypt a stored secret. None if ENCRYPTION_SECRET changed since it was sealed."""
        try:
            return self._fernet.decrypt(token.encode()).decode()
        except InvalidToken:
            return None

    def fingerprint(self, api_key: str) -> str:
        """A stable id for a key, so its spend adds up across calls and people, without the key
        being stored or recoverable."""
        return hmac.new(self._marker, api_key.encode(), hashlib.sha256).hexdigest()[:16]


def key_hint(api_key: str) -> str:
    """The last four characters, to recognize a key without showing it."""
    return api_key[-4:]
