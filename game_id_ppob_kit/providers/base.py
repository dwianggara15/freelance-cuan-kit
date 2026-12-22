"""Provider adapter interfaces and shared domain dataclasses."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any


class ProviderError(RuntimeError):
    """Base error raised by a PPOB provider adapter."""


class ProviderConfigError(ProviderError):
    """Raised when required provider credentials are missing."""


@dataclass(frozen=True, slots=True)
class AccountLookupResult:
    """Combined account validation, region resolution, and nickname lookup result."""

    valid: bool
    game: str
    game_name: str
    user_id: str
    zone_id: str
    formatted_id: str
    region: str
    server_code: str
    nickname: str | None
    provider: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize lookup result to a JSON-ready dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CatalogItem:
    """Top-up / PPOB product SKU entry."""

    sku: str
    game: str
    name: str
    price_idr: int
    sell_price_idr: int
    available: bool
    category: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize catalog item to a JSON-ready dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class TopupRequest:
    """Normalized request payload sent to a PPOB provider."""

    ref_id: str
    game: str
    user_id: str
    zone_id: str
    sku: str


@dataclass(frozen=True, slots=True)
class TopupResponse:
    """Normalized response returned from a PPOB provider."""

    ref_id: str
    sku: str
    amount_idr: int
    status: str
    provider: str
    sn: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize top-up response to a JSON-ready dictionary."""
        return asdict(self)


class BasePPOBProvider(ABC):
    """Abstract contract for mock and official PPOB provider adapters."""

    name: str = "base"

    @abstractmethod
    def lookup_account(self, game: str, user_id: str, zone_id: str = "") -> AccountLookupResult:
        """Validate game account ID/zone and resolve nickname + region."""

    @abstractmethod
    def list_catalog(self, game: str | None = None) -> list[CatalogItem]:
        """Return available top-up SKUs, optionally filtered by canonical game code."""

    @abstractmethod
    def get_sku(self, sku: str) -> CatalogItem | None:
        """Look up a single SKU in the catalog."""

    @abstractmethod
    def create_topup(self, request: TopupRequest) -> TopupResponse:
        """Submit a top-up transaction to the provider."""

    @abstractmethod
    def check_status(self, ref_id: str) -> TopupResponse | None:
        """Query current transaction status from the provider."""
