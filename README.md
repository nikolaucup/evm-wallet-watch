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

## Why

If you get paid in crypto, run a treasury wallet, or wait on a bridge
transfer, the recurring question is simple: did the money arrive yet?
The usual answers are refreshing an explorer tab, trusting a hosted
alert service with your addresses, or wiring up an API key and a
webhook server for what should be a cron job.

`evm-wallet-watch` takes the boring path. It polls a public Blockscout
instance, remembers what it saw last time, and tells you only about
genuinely new deposits. No account, no API key, no server, no third
party packages, and exit codes your scripts can act on.

## Demo

Real output from the CLI, with the explorer responses mocked so the
session is reproducible offline:

```console
$ evm-wallet-watch add 0x1111...1111 --label "treasury" \
    --token USDC:0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48:6
added treasury (0x1111111111111111111111111111111111111111)

$ evm-wallet-watch check
treasury (0x1111111111111111111111111111111111111111)
  native balance: 0.125
  USDC balance: 400
  first check, baseline recorded

$ evm-wallet-watch check   # after a 50 USDC deposit lands
treasury (0x1111111111111111111111111111111111111111)
  native balance: 0.125
  USDC balance: 450
  DEPOSIT 50 USDC from 0x2222222222222222222222222222222222222222 tx 0x9f2c1ab4e5d60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90a1
$ echo $?
2

$ evm-wallet-watch check   # nothing new since
treasury (0x1111111111111111111111111111111111111111)
  native balance: 0.125
  USDC balance: 450
  no new deposits
$ echo $?
0
```

Exit code `2` means a new deposit arrived. That single detail is what
makes the tool composable: cron, systemd, GitHub Actions, and shell
scripts can all react without parsing output.

## Features

| Capability | Details |
| ---------- | ------- |
| Wallets | Watch any number of EVM wallets, each with a label |
| Balances | Native coin plus any ERC-20 tokens you configure |
| Detection | New incoming transfer hashes, plus balance increases that also catch native coin deposits |
| False alarms | First check records a baseline, outgoing transfers never count, state writes are atomic |
| Output | Text for humans, `--json` for scripts, amounts as strings so no precision is lost |
| Exit codes | `0` no deposit, `2` new deposit, `3` API error, `1` usage or config error |
| Modes | `check` once for cron, `watch` for interval polling |
| Chains | Any Blockscout instance: Ethereum, Base, Arbitrum, and other EVM chains |
| Dependencies | None. Python 3.10 or newer standard library only |
| Safety | Read only. No keys, no signing, cannot move funds |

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
#   native balance: 0.125
#   USDC balance: 400
#   first check, baseline recorded
```

Later checks report only what changed:

```bash
evm-wallet-watch check
# main wallet (0x1111111111111111111111111111111111111111)
#   native balance: 0.125
#   USDC balance: 450
#   DEPOSIT 50 USDC from 0x2222222222222222222222222222222222222222 tx 0xabc...
echo $?
# 2
```

## Usage

The full guide, including systemd and GitHub Actions recipes, is in
[docs/USAGE.md](docs/USAGE.md). The short version:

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
      "native_balance": "0.125",
      "native_balance_wei": "125000000000000000",
      "token_balances": { "USDC": "450000000" },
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
[CONTRIBUTING.md](CONTRIBUTING.md) first. Security reports go through
[SECURITY.md](SECURITY.md), not public issues.

## License

MIT, see [LICENSE](LICENSE).
