"""Find a statement line's merchant: by its exact descriptor, by the descriptor's stem (the same
store, another terminal or branch), or, for an AI guess, by the merchant's name."""

import re
import uuid
from dataclasses import dataclass

from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from services.cells import plain
from services.descriptor import descriptor_key, descriptor_stem


@dataclass(frozen=True, slots=True)
class Match:
    """The merchant, the descriptor when it matched one exactly, and how: memory (the exact
    descriptor), pattern (its stem) or name (an AI guess naming a known merchant)."""

    merchant: Merchant
    descriptor: MerchantDescriptor | None
    how: str


def name_key(name: str) -> str:
    """`Farmacity`, `FARMACITY`, `Farmacity.` → `farmacity`: for telling names apart."""
    return re.sub(r"[^a-z0-9]", "", plain(name))


class MerchantMatcher:
    """Indexes one person's merchants and descriptors once, then answers lookups."""

    def __init__(self, merchants: list[Merchant], descriptors: list[MerchantDescriptor]) -> None:
        self._merchants = {m.id: m for m in merchants}
        self._by_key = {
            d.descriptor_key: d for d in descriptors if d.merchant_id in self._merchants
        }
        stems: dict[str, set[uuid.UUID]] = {}
        for descriptor in self._by_key.values():
            stems.setdefault(descriptor_stem(descriptor.descriptor_key), set()).add(
                descriptor.merchant_id
            )
        # A stem shared by two merchants isn't a safe match.
        self._by_stem = {stem: next(iter(ids)) for stem, ids in stems.items() if len(ids) == 1}
        self._by_name: dict[str, Merchant] = {}
        # Stable sort: confirmed merchants win a shared name, then the order given.
        for merchant in sorted(merchants, key=lambda m: m.status != "confirmed"):
            self._by_name.setdefault(name_key(merchant.name), merchant)

    def find(self, descriptor: str) -> Match | None:
        """The merchant this descriptor belongs to, if memory knows it."""
        key = descriptor_key(descriptor)
        known = self._by_key.get(key)
        if known is not None:
            return Match(self._merchants[known.merchant_id], known, "memory")
        merchant_id = self._by_stem.get(descriptor_stem(key))
        return Match(self._merchants[merchant_id], None, "pattern") if merchant_id else None

    def by_name(self, name: str) -> Merchant | None:
        """A known merchant with this name (confirmed ones first)."""
        return self._by_name.get(name_key(name)) if name_key(name) else None
