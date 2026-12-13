"""Core deposit detection logic.

A check fetches fresh balances and recent token transfers, then
compares them with the stored baseline:

- An incoming transfer whose hash was not seen before is a deposit.
- A native or tracked token balance higher than the baseline also
  counts as a deposit, which catches native coin transfers and any
  token movement outside the recent transfer window.
- Outgoing transfers are never reported as deposits.
- The first check of a wallet only records the baseline. Reporting
  history as new deposits would be noise.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .blockscout import BlockscoutClient
from .config import Config
from .models import Wallet, WalletReport
from .state import StateStore, WalletBaseline

TRANSFER_WINDOW = 20


def check_wallet(
    client: BlockscoutClient,
    wallet: Wallet,
    baseline: WalletBaseline | None,
    transfer_limit: int = TRANSFER_WINDOW,
) -> tuple[WalletReport, WalletBaseline]:
    """Check one wallet and return its report plus the new baseline."""
    native_balance = client.native_balance(wallet.address)
    token_balances = {
        token.symbol: client.token_balance(wallet.address, token.contract)
        for token in wallet.tokens
    }
    transfers = client.token_transfers(wallet.address, limit=transfer_limit)

    first_check = baseline is None
    seen = set(baseline.seen_tx_hashes) if baseline else set()
    new_deposits = []
    if not first_check:
        new_deposits = [
            transfer
            for transfer in transfers
            if transfer.is_incoming_to(wallet.address)
            and transfer.tx_hash not in seen
        ]

    balance_increased = False
    if baseline is not None:
        if native_balance > baseline.native_balance_wei:
            balance_increased = True
        for symbol, raw in token_balances.items():
            if raw > baseline.token_balances.get(symbol, 0):
                balance_increased = True

    report = WalletReport(
        wallet=wallet,
        native_balance_wei=native_balance,
        token_balances=token_balances,
        new_deposits=new_deposits,
        balance_increased=balance_increased,
        first_check=first_check,
    )

    new_baseline = WalletBaseline(
        native_balance_wei=native_balance,
        token_balances=dict(token_balances),
        seen_tx_hashes=list(baseline.seen_tx_hashes) if baseline else [],
        checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    new_baseline.remember([transfer.tx_hash for transfer in transfers])
    return report, new_baseline


def check_all(
    client: BlockscoutClient,
    config: Config,
    store: StateStore,
    transfer_limit: int = TRANSFER_WINDOW,
) -> list[WalletReport]:
    """Check every configured wallet and persist updated baselines."""
    reports: list[WalletReport] = []
    for wallet in config.wallets:
        report, baseline = check_wallet(
            client, wallet, store.get(wallet.address), transfer_limit
        )
        store.set(wallet.address, baseline)
        reports.append(report)
    store.save()
    return reports
