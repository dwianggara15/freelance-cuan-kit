"""Stdlib HTTP REST API & static demo dashboard server for Game ID & PPOB Kit."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .config import AppConfig, load_config
from .order_store import OrderStore
from .providers import (
    BasePPOBProvider,
    MockPPOBProvider,
    OfficialPPOBProvider,
    ProviderConfigError,
    ProviderError,
    TopupRequest,
)
from .region_mapper import list_supported_games
from .webhook_verifier import (
    compute_timestamped_signature,
    verify_timestamped_signature,
)

STATIC_INDEX_PATH = Path(__file__).resolve().parent / "static" / "index.html"
MAX_REQUEST_BYTES = 262_144  # 256 KiB


@dataclass
class AppContext:
    """Shared runtime dependencies attached to the HTTP server."""

    config: AppConfig
    store: OrderStore
    provider: BasePPOBProvider


def build_provider(config: AppConfig) -> BasePPOBProvider:
    """Instantiate the configured PPOB provider adapter."""
    if config.provider_mode == "official":
        return OfficialPPOBProvider(
            username=config.ppob_username,
            api_key=config.ppob_api_key,
            base_url=config.ppob_base_url,
        )
    return MockPPOBProvider()


def _parse_single_query_params(raw_query: str) -> dict[str, str]:
    parsed = parse_qs(raw_query, keep_blank_values=True)
    return {key: values[-1] if values else "" for key, values in parsed.items()}


def _str_field(data: dict[str, Any], key: str) -> str:
    val = data.get(key)
    return "" if val is None else str(val).strip()


class PPOBRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler dispatching JSON API routes and the static demo UI."""

    server_version = "GameIDPPOBKit/1.0"

    @property
    def ctx(self) -> AppContext:
        return self.server.app_ctx  # type: ignore[attr-defined]

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy stderr logging during unit tests unless verbose/CLI desires it.
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    def _send_bytes(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
        self.send_response(status.value)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", encoded)

    def _send_error_json(self, status: HTTPStatus, error: str, detail: str = "") -> None:
        body: dict[str, Any] = {"ok": False, "error": error}
        if detail:
            body["detail"] = detail
        self._send_json(status, body)

    def _read_raw_body(self) -> bytes | None:
        raw_len = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_len)
        except ValueError:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid Content-Length header.")
            return None
        if length < 0 or length > MAX_REQUEST_BYTES:
            self._send_error_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                f"Payload exceeds {MAX_REQUEST_BYTES} bytes limit.",
            )
            return None
        return self.rfile.read(length) if length > 0 else b""

    def _read_json_object(self) -> tuple[dict[str, Any], bytes] | None:
        raw = self._read_raw_body()
        if raw is None:
            return None
        if not raw:
            return {}, raw
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid JSON payload.", str(exc))
            return None
        if not isinstance(parsed, dict):
            self._send_error_json(HTTPStatus.BAD_REQUEST, "JSON payload must be an object.")
            return None
        return parsed, raw

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        params = _parse_single_query_params(parsed.query)

        if path == "/":
            self._handle_index()
            return
        if path == "/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "status": "healthy",
                    "provider": self.ctx.provider.name,
                    "supported_games": [g["code"] for g in list_supported_games()],
                },
            )
            return
        if path == "/api/games":
            self._send_json(HTTPStatus.OK, {"ok": True, "games": list_supported_games()})
            return
        if path == "/api/check-id":
            self._handle_check_id(params)
            return
        if path == "/api/catalog":
            self._handle_catalog(params.get("game"))
            return
        if path == "/api/orders":
            orders = [o.to_dict() for o in self.ctx.store.list_orders()]
            self._send_json(HTTPStatus.OK, {"ok": True, "orders": orders})
            return
        if path.startswith("/api/orders/"):
            ref_id = path.removeprefix("/api/orders/").strip("/")
            order = self.ctx.store.get_order(ref_id)
            if order is None:
                self._send_error_json(HTTPStatus.NOT_FOUND, f"Order {ref_id!r} not found.")
                return
            self._send_json(HTTPStatus.OK, {"ok": True, "order": order.to_dict()})
            return
        if path == "/api/webhooks/events":
            events = self.ctx.store.list_webhook_events()
            self._send_json(HTTPStatus.OK, {"ok": True, "events": events})
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, f"Route not found: {path}")

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path

        if path == "/api/check-id":
            loaded = self._read_json_object()
            if loaded is None:
                return
            data, _ = loaded
            self._handle_check_id(
                {
                    "game": _str_field(data, "game"),
                    "user_id": _str_field(data, "user_id"),
                    "zone_id": _str_field(data, "zone_id"),
                }
            )
            return
        if path == "/api/orders":
            self._handle_create_order()
            return
        if path == "/api/webhooks/payment":
            self._handle_payment_webhook()
            return
        if path == "/api/webhooks/sign-demo":
            self._handle_sign_demo()
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, f"Route not found: {path}")

    def _handle_index(self) -> None:
        if not STATIC_INDEX_PATH.exists():
            self._send_error_json(HTTPStatus.NOT_FOUND, "Static dashboard not found.")
            return
        html_bytes = STATIC_INDEX_PATH.read_bytes()
        self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", html_bytes)

    def _handle_check_id(self, params: dict[str, str]) -> None:
        game = params.get("game", "").strip()
        user_id = params.get("user_id", "").strip()
        zone_id = params.get("zone_id", "").strip()
        if not game or not user_id:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Both 'game' and 'user_id' are required.",
            )
            return

        result = self.ctx.provider.lookup_account(game, user_id, zone_id)
        status = HTTPStatus.OK if result.valid else HTTPStatus.UNPROCESSABLE_ENTITY
        self._send_json(status, {"ok": result.valid, "result": result.to_dict()})

    def _handle_catalog(self, game: str | None) -> None:
        try:
            items = [item.to_dict() for item in self.ctx.provider.list_catalog(game)]
        except ProviderConfigError as exc:
            self._send_error_json(HTTPStatus.SERVICE_UNAVAILABLE, str(exc))
            return
        except ProviderError as exc:
            self._send_error_json(HTTPStatus.BAD_GATEWAY, str(exc))
            return
        self._send_json(HTTPStatus.OK, {"ok": True, "items": items})

    def _handle_create_order(self) -> None:
        loaded = self._read_json_object()
        if loaded is None:
            return
        data, _ = loaded

        game = _str_field(data, "game")
        user_id = _str_field(data, "user_id")
        zone_id = _str_field(data, "zone_id")
        sku = _str_field(data, "sku").upper()
        ref_id = _str_field(data, "ref_id") or f"ORD-{uuid.uuid4().hex[:10].upper()}"

        if not (game and user_id and sku):
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "'game', 'user_id', and 'sku' are required.",
            )
            return

        if self.ctx.store.get_order(ref_id) is not None:
            self._send_error_json(HTTPStatus.CONFLICT, f"Order ref_id {ref_id!r} already exists.")
            return

        try:
            tx = self.ctx.provider.create_topup(
                TopupRequest(
                    ref_id=ref_id,
                    game=game,
                    user_id=user_id,
                    zone_id=zone_id,
                    sku=sku,
                )
            )
        except ProviderConfigError as exc:
            self._send_error_json(HTTPStatus.SERVICE_UNAVAILABLE, str(exc))
            return
        except ProviderError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return

        order = self.ctx.store.create_order(
            ref_id=tx.ref_id,
            game=game,
            user_id=user_id,
            zone_id=zone_id,
            sku=tx.sku,
            amount_idr=tx.amount_idr,
            status=tx.status,
            provider=tx.provider,
            sn=tx.sn,
            message=tx.message,
        )
        self._send_json(HTTPStatus.CREATED, {"ok": True, "order": order.to_dict()})

    def _handle_payment_webhook(self) -> None:
        loaded = self._read_json_object()
        if loaded is None:
            return
        data, raw_body = loaded

        signature = self.headers.get("X-Signature", "")
        timestamp = self.headers.get("X-Timestamp", "")
        verification = verify_timestamped_signature(
            self.ctx.config.webhook_secret,
            timestamp,
            raw_body,
            signature,
            tolerance_seconds=self.ctx.config.webhook_tolerance_seconds,
        )
        if not verification.valid:
            self._send_error_json(HTTPStatus.UNAUTHORIZED, verification.reason)
            return

        ref_id = _str_field(data, "ref_id")
        status = _str_field(data, "status").upper()
        if not ref_id or status not in {"PENDING", "SUCCESS", "FAILED"}:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Webhook requires 'ref_id' and status in {'PENDING', 'SUCCESS', 'FAILED'}.",
            )
            return

        event_id = _str_field(data, "event_id") or f"evt-{ref_id}-{status}"
        sn = _str_field(data, "sn")
        message = _str_field(data, "message")

        applied = self.ctx.store.apply_webhook_update(
            event_id=event_id,
            ref_id=ref_id,
            status=status,
            sn=sn,
            message=message,
            payload_json=raw_body.decode("utf-8"),
            signature_valid=True,
        )
        if not applied.found:
            self._send_error_json(HTTPStatus.NOT_FOUND, f"Order {ref_id!r} not found.")
            return

        assert applied.order is not None
        self._send_json(
            HTTPStatus.OK,
            {
                "ok": True,
                "already_processed": applied.already_processed,
                "order": applied.order.to_dict(),
            },
        )

    def _handle_sign_demo(self) -> None:
        if self.ctx.config.provider_mode != "mock":
            self._send_error_json(
                HTTPStatus.FORBIDDEN,
                "Demo signature helper is disabled outside mock mode.",
            )
            return

        loaded = self._read_json_object()
        if loaded is None:
            return
        _, raw_body = loaded
        ts = str(int(time.time()))
        sig = compute_timestamped_signature(self.ctx.config.webhook_secret, ts, raw_body)
        self._send_json(
            HTTPStatus.OK,
            {"ok": True, "x_timestamp": ts, "x_signature": sig},
        )


def create_server(
    config: AppConfig | None = None,
    *,
    provider: BasePPOBProvider | None = None,
    quiet: bool = False,
) -> ThreadingHTTPServer:
    """Create and wire a configured ``ThreadingHTTPServer`` instance."""
    cfg = config or load_config()
    store = OrderStore(cfg.db_path)
    resolved_provider = provider or build_provider(cfg)

    server = ThreadingHTTPServer((cfg.host, cfg.port), PPOBRequestHandler)
    server.daemon_threads = True
    server.app_ctx = AppContext(config=cfg, store=store, provider=resolved_provider)  # type: ignore[attr-defined]
    server.quiet = quiet  # type: ignore[attr-defined]
    return server


def close_server(server: ThreadingHTTPServer) -> None:
    """Shut down HTTP server and close SQLite resources cleanly."""
    server.server_close()
    ctx: AppContext | None = getattr(server, "app_ctx", None)
    if ctx is not None:
        ctx.store.close()
