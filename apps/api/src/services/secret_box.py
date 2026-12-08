"""Encrypt the API keys people save, so a copy of the database alone doesn't leak them."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


class SecretBox:
    """Fernet (AES-128-CBC + HMAC-SHA256) keyed from ENCRYPTION_SECRET."""

    def __init__(self, secret: str) -> None:
        digest = hashlib.sha256(b"expense-simple/api-keys/" + secret.encode()).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(digest))

    def seal(self, plaintext: str) -> str:
        """Encrypt a secret for storage."""
        return self._fernet.encrypt(plaintext.encode()).decode()

    def open(self, token: str) -> str | None:
        """Decrypt a stored secret. None if ENCRYPTION_SECRET changed since it was sealed."""
        try:
            return self._fernet.decrypt(token.encode()).decode()
        except InvalidToken:
            return None


def key_hint(api_key: str) -> str:
    """The last four characters, to recognize a key without showing it."""
    return api_key[-4:]
