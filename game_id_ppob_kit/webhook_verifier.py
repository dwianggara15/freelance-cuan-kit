"""Constant-time webhook signature helpers (HMAC-SHA256 & PPOB MD5)."""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WebhookVerificationResult:
    """Outcome of a timestamped webhook signature check."""

    valid: bool
    reason: str


def compute_hmac_sha256(secret: str, payload: bytes) -> str:
    """Compute hex-encoded HMAC-SHA256 digest for ``payload``."""
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_hmac_signature(
    secret: str,
    payload: bytes,
    signature_header: str,
    *,
    prefix: str = "sha256=",
) -> bool:
    """Verify an incoming HMAC-SHA256 header using constant-time comparison."""
    if not secret or not signature_header:
        return False

    candidate = signature_header.strip()
    if prefix and candidate.lower().startswith(prefix.lower()):
        candidate = candidate[len(prefix) :]

    expected = compute_hmac_sha256(secret, payload)
    return hmac.compare_digest(expected.lower(), candidate.lower())


def compute_timestamped_signature(secret: str, timestamp: str, payload: bytes) -> str:
    """Compute ``sha256=<hex>`` over ``f'{timestamp}.' + payload``."""
    signed_content = f"{timestamp}.".encode("utf-8") + payload
    return f"sha256={compute_hmac_sha256(secret, signed_content)}"


def verify_timestamped_signature(
    secret: str,
    timestamp: str,
    payload: bytes,
    signature_header: str,
    *,
    tolerance_seconds: int = 300,
    now: float | None = None,
) -> WebhookVerificationResult:
    """Verify HMAC-SHA256 signature and enforce replay-window timestamp bounds."""
    if not secret:
        return WebhookVerificationResult(False, "Webhook secret is not configured.")
    if not signature_header:
        return WebhookVerificationResult(False, "Missing signature header.")

    if not timestamp:
        # Allow plain payload HMAC when caller omits timestamp header.
        if verify_hmac_signature(secret, payload, signature_header):
            return WebhookVerificationResult(True, "OK")
        return WebhookVerificationResult(False, "Invalid HMAC signature.")

    try:
        ts_value = int(timestamp.strip())
    except ValueError:
        return WebhookVerificationResult(False, "Invalid X-Timestamp header.")

    current_time = time.time() if now is None else now
    if abs(current_time - ts_value) > tolerance_seconds:
        return WebhookVerificationResult(False, "Webhook timestamp outside tolerance window.")

    signed_content = f"{ts_value}.".encode("utf-8") + payload
    if verify_hmac_signature(secret, signed_content, signature_header):
        return WebhookVerificationResult(True, "OK")
    return WebhookVerificationResult(False, "Invalid timestamped HMAC signature.")


def compute_digiflazz_signature(username: str, api_key: str, ref_id: str) -> str:
    """Compute official Digiflazz-style MD5 signature ``md5(username + api_key + ref_id)``."""
    raw = f"{username}{api_key}{ref_id}".encode("utf-8")
    return hashlib.md5(raw).hexdigest()


def verify_digiflazz_signature(
    username: str,
    api_key: str,
    ref_id: str,
    signature: str,
) -> bool:
    """Constant-time verification of Digiflazz-style MD5 callback signatures."""
    if not (username and api_key and ref_id and signature):
        return False
    expected = compute_digiflazz_signature(username, api_key, ref_id)
    return hmac.compare_digest(expected.lower(), signature.strip().lower())
