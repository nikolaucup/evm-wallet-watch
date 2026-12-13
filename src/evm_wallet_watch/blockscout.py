"""A minimal client for the public Blockscout API.

Blockscout instances expose an Etherscan compatible API that needs no
API key for light use. This client only reads: native balances, ERC-20
balances, and recent token transfers.

The HTTP transport is injectable. Production code uses ``urllib`` from
the standard library, tests pass a fake transport, so the test suite
never touches the network.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Callable, Optional

from .models import Transfer, normalize_address

DEFAULT_BASE_URL = "https://eth.blockscout.com/api"
USER_AGENT = "evm-wallet-watch/0.1.0"

# A transport takes a URL and returns the decoded JSON payload.
Transport = Callable[[str], dict]


class BlockscoutError(RuntimeError):
    """Raised when the explorer API returns an error or bad payload."""


def urllib_transport(url: str, timeout: float = 20.0) -> dict:
    """Fetch *url* with urllib and decode the JSON body."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except OSError as exc:
        raise BlockscoutError(f"request failed: {exc}") from exc
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise BlockscoutError(f"invalid JSON from explorer: {exc}") from exc


class BlockscoutClient:
    """Read-only Blockscout API client."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        transport: Optional[Transport] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._transport = transport or urllib_transport

    def _get(self, params: dict) -> object:
        query = urllib.parse.urlencode(params)
        payload = self._transport(f"{self.base_url}?{query}")
        if not isinstance(payload, dict):
            raise BlockscoutError("unexpected payload: not an object")
        status = str(payload.get("status", ""))
        message = str(payload.get("message", ""))
        result = payload.get("result")
        # Blockscout mirrors Etherscan: status "1" means OK. A status of
        # "0" with an empty list means "no transactions found", which is
        # a valid empty answer rather than an error.
        if status == "0" and result not in ([], "", None):
            raise BlockscoutError(f"explorer error: {message or result}")
        if status == "0" and "no transactions" not in message.lower() and result is None:
            raise BlockscoutError(f"explorer error: {message}")
        return result

    def native_balance(self, address: str) -> int:
        """Return the native coin balance of *address* in wei."""
        result = self._get(
            {
                "module": "account",
                "action": "balance",
                "address": normalize_address(address),
            }
        )
        return _to_int(result, "native balance")

    def token_balance(self, address: str, contract: str) -> int:
        """Return the raw ERC-20 balance of *address* for *contract*."""
        result = self._get(
            {
                "module": "account",
                "action": "tokenbalance",
                "contractaddress": normalize_address(contract),
                "address": normalize_address(address),
            }
        )
        return _to_int(result, "token balance")

    def token_transfers(self, address: str, limit: int = 20) -> list[Transfer]:
        """Return the most recent ERC-20 transfers touching *address*.

        The list is newest first, matching the explorer response order.
        """
        result = self._get(
            {
                "module": "account",
                "action": "tokentx",
                "address": normalize_address(address),
                "sort": "desc",
                "page": 1,
                "offset": limit,
            }
        )
        if result in (None, "", []):
            return []
        if not isinstance(result, list):
            raise BlockscoutError("unexpected payload: transfers not a list")
        return [self._parse_transfer(item) for item in result]

    @staticmethod
    def _parse_transfer(item: dict) -> Transfer:
        try:
            return Transfer(
                tx_hash=str(item["hash"]),
                sender=str(item.get("from", "")).lower(),
                recipient=str(item.get("to", "")).lower(),
                token_symbol=str(item.get("tokenSymbol", "?")),
                token_contract=str(item.get("contractAddress", "")).lower(),
                raw_amount=int(item.get("value", 0)),
                decimals=int(item.get("tokenDecimal", 18) or 18),
                timestamp=int(item.get("timeStamp", 0) or 0),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise BlockscoutError(f"cannot parse transfer: {exc}") from exc


def _to_int(value: object, what: str) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError) as exc:
        raise BlockscoutError(f"invalid {what}: {value!r}") from exc
