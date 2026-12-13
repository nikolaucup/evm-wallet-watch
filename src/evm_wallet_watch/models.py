"""Data models for evm-wallet-watch.

Everything here is a plain dataclass with no I/O, so the models can be
constructed freely in tests and serialized to JSON for CLI output.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")


def is_valid_address(address: str) -> bool:
    """Return True when *address* looks like an EVM address.

    This is a format check only. It does not verify the EIP-55 checksum,
    because explorers accept both checksummed and lowercase addresses.
    """
    return bool(ADDRESS_RE.match(address.strip()))


def normalize_address(address: str) -> str:
    """Return the lowercase form of *address*, raising on bad input."""
    candidate = address.strip()
    if not is_valid_address(candidate):
        raise ValueError(f"not a valid EVM address: {address!r}")
    return candidate.lower()


@dataclass(frozen=True)
class Token:
    """An ERC-20 token to track alongside the native balance."""

    contract: str
    symbol: str
    decimals: int = 18

    def __post_init__(self) -> None:
        object.__setattr__(self, "contract", normalize_address(self.contract))
        if self.decimals < 0:
            raise ValueError("decimals must not be negative")

    def format_amount(self, raw: int) -> str:
        """Format a raw integer amount using this token's decimals."""
        return format_units(raw, self.decimals)

    def to_dict(self) -> dict:
        return {
            "contract": self.contract,
            "symbol": self.symbol,
            "decimals": self.decimals,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Token":
        return cls(
            contract=data["contract"],
            symbol=data["symbol"],
            decimals=int(data.get("decimals", 18)),
        )


@dataclass(frozen=True)
class Wallet:
    """A wallet under watch, with an optional label and token list."""

    address: str
    label: str = ""
    tokens: tuple[Token, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "address", normalize_address(self.address))

    @property
    def display_name(self) -> str:
        return self.label or self.address

    def to_dict(self) -> dict:
        return {
            "address": self.address,
            "label": self.label,
            "tokens": [token.to_dict() for token in self.tokens],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Wallet":
        return cls(
            address=data["address"],
            label=data.get("label", ""),
            tokens=tuple(Token.from_dict(t) for t in data.get("tokens", [])),
        )


@dataclass(frozen=True)
class Transfer:
    """One token transfer reported by the explorer."""

    tx_hash: str
    sender: str
    recipient: str
    token_symbol: str
    token_contract: str
    raw_amount: int
    decimals: int
    timestamp: int = 0

    @property
    def amount(self) -> str:
        return format_units(self.raw_amount, self.decimals)

    def is_incoming_to(self, address: str) -> bool:
        return self.recipient.lower() == address.lower()

    def to_dict(self) -> dict:
        return {
            "tx_hash": self.tx_hash,
            "from": self.sender,
            "to": self.recipient,
            "token": self.token_symbol,
            "token_contract": self.token_contract,
            "amount": self.amount,
            "raw_amount": str(self.raw_amount),
            "timestamp": self.timestamp,
        }


@dataclass
class WalletReport:
    """The result of checking one wallet against its baseline."""

    wallet: Wallet
    native_balance_wei: int
    token_balances: dict[str, int] = field(default_factory=dict)
    new_deposits: list[Transfer] = field(default_factory=list)
    balance_increased: bool = False
    first_check: bool = False

    @property
    def has_new_deposit(self) -> bool:
        return bool(self.new_deposits) or self.balance_increased

    def to_dict(self) -> dict:
        return {
            "address": self.wallet.address,
            "label": self.wallet.label,
            "native_balance": format_units(self.native_balance_wei, 18),
            "native_balance_wei": str(self.native_balance_wei),
            "token_balances": {
                symbol: str(raw) for symbol, raw in self.token_balances.items()
            },
            "new_deposits": [t.to_dict() for t in self.new_deposits],
            "balance_increased": self.balance_increased,
            "first_check": self.first_check,
        }


def format_units(raw: int, decimals: int) -> str:
    """Format a raw integer amount as a decimal string.

    >>> format_units(1500000, 6)
    '1.5'
    >>> format_units(10**18, 18)
    '1'
    >>> format_units(0, 18)
    '0'
    """
    if decimals == 0:
        return str(raw)
    sign = "-" if raw < 0 else ""
    digits = str(abs(raw)).rjust(decimals + 1, "0")
    whole, fraction = digits[:-decimals], digits[-decimals:]
    fraction = fraction.rstrip("0")
    if fraction:
        return f"{sign}{whole}.{fraction}"
    return f"{sign}{whole}"
