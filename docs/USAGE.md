# Usage guide

This guide covers every command and option in `evm-wallet-watch`, plus
recipes for cron, systemd, and GitHub Actions. For a five minute tour,
start with the [README](../README.md).

## Global options

Global options come before the command:

```text
evm-wallet-watch [--config PATH] [--state PATH] [--base-url URL] [--json] COMMAND
```

| Option | Default | Purpose |
| ------ | ------- | ------- |
| `--config PATH` | `~/.config/evm-wallet-watch/config.json` | Where the watch list lives |
| `--state PATH` | `~/.local/state/evm-wallet-watch/state.json` | Where baselines live |
| `--base-url URL` | from config, else `https://eth.blockscout.com/api` | Blockscout instance to query |
| `--json` | off | Machine readable output for scripts |
| `--version` | | Print the version and exit |

Keeping config and state in separate files means you can commit or
share a config without leaking your alert history, and you can reset
alerts by deleting only the state file.

## Commands

### add

```bash
evm-wallet-watch add ADDRESS [--label TEXT] [--token SYMBOL:CONTRACT[:DECIMALS]]...
```

Adds a wallet, or updates it if the address is already watched.
`--token` may be repeated. Decimals default to 18 when omitted, which
is right for most ERC-20 tokens but wrong for USDC and USDT, so pass
`:6` for those.

```bash
evm-wallet-watch add 0x1111111111111111111111111111111111111111 \
  --label "treasury" \
  --token USDC:0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48:6 \
  --token DAI:0x6b175474e89094c44da98b954eedeac495271d0f:18
```

Addresses are validated as `0x` plus 40 hex characters and stored
lowercase, so checksummed addresses are fine.

### list

```bash
evm-wallet-watch list
evm-wallet-watch --json list
```

Prints every watched wallet with its label and tracked tokens. The
JSON form prints the full config document, which is handy for backups.

### remove

```bash
evm-wallet-watch remove ADDRESS
```

Removes the wallet and its baseline. Exits with code `1` when the
address was not being watched, so scripts can tell the difference.

### check

```bash
evm-wallet-watch check [--limit N]
```

Checks every wallet once. `--limit` controls how many recent token
transfers are scanned per wallet (default 20). Raise it if a wallet
receives many transfers between checks, lower it to save API calls.

The first check for a wallet only records a baseline. After that, a
check reports a deposit when it sees an incoming transfer hash it has
never seen, or a native or tracked token balance above the baseline.
Outgoing transfers never count.

### watch

```bash
evm-wallet-watch watch [--interval SECONDS] [--limit N] [--iterations N]
```

Runs `check` repeatedly. The default interval is 300 seconds.
`--iterations N` stops after N checks, which makes `watch` usable in
CI smoke tests and one shot containers. Ctrl+C stops cleanly and the
exit code still reflects whether any deposit was seen.

## Exit codes

| Code | Meaning |
| ---- | ------- |
| 0 | Success, no new deposit |
| 1 | Usage or configuration error |
| 2 | Success, at least one new deposit found |
| 3 | Explorer API unreachable or returned an error |

In `watch` mode the exit code is the most important outcome seen
across all iterations: a deposit (`2`) wins over an API error (`3`),
which wins over a clean run (`0`).

## JSON output

`--json check` prints one object with a `wallets` array and a
top level `new_deposit` boolean. Each wallet entry carries the
address, label, native balance in both human and wei form, raw token
balances keyed by symbol, the list of new deposits with transaction
hash, sender, token, and amount, plus `balance_increased` and
`first_check` flags. Amounts are strings so no precision is lost.

```bash
evm-wallet-watch --json check | jq '.wallets[] | select(.new_deposits | length > 0)'
```

## Watching other chains

Any chain with a Blockscout instance works. Set `base_url` in the
config file or pass `--base-url` per run:

```bash
evm-wallet-watch --base-url https://base.blockscout.com/api check
evm-wallet-watch --base-url https://arbiscan.io/api check
```

Note that token contracts differ per chain, so keep one config file
per chain and select it with `--config`:

```bash
evm-wallet-watch --config ~/.config/evm-wallet-watch/base.json check
```

## Recipes

### Cron with a desktop notification

```cron
*/30 * * * * evm-wallet-watch check; test $? -eq 2 && notify-send "Wallet deposit received"
```

### Cron with a log file

```cron
*/15 * * * * evm-wallet-watch --json check >> ~/wallet-watch.log 2>&1
```

### systemd service and timer

```ini
# ~/.config/systemd/user/evm-wallet-watch.service
[Unit]
Description=Check EVM wallets for new deposits

[Service]
Type=oneshot
ExecStart=%h/.local/bin/evm-wallet-watch check
```

```ini
# ~/.config/systemd/user/evm-wallet-watch.timer
[Unit]
Description=Run the wallet check every 30 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=30min

[Install]
WantedBy=timers.target
```

Enable it with `systemctl --user enable --now evm-wallet-watch.timer`.
A deposit shows up as exit code 2 in `journalctl --user -u
evm-wallet-watch`, and `OnFailure=` can hook a notification unit.

### GitHub Actions

Run the check on a schedule and fail the workflow when a deposit
arrives, which sends the usual workflow failure email. Cache the state
file between runs so baselines survive.

```yaml
name: wallet-watch
on:
  schedule:
    - cron: "*/30 * * * *"
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install .
      - uses: actions/cache@v4
        with:
          path: state.json
          key: wallet-watch-state
      - run: evm-wallet-watch --config examples/config.example.json --state state.json check
```

Replace the example config with your own committed config, or write it
from a repository secret in an earlier step.

## Troubleshooting

- **Exit code 3 on every run.** The Blockscout instance is down or the
  base URL is wrong. Open the base URL in a browser, it should answer
  with JSON. Public instances rate limit heavy use, so avoid intervals
  under a minute.
- **A deposit was missed.** If more transfers arrived between checks
  than `--limit` scans, older ones fall out of the window. The balance
  increase check still fires, so you get an alert, just without the
  transfer details. Raise `--limit` or check more often.
- **Alerts repeat after a crash.** They should not: state writes are
  atomic. If you restored an old state file from backup, expect one
  round of repeated alerts while baselines catch up.
- **Wrong token amounts.** Check the decimals in your token spec.
  USDC and USDT use 6, most other tokens use 18.
