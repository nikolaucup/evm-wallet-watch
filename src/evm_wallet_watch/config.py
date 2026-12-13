"""JSON configuration file handling.

The config lists the wallets under watch and the explorer base URL.
It is plain JSON so it stays easy to edit by hand, diff, and back up.

Example::

    {
      "base_url": "https://eth.blockscout.com/api",
      "wallets": [
        {
          "address": "0x0000000000000000000000000000000000000000",
          "label": "example wallet",
          "tokens": [
            {
              "contract": "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",
              "symbol": "USDC",
              "decimals": 6
            }
          ]
        }
      ]
    }
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .blockscout import DEFAULT_BASE_URL
from .models import Token, Wallet, normalize_address


@dataclass
class Config:
    """Parsed configuration."""

    base_url: str = DEFAULT_BASE_URL
    wallets: list[Wallet] = field(default_factory=list)

    def find(self, address: str) -> Wallet | None:
        target = normalize_address(address)
        for wallet in self.wallets:
            if wallet.address == target:
                return wallet
        return None

    def add_wallet(self, wallet: Wallet) -> bool:
        """Add *wallet*, or merge tokens into an existing entry.

        Returns True when a new wallet was added, False when an
        existing wallet was updated.
        """
        existing = self.find(wallet.address)
        if existing is None:
            self.wallets.append(wallet)
            return True
        merged = list(existing.tokens)
        known = {token.contract for token in merged}
        for token in wallet.tokens:
            if token.contract not in known:
                merged.append(token)
        label = wallet.label or existing.label
        self.wallets[self.wallets.index(existing)] = Wallet(
            address=existing.address, label=label, tokens=tuple(merged)
        )
        return False

    def remove_wallet(self, address: str) -> bool:
        target = normalize_address(address)
        before = len(self.wallets)
        self.wallets = [w for w in self.wallets if w.address != target]
        return len(self.wallets) != before

    def to_dict(self) -> dict:
        return {
            "base_url": self.base_url,
            "wallets": [wallet.to_dict() for wallet in self.wallets],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        if not isinstance(data, dict):
            raise ValueError("config root must be a JSON object")
        return cls(
            base_url=str(data.get("base_url", DEFAULT_BASE_URL)),
            wallets=[Wallet.from_dict(item) for item in data.get("wallets", [])],
        )


def default_config_path() -> Path:
    return Path.home() / ".config" / "evm-wallet-watch" / "config.json"


def default_state_path() -> Path:
    return Path.home() / ".local" / "state" / "evm-wallet-watch" / "state.json"


def load_config(path: Path) -> Config:
    """Load config from *path*. A missing file yields an empty config."""
    path = Path(path)
    if not path.exists():
        return Config()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read config file {path}: {exc}") from exc
    return Config.from_dict(raw)


def save_config(path: Path, config: Config) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(config.to_dict(), indent=2) + "\n", encoding="utf-8"
    )


def parse_token_spec(spec: str) -> Token:
    """Parse a ``SYMBOL:CONTRACT:DECIMALS`` token specification.

    Decimals may be omitted and default to 18, for example
    ``USDC:0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48:6``.
    """
    parts = spec.split(":")
    if len(parts) not in (2, 3) or not parts[0]:
        raise ValueError(
            f"invalid token spec {spec!r}, expected SYMBOL:CONTRACT[:DECIMALS]"
        )
    symbol, contract = parts[0], parts[1]
    decimals = int(parts[2]) if len(parts) == 3 else 18
    return Token(contract=contract, symbol=symbol, decimals=decimals)
