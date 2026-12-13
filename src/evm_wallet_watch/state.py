"""Baseline state persistence.

The state file remembers, per wallet, the balances and transfer hashes
seen at the last check. A later check compares fresh data against this
baseline, so only genuinely new incoming transfers are reported.

Writes are atomic: data goes to a temporary file first and is then
renamed over the target, so a crash mid-write cannot corrupt the
baseline.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .models import normalize_address

MAX_REMEMBERED_HASHES = 200


@dataclass
class WalletBaseline:
    """What was true at the last check of one wallet."""

    native_balance_wei: int = 0
    token_balances: dict[str, int] = field(default_factory=dict)
    seen_tx_hashes: list[str] = field(default_factory=list)
    checked_at: str = ""

    def remember(self, tx_hashes: list[str]) -> None:
        """Merge *tx_hashes* into the seen set, keeping it bounded."""
        merged = list(dict.fromkeys([*tx_hashes, *self.seen_tx_hashes]))
        self.seen_tx_hashes = merged[:MAX_REMEMBERED_HASHES]

    def to_dict(self) -> dict:
        return {
            "native_balance_wei": str(self.native_balance_wei),
            "token_balances": {
                symbol: str(raw) for symbol, raw in self.token_balances.items()
            },
            "seen_tx_hashes": self.seen_tx_hashes,
            "checked_at": self.checked_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WalletBaseline":
        return cls(
            native_balance_wei=int(data.get("native_balance_wei", 0)),
            token_balances={
                symbol: int(raw)
                for symbol, raw in data.get("token_balances", {}).items()
            },
            seen_tx_hashes=list(data.get("seen_tx_hashes", [])),
            checked_at=str(data.get("checked_at", "")),
        )


class StateStore:
    """Load and save baselines for all watched wallets."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._baselines: dict[str, WalletBaseline] = {}

    def load(self) -> None:
        """Read the state file if it exists. Missing file means empty."""
        if not self.path.exists():
            self._baselines = {}
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"cannot read state file {self.path}: {exc}") from exc
        wallets = raw.get("wallets", {}) if isinstance(raw, dict) else {}
        self._baselines = {
            normalize_address(address): WalletBaseline.from_dict(data)
            for address, data in wallets.items()
        }

    def save(self) -> None:
        """Persist baselines atomically."""
        payload = {
            "version": 1,
            "wallets": {
                address: baseline.to_dict()
                for address, baseline in sorted(self._baselines.items())
            },
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent), prefix=self.path.name, suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, sort_keys=True)
                handle.write("\n")
            os.replace(tmp_name, self.path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def get(self, address: str) -> WalletBaseline | None:
        return self._baselines.get(normalize_address(address))

    def set(self, address: str, baseline: WalletBaseline) -> None:
        self._baselines[normalize_address(address)] = baseline

    def remove(self, address: str) -> bool:
        return self._baselines.pop(normalize_address(address), None) is not None
