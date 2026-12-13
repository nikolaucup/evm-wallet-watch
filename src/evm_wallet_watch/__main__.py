"""Allow running the CLI as ``python -m evm_wallet_watch``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
