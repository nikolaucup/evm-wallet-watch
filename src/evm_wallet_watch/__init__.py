"""evm-wallet-watch: watch EVM wallets for incoming deposits.

The package is split into small, testable layers:

- ``models``: plain dataclasses for wallets, transfers, and check results.
- ``blockscout``: a thin client for the public Blockscout API.
- ``state``: baseline persistence so only new deposits are reported.
- ``config``: JSON configuration file handling.
- ``watcher``: the core check logic that ties the layers together.
- ``cli``: the command line interface.
"""

__version__ = "0.1.0"

__all__ = ["__version__"]
