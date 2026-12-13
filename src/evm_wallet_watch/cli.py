"""Command line interface.

Exit codes are part of the interface, so scripts and cron jobs can
react without parsing output:

- ``0``: success, no new deposit.
- ``1``: usage or configuration error.
- ``2``: success, at least one new deposit was found.
- ``3``: the explorer API could not be reached or returned an error.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Callable, Optional, Sequence

from . import __version__
from .blockscout import BlockscoutClient, BlockscoutError
from .config import (
    Config,
    default_config_path,
    default_state_path,
    load_config,
    parse_token_spec,
    save_config,
)
from .models import Wallet, WalletReport, format_units
from .state import StateStore
from .watcher import check_all

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_DEPOSIT = 2
EXIT_API = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evm-wallet-watch",
        description=(
            "Watch EVM wallets for incoming deposits through the public "
            "Blockscout API. No API key and no third party dependencies."
        ),
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        help="config file path (default: %(default)s)",
    )
    parser.add_argument(
        "--state",
        type=Path,
        default=default_state_path(),
        help="state file path (default: %(default)s)",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="Blockscout API base URL, overrides the config value",
    )
    parser.add_argument(
        "--json", action="store_true", help="print machine readable JSON"
    )

    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="add a wallet to the watch list")
    add.add_argument("address", help="EVM wallet address, 0x followed by 40 hex chars")
    add.add_argument("--label", default="", help="human friendly label")
    add.add_argument(
        "--token",
        action="append",
        default=[],
        metavar="SYMBOL:CONTRACT[:DECIMALS]",
        help="ERC-20 token to track, may be repeated",
    )

    remove = sub.add_parser("remove", help="remove a wallet from the watch list")
    remove.add_argument("address", help="EVM wallet address to remove")

    sub.add_parser("list", help="list watched wallets")

    check = sub.add_parser("check", help="check all wallets once")
    check.add_argument(
        "--limit",
        type=int,
        default=20,
        help="recent transfers to scan per wallet (default: %(default)s)",
    )

    watch = sub.add_parser("watch", help="check repeatedly on an interval")
    watch.add_argument(
        "--interval",
        type=float,
        default=300.0,
        help="seconds between checks (default: %(default)s)",
    )
    watch.add_argument(
        "--limit",
        type=int,
        default=20,
        help="recent transfers to scan per wallet (default: %(default)s)",
    )
    watch.add_argument(
        "--iterations",
        type=int,
        default=0,
        help="stop after N checks, 0 means run until interrupted",
    )
    return parser


def format_report_text(report: WalletReport) -> str:
    """Render one wallet report as plain text."""
    wallet = report.wallet
    lines = [f"{wallet.display_name} ({wallet.address})"]
    lines.append(f"  native balance: {format_units(report.native_balance_wei, 18)}")
    decimals_by_symbol = {token.symbol: token.decimals for token in wallet.tokens}
    for symbol, raw in sorted(report.token_balances.items()):
        amount = format_units(raw, decimals_by_symbol.get(symbol, 18))
        lines.append(f"  {symbol} balance: {amount}")
    if report.first_check:
        lines.append("  first check, baseline recorded")
    elif report.new_deposits:
        for transfer in report.new_deposits:
            lines.append(
                f"  DEPOSIT {transfer.amount} {transfer.token_symbol} "
                f"from {transfer.sender} tx {transfer.tx_hash}"
            )
    elif report.balance_increased:
        lines.append("  DEPOSIT balance increased since last check")
    else:
        lines.append("  no new deposits")
    return "\n".join(lines)


def _print_reports(reports: list[WalletReport], as_json: bool) -> None:
    if as_json:
        payload = {
            "wallets": [report.to_dict() for report in reports],
            "new_deposit": any(r.has_new_deposit and not r.first_check for r in reports),
        }
        print(json.dumps(payload, indent=2))
    else:
        for report in reports:
            print(format_report_text(report))


def _load_or_report(args: argparse.Namespace) -> Config:
    config = load_config(args.config)
    if args.base_url:
        config.base_url = args.base_url
    return config


def _cmd_add(args: argparse.Namespace) -> int:
    config = _load_or_report(args)
    tokens = tuple(parse_token_spec(spec) for spec in args.token)
    wallet = Wallet(address=args.address, label=args.label, tokens=tokens)
    added = config.add_wallet(wallet)
    save_config(args.config, config)
    verb = "added" if added else "updated"
    if args.json:
        print(json.dumps({"status": verb, "wallet": wallet.to_dict()}, indent=2))
    else:
        print(f"{verb} {wallet.display_name} ({wallet.address})")
    return EXIT_OK


def _cmd_remove(args: argparse.Namespace) -> int:
    config = _load_or_report(args)
    removed = config.remove_wallet(args.address)
    if removed:
        save_config(args.config, config)
        store = StateStore(args.state)
        store.load()
        if store.remove(args.address):
            store.save()
    if args.json:
        print(json.dumps({"removed": removed, "address": args.address.lower()}))
    else:
        print("removed" if removed else "not in watch list")
    return EXIT_OK if removed else EXIT_USAGE


def _cmd_list(args: argparse.Namespace) -> int:
    config = _load_or_report(args)
    if args.json:
        print(json.dumps(config.to_dict(), indent=2))
        return EXIT_OK
    if not config.wallets:
        print("no wallets watched yet, add one with: evm-wallet-watch add ADDRESS")
        return EXIT_OK
    for wallet in config.wallets:
        tokens = ", ".join(token.symbol for token in wallet.tokens) or "native only"
        print(f"{wallet.address}  {wallet.label or '-'}  [{tokens}]")
    return EXIT_OK


def _run_check(args: argparse.Namespace, config: Config) -> int:
    if not config.wallets:
        print("no wallets watched yet, add one first", file=sys.stderr)
        return EXIT_USAGE
    client = BlockscoutClient(base_url=config.base_url)
    store = StateStore(args.state)
    store.load()
    try:
        reports = check_all(client, config, store, transfer_limit=args.limit)
    except BlockscoutError as exc:
        print(f"explorer API error: {exc}", file=sys.stderr)
        return EXIT_API
    _print_reports(reports, args.json)
    found = any(r.has_new_deposit and not r.first_check for r in reports)
    return EXIT_DEPOSIT if found else EXIT_OK


def _cmd_check(args: argparse.Namespace) -> int:
    return _run_check(args, _load_or_report(args))


def _cmd_watch(
    args: argparse.Namespace,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    config = _load_or_report(args)
    iteration = 0
    worst = EXIT_OK
    try:
        while True:
            iteration += 1
            code = _run_check(args, config)
            if code == EXIT_DEPOSIT:
                worst = EXIT_DEPOSIT
            elif code != EXIT_OK and worst == EXIT_OK:
                worst = code
            if args.iterations and iteration >= args.iterations:
                return worst
            sleep(args.interval)
    except KeyboardInterrupt:
        return worst


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handlers = {
        "add": _cmd_add,
        "remove": _cmd_remove,
        "list": _cmd_list,
        "check": _cmd_check,
        "watch": _cmd_watch,
    }
    try:
        return handlers[args.command](args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
