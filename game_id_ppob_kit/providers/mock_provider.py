"""Offline deterministic mock provider for demos, staging, and unit tests."""

from __future__ import annotations

import hashlib
from dataclasses import replace

from ..region_mapper import inspect_game_account, normalize_game_code
from .base import (
    AccountLookupResult,
    BasePPOBProvider,
    CatalogItem,
    ProviderError,
    TopupRequest,
    TopupResponse,
)

_MOCK_CATALOG: tuple[CatalogItem, ...] = (
    CatalogItem("ML86", "mlbb", "Mobile Legends 86 Diamonds", 19500, 22000, True, "Games"),
    CatalogItem("ML172", "mlbb", "Mobile Legends 172 Diamonds", 38800, 43000, True, "Games"),
    CatalogItem("MLWDP", "mlbb", "Weekly Diamond Pass", 26500, 29000, True, "Membership"),
    CatalogItem("FF140", "ff", "Free Fire 140 Diamonds", 18200, 20000, True, "Games"),
    CatalogItem("FF355", "ff", "Free Fire 355 Diamonds", 45500, 50000, True, "Games"),
    CatalogItem("GI60", "genshin", "Genshin Impact 60 Genesis Crystals", 14000, 16000, True, "Games"),
    CatalogItem("GI300", "genshin", "Genshin Impact 300+30 Crystals", 68500, 75000, True, "Games"),
    CatalogItem("VAL475", "valorant", "Valorant 475 Points", 52000, 57000, True, "Games"),
    CatalogItem("PUBG60", "pubgm", "PUBG Mobile 60 UC", 13800, 15500, True, "Games"),
)

_NICKNAME_PREFIXES: tuple[str, ...] = (
    "Raja",
    "Satria",
    "Kaze",
    "Nusantara",
    "Valkyrie",
    "Aether",
    "Surya",
    "Phantom",
)
_NICKNAME_SUFFIXES: tuple[str, ...] = (
    "Pro",
    "ID",
    "99",
    "Prime",
    "Ace",
    "Zen",
    "Mythic",
    "GG",
)
_KNOWN_TEST_NICKNAMES: dict[tuple[str, str, str], str] = {
    ("mlbb", "123456789", "2145"): "AnggaMythicID",
    ("ff", "2091847561", ""): "GarudaBooyah",
    ("genshin", "812345678", ""): "TravelerAsia",
    ("valorant", "AnggaDev#ID01", ""): "AnggaDev#ID01",
    ("pubgm", "5123456789", ""): "ChickenDinnerID",
}


def _deterministic_nickname(game: str, user_id: str, zone_id: str) -> str:
    known = _KNOWN_TEST_NICKNAMES.get((game, user_id, zone_id))
    if known is not None:
        return known
    if game == "valorant":
        return user_id
    digest = hashlib.sha256(f"{game}:{user_id}:{zone_id}".encode("utf-8")).digest()
    prefix = _NICKNAME_PREFIXES[digest[0] % len(_NICKNAME_PREFIXES)]
    suffix = _NICKNAME_SUFFIXES[digest[1] % len(_NICKNAME_SUFFIXES)]
    tag = (digest[2] * 256 + digest[3]) % 100
    return f"{prefix}{suffix}{tag:02d}"


class MockPPOBProvider(BasePPOBProvider):
    """Offline PPOB provider returning deterministic accounts, SKUs, and transactions."""

    name = "mock"

    def __init__(self) -> None:
        self._catalog_by_sku: dict[str, CatalogItem] = {item.sku: item for item in _MOCK_CATALOG}
        self._tx_store: dict[str, TopupResponse] = {}

    def lookup_account(self, game: str, user_id: str, zone_id: str = "") -> AccountLookupResult:
        check = inspect_game_account(game, user_id, zone_id)
        nickname = (
            _deterministic_nickname(check.game, check.user_id, check.zone_id)
            if check.valid
            else None
        )
        return AccountLookupResult(
            valid=check.valid,
            game=check.game,
            game_name=check.game_name,
            user_id=check.user_id,
            zone_id=check.zone_id,
            formatted_id=check.formatted_id,
            region=check.region,
            server_code=check.server_code,
            nickname=nickname,
            provider=self.name,
            reason=check.reason,
        )

    def list_catalog(self, game: str | None = None) -> list[CatalogItem]:
        if not game:
            return list(_MOCK_CATALOG)
        canonical = normalize_game_code(game)
        return [item for item in _MOCK_CATALOG if item.game == canonical]

    def get_sku(self, sku: str) -> CatalogItem | None:
        return self._catalog_by_sku.get(sku.strip().upper())

    def create_topup(self, request: TopupRequest) -> TopupResponse:
        item = self.get_sku(request.sku)
        if item is None:
            raise ProviderError(f"Unknown SKU: {request.sku!r}")

        check = inspect_game_account(request.game, request.user_id, request.zone_id)
        if not check.valid:
            raise ProviderError(check.reason)
        if item.game != check.game:
            raise ProviderError(
                f"SKU {item.sku} belongs to {item.game!r}, not {check.game!r}."
            )

        # Orders are created as PENDING so payment/provider webhooks can settle them,
        # matching real-world asynchronous PPOB order lifecycles.
        response = TopupResponse(
            ref_id=request.ref_id,
            sku=item.sku,
            amount_idr=item.sell_price_idr,
            status="PENDING",
            provider=self.name,
            sn="",
            message="Order queued in mock provider; awaiting webhook settlement.",
        )
        self._tx_store[request.ref_id] = response
        return replace(response)

    def check_status(self, ref_id: str) -> TopupResponse | None:
        tx = self._tx_store.get(ref_id)
        return None if tx is None else replace(tx)
