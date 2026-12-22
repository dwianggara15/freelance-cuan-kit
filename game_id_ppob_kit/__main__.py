"""CLI entry point for running the Game ID & PPOB Webhook Kit."""

from __future__ import annotations

import argparse
from dataclasses import replace

from .config import load_config
from .server import close_server, create_server


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI flags overriding environment configuration."""
    parser = argparse.ArgumentParser(
        prog="python -m game_id_ppob_kit",
        description="Run the Game ID Checker, Region Mapper & Official PPOB Webhook API server.",
    )
    parser.add_argument("--host", default=None, help="Bind host (default: PPOB_HOST or 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Bind port (default: PPOB_PORT or 8000)")
    parser.add_argument(
        "--provider",
        choices=("mock", "official"),
        default=None,
        help="Provider adapter mode (default: PPOB_PROVIDER or mock)",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help="SQLite database path (default: PPOB_DB_PATH or :memory:)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Launch the HTTP server until interrupted."""
    args = parse_args(argv)
    cfg = load_config()
    if args.host is not None:
        cfg = replace(cfg, host=args.host)
    if args.port is not None:
        cfg = replace(cfg, port=args.port)
    if args.provider is not None:
        cfg = replace(cfg, provider_mode=args.provider)
    if args.db_path is not None:
        cfg = replace(cfg, db_path=args.db_path)

    server = create_server(cfg)
    host, port = server.server_address[:2]
    print(f"Game ID & PPOB Kit running on http://{host}:{port} [provider={cfg.provider_mode}]")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down cleanly...")
    finally:
        close_server(server)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
