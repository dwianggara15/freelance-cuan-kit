"""Comprehensive unit and HTTP integration tests for game_id_ppob_kit."""

from __future__ import annotations

import json
import threading
import time
import unittest
import urllib.error
import urllib.request
from typing import Any

from game_id_ppob_kit.config import AppConfig, load_config
from game_id_ppob_kit.providers import (
    OfficialPPOBProvider,
    ProviderConfigError,
    TopupRequest,
)
from game_id_ppob_kit.region_mapper import inspect_game_account, list_supported_games
from game_id_ppob_kit.server import close_server, create_server
from game_id_ppob_kit.webhook_verifier import (
    compute_digiflazz_signature,
    compute_hmac_sha256,
    compute_timestamped_signature,
    verify_digiflazz_signature,
    verify_hmac_signature,
    verify_timestamped_signature,
)


class ConfigTests(unittest.TestCase):
    def test_load_config_defaults_and_validation(self) -> None:
        cfg = load_config({})
        self.assertEqual(cfg.provider_mode, "mock")
        self.assertEqual(cfg.port, 8000)

        with self.assertRaises(ValueError):
            AppConfig(provider_mode="invalid")
        with self.assertRaises(ValueError):
            AppConfig(port=70000)


class RegionMapperTests(unittest.TestCase):
    def test_mlbb_validation_and_regions(self) -> None:
        id_res = inspect_game_account("ml", "123456789", "2145")
        self.assertTrue(id_res.valid)
        self.assertEqual(id_res.game, "mlbb")
        self.assertEqual(id_res.region, "Indonesia (SEA)")
        self.assertEqual(id_res.formatted_id, "123456789 (2145)")

        sea_res = inspect_game_account("mlbb", "123456789", "3500")
        self.assertTrue(sea_res.valid)
        self.assertEqual(sea_res.region, "Southeast Asia")

        missing_zone = inspect_game_account("mlbb", "123456789", "")
        self.assertFalse(missing_zone.valid)
        self.assertEqual(missing_zone.server_code, "MISSING_ZONE")

    def test_genshin_uid_server_mapping(self) -> None:
        cases = [
            ("612345678", "America", "NA"),
            ("712345678", "Europe", "EU"),
            ("812345678", "Asia (ID/SEA/JP/KR)", "OS_ASIA"),
            ("1812345678", "Asia (ID/SEA/JP/KR)", "OS_ASIA"),
            ("912345678", "TW / HK / MO", "OS_CHT"),
            ("112345678", "Mainland China", "CN"),
        ]
        for uid, expected_region, expected_code in cases:
            res = inspect_game_account("gi", uid)
            self.assertTrue(res.valid, msg=uid)
            self.assertEqual(res.region, expected_region)
            self.assertEqual(res.server_code, expected_code)

    def test_valorant_ff_pubgm_and_unknown(self) -> None:
        val = inspect_game_account("val", "AnggaDev#ID01")
        self.assertTrue(val.valid)
        self.assertEqual(val.server_code, "AP")

        val_eu = inspect_game_account("valorant", "PlayerOne#EUW")
        self.assertTrue(val_eu.valid)
        self.assertEqual(val_eu.server_code, "EU")

        ff = inspect_game_account("freefire", "2091847561")
        self.assertTrue(ff.valid)
        self.assertEqual(ff.region, "Indonesia / SEA")

        pubg = inspect_game_account("pubg", "5123456789")
        self.assertTrue(pubg.valid)
        self.assertEqual(pubg.server_code, "PUBGM-ID")

        unknown = inspect_game_account("tetris", "12345")
        self.assertFalse(unknown.valid)
        self.assertGreaterEqual(len(list_supported_games()), 5)


class WebhookVerifierTests(unittest.TestCase):
    def test_hmac_and_timestamp_replay_protection(self) -> None:
        secret = "unit-test-secret"
        payload = b'{"ref_id":"ORD-1","status":"SUCCESS"}'
        sig = f"sha256={compute_hmac_sha256(secret, payload)}"

        self.assertTrue(verify_hmac_signature(secret, payload, sig))
        self.assertFalse(verify_hmac_signature(secret, payload, "sha256=wrong"))
        self.assertFalse(verify_hmac_signature("", payload, sig))

        now = 1_700_000_000
        ts_sig = compute_timestamped_signature(secret, str(now), payload)
        ok_res = verify_timestamped_signature(secret, str(now), payload, ts_sig, now=now + 30)
        self.assertTrue(ok_res.valid)

        stale_res = verify_timestamped_signature(
            secret, str(now - 600), payload, ts_sig, tolerance_seconds=300, now=now
        )
        self.assertFalse(stale_res.valid)

    def test_digiflazz_md5_signature(self) -> None:
        sig = compute_digiflazz_signature("user01", "key01", "REF-99")
        self.assertTrue(verify_digiflazz_signature("user01", "key01", "REF-99", sig))
        self.assertFalse(verify_digiflazz_signature("user01", "key01", "REF-99", "deadbeef"))


class OfficialAdapterTests(unittest.TestCase):
    def test_requires_credentials_when_missing(self) -> None:
        adapter = OfficialPPOBProvider(username="", api_key="")
        with self.assertRaises(ProviderConfigError):
            adapter.list_catalog()

    def test_official_rejects_unexpected_response_shape(self) -> None:
        adapter = OfficialPPOBProvider(
            username="demo_user",
            api_key="demo_key",
            transport=lambda _url, _payload: {"data": "not-a-list"},
        )
        from game_id_ppob_kit.providers import ProviderError

        with self.assertRaises(ProviderError):
            adapter.list_catalog()

    def test_official_catalog_and_transaction_with_fake_transport(self) -> None:
        captured: list[tuple[str, dict[str, Any]]] = []

        def fake_transport(url: str, payload: dict[str, Any]) -> dict[str, Any]:
            captured.append((url, payload))
            if url.endswith("/price-list"):
                return {
                    "data": [
                        {
                            "buyer_sku_code": "ML86",
                            "brand": "MOBILE LEGENDS",
                            "product_name": "MLBB 86 Diamonds",
                            "price": 19500,
                            "buyer_product_status": True,
                            "seller_product_status": True,
                            "category": "Games",
                        }
                    ]
                }
            return {
                "data": {
                    "ref_id": payload["ref_id"],
                    "buyer_sku_code": payload["buyer_sku_code"],
                    "price": 19500,
                    "status": "Sukses",
                    "sn": "SN-OFFICIAL-01",
                    "message": "Transaksi Sukses",
                }
            }

        adapter = OfficialPPOBProvider(
            username="demo_user",
            api_key="demo_key",
            transport=fake_transport,
        )
        items = adapter.list_catalog("mlbb")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].sku, "ML86")

        tx = adapter.create_topup(
            TopupRequest(
                ref_id="REF-OFFICIAL-1",
                game="mlbb",
                user_id="123456789",
                zone_id="2145",
                sku="ML86",
            )
        )
        self.assertEqual(tx.status, "SUCCESS")
        self.assertEqual(tx.sn, "SN-OFFICIAL-01")
        self.assertEqual(captured[-1][1]["customer_no"], "1234567892145")
        self.assertEqual(
            captured[-1][1]["sign"],
            compute_digiflazz_signature("demo_user", "demo_key", "REF-OFFICIAL-1"),
        )


class ServerIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = AppConfig(
            host="127.0.0.1",
            port=0,
            provider_mode="mock",
            webhook_secret="integration-secret",
            db_path=":memory:",
        )
        self.server = create_server(self.cfg, quiet=True)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        close_server(self.server)
        self.thread.join(timeout=2)

    def _raw_request(
        self,
        method: str,
        path: str,
        *,
        raw_body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, bytes]:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=raw_body,
            headers=headers or {},
            method=method,
        )
        try:
            with self.opener.open(req, timeout=5) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, exc.read()
            finally:
                exc.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        req_headers = {"Accept": "application/json"}
        raw: bytes | None = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            req_headers["Content-Type"] = "application/json"
        if headers:
            req_headers.update(headers)

        status, resp_bytes = self._raw_request(method, path, raw_body=raw, headers=req_headers)
        return status, json.loads(resp_bytes.decode("utf-8"))

    def test_health_and_dashboard_html(self) -> None:
        status, health = self._request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertTrue(health["ok"])
        self.assertEqual(health["provider"], "mock")

        html_status, html_bytes = self._raw_request("GET", "/")
        self.assertEqual(html_status, 200)
        self.assertIn("Game ID Checker", html_bytes.decode("utf-8"))

    def test_check_id_get_and_post(self) -> None:
        status, data = self._request("GET", "/api/check-id?game=mlbb&user_id=123456789&zone_id=2145")
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["result"]["nickname"], "AnggaMythicID")
        self.assertEqual(data["result"]["region"], "Indonesia (SEA)")

        bad_status, bad_data = self._request(
            "POST",
            "/api/check-id",
            body={"game": "mlbb", "user_id": "123456789", "zone_id": None},
        )
        self.assertEqual(bad_status, 422)
        self.assertFalse(bad_data["ok"])
        self.assertEqual(bad_data["result"]["server_code"], "MISSING_ZONE")

    def test_order_creation_and_idempotent_signed_webhook(self) -> None:
        cat_status, cat = self._request("GET", "/api/catalog?game=mlbb")
        self.assertEqual(cat_status, 200)
        self.assertGreaterEqual(len(cat["items"]), 1)

        create_status, created = self._request(
            "POST",
            "/api/orders",
            body={
                "ref_id": "ORD-TEST-001",
                "game": "mlbb",
                "user_id": "123456789",
                "zone_id": "2145",
                "sku": "ML86",
            },
        )
        self.assertEqual(create_status, 201)
        self.assertEqual(created["order"]["status"], "PENDING")

        # Duplicate ref_id should return 409 Conflict
        dup_status, _ = self._request(
            "POST",
            "/api/orders",
            body={
                "ref_id": "ORD-TEST-001",
                "game": "mlbb",
                "user_id": "123456789",
                "zone_id": "2145",
                "sku": "ML86",
            },
        )
        self.assertEqual(dup_status, 409)

        # Invalid HMAC signature must return 401
        wh_body = {
            "event_id": "evt-001",
            "ref_id": "ORD-TEST-001",
            "status": "SUCCESS",
            "sn": "SN-777",
            "message": "Topup delivered",
        }
        unauth_status, _ = self._request(
            "POST",
            "/api/webhooks/payment",
            body=wh_body,
            headers={"X-Signature": "sha256=invalid"},
        )
        self.assertEqual(unauth_status, 401)

        # Valid timestamped HMAC signature settles order
        ts = str(int(time.time()))
        raw_bytes = json.dumps(wh_body).encode("utf-8")
        sig = compute_timestamped_signature(self.cfg.webhook_secret, ts, raw_bytes)
        wh_headers = {
            "Content-Type": "application/json",
            "X-Timestamp": ts,
            "X-Signature": sig,
        }
        settled_status, settled_raw = self._raw_request(
            "POST", "/api/webhooks/payment", raw_body=raw_bytes, headers=wh_headers
        )
        self.assertEqual(settled_status, 200)
        settled = json.loads(settled_raw.decode("utf-8"))
        self.assertTrue(settled["ok"])
        self.assertFalse(settled["already_processed"])
        self.assertEqual(settled["order"]["status"], "SUCCESS")
        self.assertEqual(settled["order"]["sn"], "SN-777")

        # Replaying the exact same event_id must be idempotent
        replay_status, replay_raw = self._raw_request(
            "POST", "/api/webhooks/payment", raw_body=raw_bytes, headers=wh_headers
        )
        self.assertEqual(replay_status, 200)
        replayed = json.loads(replay_raw.decode("utf-8"))
        self.assertTrue(replayed["already_processed"])

        # Order lookup and webhook audit log reflect settlement
        get_status, fetched = self._request("GET", "/api/orders/ORD-TEST-001")
        self.assertEqual(get_status, 200)
        self.assertEqual(fetched["order"]["status"], "SUCCESS")

        evt_status, events = self._request("GET", "/api/webhooks/events")
        self.assertEqual(evt_status, 200)
        self.assertEqual(len(events["events"]), 1)

    def test_sign_demo_forbidden_in_official_mode(self) -> None:
        official_srv = create_server(
            AppConfig(host="127.0.0.1", port=0, provider_mode="official"),
            quiet=True,
        )
        port = official_srv.server_address[1]
        thread = threading.Thread(target=official_srv.serve_forever, daemon=True)
        thread.start()
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/webhooks/sign-demo",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.opener.open(req, timeout=5)
            self.assertEqual(ctx.exception.code, 403)
            ctx.exception.close()
        finally:
            official_srv.shutdown()
            close_server(official_srv)
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
