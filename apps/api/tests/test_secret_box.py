"""Saved API keys are encrypted and only readable with the same ENCRYPTION_SECRET."""

from services.secret_box import SecretBox, key_hint


def test_a_sealed_key_opens_with_the_same_secret_only():
    sealed = SecretBox("one secret").seal("sk-ant-abc123")
    assert "sk-ant" not in sealed
    assert SecretBox("one secret").open(sealed) == "sk-ant-abc123"
    assert SecretBox("another secret").open(sealed) is None


def test_the_hint_is_the_last_four_characters():
    assert key_hint("sk-ant-abc123") == "c123"
