"""Official Digiflazz-compatible PPOB provider adapter using Python stdlib only."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable

from ..region_mapper import inspect_game_account, normalize_game_code
from ..webhook_verifier import compute_digiflazz_signature
from .base import (
    AccountLookupResult,
    BasePPOBProvider,
    CatalogItem,
    ProviderConfigError,
    ProviderError,
    TopupRequest,
    TopupResponse,
)

JsonTransport = Callable[[str, dict[str, Any]], dict[str, Any]]


def _default_json_transport(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Send an HTTP POST JSON request via ``urllib.request``."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            parsed = json.loads(raw)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ProviderError(f"PPOB API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise ProviderError(f"PPOB API network error: {exc.reason}") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProviderError(f"PPOB API returned invalid JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise ProviderError("PPOB API returned non-object JSON payload.")
    return parsed


class OfficialPPOBProvider(BasePPOBProvider):
    """Digiflazz-compatible REST adapter with injectable transport for safe testing."""

    name = "official"

    def __init__(
        self,
        *,
        username: str,
        api_key: str,
        base_url: str = "https://api.digiflazz.com/v1",
        transport: JsonTransport | None = None,
    ) -> None:
        self._username = username.strip()
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._transport = transport or _default_json_transport
        self._cached_catalog: dict[str, CatalogItem] = {}

    def _require_credentials(self) -> None:
        if not self._username or not self._api_key:
            raise ProviderConfigError(
                "PPOB_USERNAME and PPOB_API_KEY must be set when provider_mode='official'."
            )

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._require_credentials()
        return self._transport(f"{self._base_url}/{path.lstrip('/')}", payload)

    @staticmethod
    def format_customer_no(game: str, user_id: str, zone_id: str = "") -> str:
        """Format ``customer_no`` as expected by Indonesian PPOB aggregators."""
        canonical = normalize_game_code(game)
        uid = user_id.strip()
        zid = zone_id.strip()
        if canonical == "mlbb" and zid:
            return f"{uid}{zid}"
        return uid

    def lookup_account(self, game: str, user_id: str, zone_id: str = "") -> AccountLookupResult:
        """Validate ID & region locally; official nickname requires provider inquiry SKU."""
        check = inspect_game_account(game, user_id, zone_id)
        return AccountLookupResult(
            valid=check.valid,
            game=check.game,
            game_name=check.game_name,
            user_id=check.user_id,
            zone_id=check.zone_id,
            formatted_id=check.formatted_id,
            region=check.region,
            server_code=check.server_code,
            nickname=None,
            provider=self.name,
            reason=check.reason if not check.valid else "Validated locally (official inquiry ready).",
        )

    def list_catalog(self, game: str | None = None) -> list[CatalogItem]:
        """Fetch price list from official Digiflazz ``/price-list`` endpoint."""
        sign = compute_digiflazz_signature(self._username, self._api_key, "pricelist")
        resp = self._post(
            "price-list",
            {"cmd": "prepaid", "username": self._username, "sign": sign},
        )
        rows = resp.get("data", [])
        if not isinstance(rows, list):
            raise ProviderError("Unexpected price-list response format from official PPOB API.")

        items: list[CatalogItem] = []
        canonical_filter = normalize_game_code(game) if game else None
        for row in rows:
            brand = normalize_game_code(str(row.get("brand", "")))
            item = CatalogItem(
                sku=str(row["buyer_sku_code"]),
                game=brand,
                name=str(row.get("product_name", row["buyer_sku_code"])),
                price_idr=int(row.get("price", 0)),
                sell_price_idr=int(row.get("price", 0)),
                available=bool(row.get("buyer_product_status", True))
                and bool(row.get("seller_product_status", True)),
                category=str(row.get("category", "Games")),
            )
            self._cached_catalog[item.sku] = item
            if canonical_filter is None or item.game == canonical_filter:
                items.append(item)
        return items

    def get_sku(self, sku: str) -> CatalogItem | None:
        key = sku.strip().upper()
        if key not in self._cached_catalog:
            self.list_catalog()
        return self._cached_catalog.get(key)

    def create_topup(self, request: TopupRequest) -> TopupResponse:
        """Submit a signed ``/transaction`` top-up order to the official PPOB API."""
        check = inspect_game_account(request.game, request.user_id, request.zone_id)
        if not check.valid:
            raise ProviderError(check.reason)

        sign = compute_digiflazz_signature(self._username, self._api_key, request.ref_id)
        customer_no = self.format_customer_no(check.game, check.user_id, check.zone_id)
        resp = self._post(
            "transaction",
            {
                "username": self._username,
                "buyer_sku_code": request.sku.strip().upper(),
                "customer_no": customer_no,
                "ref_id": request.ref_id,
                "sign": sign,
            },
        )
        data = resp.get("data", {})
        if not isinstance(data, dict):
            raise ProviderError("Unexpected transaction response from official PPOB API.")

        raw_status = str(data.get("status", "Pending")).strip().upper()
        status = "SUCCESS" if raw_status in {"SUKSES", "SUCCESS"} else (
            "FAILED" if raw_status in {"GAGAL", "FAILED"} else "PENDING"
        )
        return TopupResponse(
            ref_id=str(data.get("ref_id", request.ref_id)),
            sku=str(data.get("buyer_sku_code", request.sku.upper())),
            amount_idr=int(data.get("price", 0)),
            status=status,
            provider=self.name,
            sn=str(data.get("sn", "")),
            message=str(data.get("message", "")),
        )

    def check_status(self, ref_id: str) -> TopupResponse | None:
        """Official status is updated via webhook or re-querying ``/transaction``."""
        return None
