# Contributing

Thanks for your interest in evm-wallet-watch. Bug reports, feature
requests, and pull requests are all welcome.

## Getting started

```bash
git clone https://github.com/nikolaucup/evm-wallet-watch.git
cd evm-wallet-watch
PYTHONPATH=src:. python -m unittest discover -s tests -v
```

There are no dependencies to install. The project intentionally uses
only the Python standard library, and contributions should keep it
that way unless there is a strong reason not to.

## Ground rules

- Python 3.10 or newer, with type hints and docstrings on public APIs.
- Tests must not touch the network. Inject a fake transport, as the
  existing tests do through `tests/fakes.py`.
- Every behavior change needs a test. Bug fixes should include a test
  that fails before the fix.
- Exit codes are part of the public interface. Do not change their
  meaning without discussion in an issue first.
- Never commit real wallet addresses you care about, private keys, or
  API tokens. Use the example placeholder addresses in docs and tests.

## Pull requests

1. Fork the repository and create a branch from `main`.
2. Make your change, keeping commits small and focused.
3. Run the full test suite and make sure it passes.
4. Update `CHANGELOG.md` under the Unreleased heading.
5. Open the pull request with a short description of what changed and
   why.

## Reporting bugs

Please include the command you ran, the output you got (with addresses
redacted if you prefer), your Python version, and the Blockscout
instance you were querying.
