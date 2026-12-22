"""Deterministic game account ID validator and server-region mapper.

Validates user IDs / zone IDs against per-game structural rules and maps
documented server prefixes or zone ranges to human-readable regions without
scraping any third-party checkout site.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Callable


@dataclass(frozen=True, slots=True)
class GameSpec:
    """Validation and formatting specification for a supported game."""

    code: str
    name: str
    requires_zone: bool
    user_id_label: str
    zone_id_label: str | None
    example_user_id: str
    example_zone_id: str
    user_pattern: re.Pattern[str]
    zone_pattern: re.Pattern[str] | None
    region_resolver: Callable[[str, str], tuple[str, str]]


@dataclass(frozen=True, slots=True)
class RegionCheckResult:
    """Structured result returned from game ID & region inspection."""

    valid: bool
    game: str
    game_name: str
    user_id: str
    zone_id: str
    formatted_id: str
    region: str
    server_code: str
    reason: str

    def to_dict(self) -> dict[str, object]:
        """Serialize the result into a JSON-ready dictionary."""
        return asdict(self)


def _resolve_mlbb_region(user_id: str, zone_id: str) -> tuple[str, str]:
    """Map Mobile Legends zone ID prefix/range to server region."""
    zone_num = int(zone_id)
    if 1000 <= zone_num <= 2999:
        return "Indonesia (SEA)", f"ML-ID-{zone_id[:2]}"
    if 3000 <= zone_num <= 5999:
        return "Southeast Asia", f"ML-SEA-{zone_id[:2]}"
    if 6000 <= zone_num <= 9999:
        return "Global / Europe-Americas", f"ML-GLB-{zone_id[:2]}"
    return "Advance / Special Server", f"ML-SPC-{zone_id[:2]}"


def _resolve_ff_region(user_id: str, _zone_id: str) -> tuple[str, str]:
    """Map Free Fire numeric UID prefix to primary regional cluster."""
    prefix = user_id[0]
    if prefix in {"1", "2", "3"}:
        return "Indonesia / SEA", f"FF-ID-{user_id[:2]}"
    if prefix in {"4", "5", "6"}:
        return "Asia / MENA", f"FF-AS-{user_id[:2]}"
    return "Global", f"FF-GLB-{user_id[:2]}"


_GENSHIN_PREFIX_REGIONS: dict[str, tuple[str, str]] = {
    "6": ("America", "NA"),
    "7": ("Europe", "EU"),
    "8": ("Asia (ID/SEA/JP/KR)", "OS_ASIA"),
    "9": ("TW / HK / MO", "OS_CHT"),
}


def _resolve_genshin_region(user_id: str, _zone_id: str) -> tuple[str, str]:
    """Map official Genshin Impact UID leading digits to server region."""
    if user_id.startswith("18"):
        return "Asia (ID/SEA/JP/KR)", "OS_ASIA"
    if user_id[0] in _GENSHIN_PREFIX_REGIONS:
        return _GENSHIN_PREFIX_REGIONS[user_id[0]]
    return "Mainland China", "CN"


_VALORANT_TAG_PREFIXES: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("ID", "AP", "SG", "MY", "PH", "TH", "SEA", "JP", "OCE"), "Asia-Pacific", "AP"),
    (("EU", "TR", "MENA", "GB", "DE", "FR"), "Europe", "EU"),
    (("NA", "US", "CA", "BR", "LATAM"), "North / Latin America", "NA"),
    (("KR",), "Korea", "KR"),
)


def _resolve_valorant_region(user_id: str, _zone_id: str) -> tuple[str, str]:
    """Infer Valorant shard hint from Riot ID tagline."""
    _, tag = user_id.split("#", maxsplit=1)
    upper_tag = tag.upper()
    for prefixes, region, shard in _VALORANT_TAG_PREFIXES:
        if upper_tag.startswith(prefixes):
            return region, shard
    return "Asia-Pacific (Default)", "AP"


def _resolve_pubgm_region(user_id: str, _zone_id: str) -> tuple[str, str]:
    """Map PUBG Mobile numeric UID prefix to regional cluster."""
    if user_id.startswith("5"):
        return "Indonesia / Global", "PUBGM-ID"
    if user_id.startswith(("6", "7")):
        return "Asia / KRJP", "PUBGM-AS"
    return "Global", "PUBGM-GLB"


_GAME_SPECS: dict[str, GameSpec] = {
    "mlbb": GameSpec(
        code="mlbb",
        name="Mobile Legends: Bang Bang",
        requires_zone=True,
        user_id_label="User ID (6-12 digits)",
        zone_id_label="Zone ID (4-5 digits)",
        example_user_id="123456789",
        example_zone_id="2145",
        user_pattern=re.compile(r"^\d{6,12}$"),
        zone_pattern=re.compile(r"^\d{4,5}$"),
        region_resolver=_resolve_mlbb_region,
    ),
    "ff": GameSpec(
        code="ff",
        name="Free Fire",
        requires_zone=False,
        user_id_label="Player ID (8-12 digits)",
        zone_id_label=None,
        example_user_id="2091847561",
        example_zone_id="",
        user_pattern=re.compile(r"^\d{8,12}$"),
        zone_pattern=None,
        region_resolver=_resolve_ff_region,
    ),
    "genshin": GameSpec(
        code="genshin",
        name="Genshin Impact",
        requires_zone=False,
        user_id_label="UID (9-10 digits)",
        zone_id_label=None,
        example_user_id="812345678",
        example_zone_id="",
        user_pattern=re.compile(r"^\d{9,10}$"),
        zone_pattern=None,
        region_resolver=_resolve_genshin_region,
    ),
    "valorant": GameSpec(
        code="valorant",
        name="Valorant",
        requires_zone=False,
        user_id_label="Riot ID (Name#TAG)",
        zone_id_label=None,
        example_user_id="AnggaDev#ID01",
        example_zone_id="",
        user_pattern=re.compile(r"^[A-Za-z0-9 _.-]{3,16}#[A-Za-z0-9]{2,5}$"),
        zone_pattern=None,
        region_resolver=_resolve_valorant_region,
    ),
    "pubgm": GameSpec(
        code="pubgm",
        name="PUBG Mobile",
        requires_zone=False,
        user_id_label="Character ID (8-12 digits)",
        zone_id_label=None,
        example_user_id="5123456789",
        example_zone_id="",
        user_pattern=re.compile(r"^\d{8,12}$"),
        zone_pattern=None,
        region_resolver=_resolve_pubgm_region,
    ),
}

_GAME_ALIASES: dict[str, str] = {
    "ml": "mlbb",
    "mobile_legends": "mlbb",
    "mobile_legends_bang_bang": "mlbb",
    "freefire": "ff",
    "free_fire": "ff",
    "gi": "genshin",
    "genshin_impact": "genshin",
    "val": "valorant",
    "pubg": "pubgm",
    "pubg_mobile": "pubgm",
}


def normalize_game_code(game: str) -> str:
    """Resolve user-provided game identifiers or aliases to canonical codes."""
    cleaned = re.sub(r"[\s-]+", "_", game.strip().lower())
    return _GAME_ALIASES.get(cleaned, cleaned)


def list_supported_games() -> list[dict[str, object]]:
    """Return metadata for all supported games."""
    return [
        {
            "code": spec.code,
            "name": spec.name,
            "requires_zone": spec.requires_zone,
            "user_id_label": spec.user_id_label,
            "zone_id_label": spec.zone_id_label,
            "example_user_id": spec.example_user_id,
            "example_zone_id": spec.example_zone_id,
        }
        for spec in _GAME_SPECS.values()
    ]


def inspect_game_account(game: str, user_id: str, zone_id: str = "") -> RegionCheckResult:
    """Validate a game account ID/zone and resolve its region metadata."""
    canonical = normalize_game_code(game)
    cleaned_uid = user_id.strip()
    cleaned_zone = zone_id.strip()
    spec = _GAME_SPECS.get(canonical)

    if spec is None:
        return RegionCheckResult(
            valid=False,
            game=canonical,
            game_name="Unknown Game",
            user_id=cleaned_uid,
            zone_id=cleaned_zone,
            formatted_id=cleaned_uid,
            region="Unknown",
            server_code="UNKNOWN",
            reason=f"Unsupported game code: {game!r}",
        )

    if not spec.user_pattern.match(cleaned_uid):
        return RegionCheckResult(
            valid=False,
            game=spec.code,
            game_name=spec.name,
            user_id=cleaned_uid,
            zone_id=cleaned_zone,
            formatted_id=cleaned_uid,
            region="Unknown",
            server_code="INVALID_UID",
            reason=f"Invalid {spec.user_id_label} format.",
        )

    if spec.requires_zone:
        if not cleaned_zone:
            return RegionCheckResult(
                valid=False,
                game=spec.code,
                game_name=spec.name,
                user_id=cleaned_uid,
                zone_id=cleaned_zone,
                formatted_id=cleaned_uid,
                region="Unknown",
                server_code="MISSING_ZONE",
                reason=f"{spec.zone_id_label} is required for {spec.name}.",
            )
        if spec.zone_pattern is not None and not spec.zone_pattern.match(cleaned_zone):
            return RegionCheckResult(
                valid=False,
                game=spec.code,
                game_name=spec.name,
                user_id=cleaned_uid,
                zone_id=cleaned_zone,
                formatted_id=cleaned_uid,
                region="Unknown",
                server_code="INVALID_ZONE",
                reason=f"Invalid {spec.zone_id_label} format.",
            )

    region, server_code = spec.region_resolver(cleaned_uid, cleaned_zone)
    formatted_id = f"{cleaned_uid} ({cleaned_zone})" if spec.requires_zone else cleaned_uid

    return RegionCheckResult(
        valid=True,
        game=spec.code,
        game_name=spec.name,
        user_id=cleaned_uid,
        zone_id=cleaned_zone,
        formatted_id=formatted_id,
        region=region,
        server_code=server_code,
        reason="OK",
    )
