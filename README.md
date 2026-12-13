# evm-wallet-watch

[![CI](https://github.com/nikolaucup/evm-wallet-watch/actions/workflows/ci.yml/badge.svg)](https://github.com/nikolaucup/evm-wallet-watch/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20to%203.12-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen)](pyproject.toml)

Watch EVM wallets for incoming deposits from the command line. Built for
the simple, recurring question: "did the money arrive yet?"

`evm-wallet-watch` polls the public [Blockscout](https://www.blockscout.com/)
API, so it needs no API key, no account, and no third party Python
packages. It remembers a baseline per wallet and only reports deposits
that are genuinely new, which makes it a good fit for cron jobs, shell
scripts, and small automation.

## Features

- Watch any number of EVM wallets, each with a label.
- Track the native coin balance plus any ERC-20 tokens you configure.
- Detect new incoming token transfers by transaction hash.
- Detect balance increases, which also catches native coin deposits.
- Text output for humans, JSON output for scripts.
- Clear exit codes: `0` no deposit, `2` new deposit, `3` API error,
  `1` usage or config error.
- `watch` mode for interval polling, `check` mode for cron.
- Works with any Blockscout instance (Ethereum, Base, Arbitrum, and
  other EVM chains) through one config value.
- Standard library only. If Python 3.10 or newer is installed, it runs.

## Install

From source:

```bash
git clone https://github.com/nikolaucup/evm-wallet-watch.git
cd evm-wallet-watch
pip install .
```

Or run it without installing:

```bash
PYTHONPATH=src python -m evm_wallet_watch --help
```

## Quick start

Add a wallet. The address below is an example placeholder, replace it
with your own. The token spec format is `SYMBOL:CONTRACT:DECIMALS`.

```bash
evm-wallet-watch add 0x1111111111111111111111111111111111111111 \
  --label "main wallet" \
  --token USDC:0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48:6
```

Run the first check. This records a baseline and reports nothing new,
because history should not look like fresh deposits.

```bash
evm-wallet-watch check
# main wallet (0x1111111111111111111111111111111111111111)
#   native balance: 0.0517
#   USDC balance: 158.0002
#   first check, baseline recorded
```

Later checks report only what changed:

```bash
evm-wallet-watch check
# main wallet (0x1111111111111111111111111111111111111111)
#   native balance: 0.0517
#   USDC balance: 208.0002
#   DEPOSIT 50 USDC from 0x2222222222222222222222222222222222222222 tx 0xabc...
echo $?
# 2
```

## Usage

```text
evm-wallet-watch [--config PATH] [--state PATH] [--base-url URL] [--json] COMMAND

Commands:
  add ADDRESS [--label TEXT] [--token SYMBOL:CONTRACT[:DECIMALS]]...
  remove ADDRESS
  list
  check [--limit N]
  watch [--interval SECONDS] [--limit N] [--iterations N]
```

Global options come before the command. For example, JSON output:

```bash
evm-wallet-watch --json check
```

```json
{
  "wallets": [
    {
      "address": "0x1111111111111111111111111111111111111111",
      "label": "main wallet",
      "native_balance": "0.0517",
      "native_balance_wei": "51700000000000000",
      "token_balances": { "USDC": "208000200" },
      "new_deposits": [
        {
          "tx_hash": "0xabc...",
          "from": "0x2222222222222222222222222222222222222222",
          "to": "0x1111111111111111111111111111111111111111",
          "token": "USDC",
          "token_contract": "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",
          "amount": "50",
          "raw_amount": "50000000",
          "timestamp": 1700000000
        }
      ],
      "balance_increased": true,
      "first_check": false
    }
  ],
  "new_deposit": true
}
```

### Exit codes

| Code | Meaning |
| ---- | ------- |
| 0 | Success, no new deposit |
| 1 | Usage or configuration error |
| 2 | Success, at least one new deposit found |
| 3 | Explorer API unreachable or returned an error |

### Cron example

Check every 30 minutes and send a desktop notification on deposit:

```cron
*/30 * * * * evm-wallet-watch check; test $? -eq 2 && notify-send "Wallet deposit received"
```

### Watch mode

```bash
evm-wallet-watch watch --interval 300
```

Checks every 5 minutes until interrupted with Ctrl+C. Add
`--iterations N` to stop after N checks, which is handy in scripts.

## Configuration

Config lives at `~/.config/evm-wallet-watch/config.json` by default and
state at `~/.local/state/evm-wallet-watch/state.json`. Both paths can be
overridden with `--config` and `--state`. See
[examples/config.example.json](examples/config.example.json).

To watch another chain, point `base_url` at that chain's Blockscout
instance, for example `https://base.blockscout.com/api`, or pass
`--base-url` per run.

## How deposit detection works

Each check fetches the native balance, configured token balances, and
the most recent token transfers (20 by default, tune with `--limit`).
Compared with the stored baseline:

1. An incoming transfer with an unseen transaction hash is a deposit.
2. A native or tracked token balance above the baseline is a deposit.
3. Outgoing transfers are never deposits.
4. The first check only records the baseline.

State writes are atomic, so an interrupted run cannot corrupt the
baseline and cause duplicate alerts.

## Architecture

```text
src/evm_wallet_watch/
  models.py      dataclasses: Wallet, Token, Transfer, WalletReport
  blockscout.py  read-only Blockscout API client, injectable transport
  config.py      JSON config load, save, and token spec parsing
  state.py       baseline persistence with atomic writes
  watcher.py     deposit detection logic
  cli.py         argparse CLI, text and JSON output, exit codes
tests/           unittest suite, HTTP fully mocked, no network access
```

The HTTP transport is a plain callable, so tests inject a fake and the
whole suite runs offline in well under a second.

## Development

```bash
git clone https://github.com/nikolaucup/evm-wallet-watch.git
cd evm-wallet-watch
PYTHONPATH=src:. python -m unittest discover -s tests -v
```

No dependencies to install for development either. CI runs the suite on
Python 3.10, 3.11, and 3.12.

## Roadmap

- [ ] Native coin transfer details, not just balance changes
- [ ] Webhook and Telegram notification hooks
- [ ] Multiple chains in one config file
- [ ] Optional Etherscan API support for chains without Blockscout
- [ ] Publish to PyPI

## Contributing

Issues and pull requests are welcome. Please read
[CONTRIBUTING.md](CONTRIBUTING.md) first.

## License

MIT, see [LICENSE](LICENSE).
