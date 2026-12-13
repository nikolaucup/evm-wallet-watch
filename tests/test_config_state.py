import tempfile
import unittest
from pathlib import Path

from evm_wallet_watch.config import (
    Config,
    load_config,
    parse_token_spec,
    save_config,
)
from evm_wallet_watch.models import Token, Wallet
from evm_wallet_watch.state import StateStore, WalletBaseline

from tests.fakes import OTHER, USDC_CONTRACT, WALLET


class ConfigTests(unittest.TestCase):
    def test_add_and_remove_wallet(self):
        config = Config()
        self.assertTrue(config.add_wallet(Wallet(address=WALLET, label="main")))
        self.assertIsNotNone(config.find(WALLET))
        self.assertTrue(config.remove_wallet(WALLET))
        self.assertFalse(config.remove_wallet(WALLET))

    def test_add_existing_wallet_merges_tokens(self):
        config = Config()
        config.add_wallet(Wallet(address=WALLET))
        added = config.add_wallet(
            Wallet(
                address=WALLET,
                label="main",
                tokens=(Token(contract=USDC_CONTRACT, symbol="USDC", decimals=6),),
            )
        )
        self.assertFalse(added)
        wallet = config.find(WALLET)
        self.assertEqual(wallet.label, "main")
        self.assertEqual([t.symbol for t in wallet.tokens], ["USDC"])

    def test_config_file_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "config.json"
            config = Config(base_url="https://example.invalid/api")
            config.add_wallet(Wallet(address=WALLET, label="main"))
            save_config(path, config)
            loaded = load_config(path)
            self.assertEqual(loaded.base_url, "https://example.invalid/api")
            self.assertEqual(loaded.wallets, config.wallets)

    def test_missing_config_file_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp) / "nope.json")
            self.assertEqual(config.wallets, [])

    def test_parse_token_spec(self):
        token = parse_token_spec(f"USDC:{USDC_CONTRACT}:6")
        self.assertEqual((token.symbol, token.decimals), ("USDC", 6))
        token = parse_token_spec(f"DAI:{USDC_CONTRACT}")
        self.assertEqual(token.decimals, 18)
        with self.assertRaises(ValueError):
            parse_token_spec("USDC")
        with self.assertRaises(ValueError):
            parse_token_spec(f":{USDC_CONTRACT}:6")


class StateStoreTests(unittest.TestCase):
    def test_save_and_load_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            store = StateStore(path)
            store.load()
            self.assertIsNone(store.get(WALLET))
            store.set(
                WALLET,
                WalletBaseline(
                    native_balance_wei=123,
                    token_balances={"USDC": 456},
                    seen_tx_hashes=["0xaaa"],
                    checked_at="2026-01-01T00:00:00+00:00",
                ),
            )
            store.save()

            reloaded = StateStore(path)
            reloaded.load()
            baseline = reloaded.get(WALLET)
            self.assertEqual(baseline.native_balance_wei, 123)
            self.assertEqual(baseline.token_balances, {"USDC": 456})
            self.assertEqual(baseline.seen_tx_hashes, ["0xaaa"])

    def test_remove_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.json")
            store.set(WALLET, WalletBaseline())
            self.assertTrue(store.remove(WALLET))
            self.assertFalse(store.remove(OTHER))

    def test_remember_deduplicates_and_bounds(self):
        baseline = WalletBaseline(seen_tx_hashes=["0xold"])
        baseline.remember(["0xnew", "0xold"])
        self.assertEqual(baseline.seen_tx_hashes, ["0xnew", "0xold"])
        baseline.remember([f"0x{i:04x}" for i in range(500)])
        self.assertLessEqual(len(baseline.seen_tx_hashes), 200)


if __name__ == "__main__":
    unittest.main()
