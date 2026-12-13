"""Shared test doubles. No test in this suite touches the network."""

from __future__ import annotations

import urllib.parse

WALLET = "0x1111111111111111111111111111111111111111"
OTHER = "0x2222222222222222222222222222222222222222"
USDC_CONTRACT = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"


def transfer_item(
    tx_hash: str,
    sender: str,
    recipient: str,
    value: int,
    symbol: str = "USDC",
    decimals: int = 6,
) -> dict:
    """Build one raw Blockscout tokentx result item."""
    return {
        "hash": tx_hash,
        "from": sender,
        "to": recipient,
        "value": str(value),
        "tokenSymbol": symbol,
        "tokenDecimal": str(decimals),
        "contractAddress": USDC_CONTRACT,
        "timeStamp": "1700000000",
    }


class FakeTransport:
    """Answers Blockscout API calls from in-memory data.

    Tests mutate ``native_balance``, ``token_balances``, and
    ``transfers`` between checks to simulate deposits arriving.
    """

    def __init__(self) -> None:
        self.native_balance = 0
        self.token_balances: dict[str, int] = {}
        self.transfers: list[dict] = []
        self.requests: list[dict] = []

    def __call__(self, url: str) -> dict:
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        params = {key: values[0] for key, values in query.items()}
        self.requests.append(params)
        action = params.get("action")
        if action == "balance":
            return {"status": "1", "message": "OK", "result": str(self.native_balance)}
        if action == "tokenbalance":
            contract = params.get("contractaddress", "").lower()
            return {
                "status": "1",
                "message": "OK",
                "result": str(self.token_balances.get(contract, 0)),
            }
        if action == "tokentx":
            if not self.transfers:
                return {
                    "status": "0",
                    "message": "No transactions found",
                    "result": [],
                }
            return {"status": "1", "message": "OK", "result": list(self.transfers)}
        return {"status": "0", "message": f"unknown action {action}", "result": None}
