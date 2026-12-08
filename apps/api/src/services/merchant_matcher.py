"""Find a descriptor in merchant memory: by key, then by stem (services/descriptor.py)."""

from dataclasses import dataclass

from db.tables.merchant import Merchant
from services.descriptor import descriptor_key, descriptor_stem


@dataclass(frozen=True, slots=True)
class Match:
    """The merchant, and whether it matched exactly (memory) or by stem (pattern)."""

    merchant: Merchant
    how: str


class MerchantMatcher:
    """Indexes one person's merchants once, then answers lookups."""

    def __init__(self, merchants: list[Merchant]) -> None:
        with_descriptor = [m for m in merchants if m.descriptor_key]
        self._by_key = {m.descriptor_key: m for m in with_descriptor}
        stems: dict[str, list[Merchant]] = {}
        for merchant in with_descriptor:
            stems.setdefault(descriptor_stem(merchant.descriptor_key or ""), []).append(merchant)
        # A stem shared by merchants that mean different things isn't a safe match.
        self._by_stem = {
            stem: group[0]
            for stem, group in stems.items()
            if len({(m.name, m.category) for m in group}) == 1
        }

    def find(self, descriptor: str) -> Match | None:
        """The merchant this descriptor belongs to, if memory knows it."""
        key = descriptor_key(descriptor)
        if key in self._by_key:
            return Match(self._by_key[key], "memory")
        candidate = self._by_stem.get(descriptor_stem(key))
        return Match(candidate, "pattern") if candidate is not None else None
