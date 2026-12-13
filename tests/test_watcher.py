import tempfile
import unittest
from pathlib import Path

from evm_wallet_watch.blockscout import BlockscoutClient
from evm_wallet_watch.config import Config
from evm_wallet_watch.models import Token, Wallet
from evm_wallet_watch.state import StateStore
from evm_wallet_watch.watcher import check_all, check_wallet

from tests.fakes import OTHER, USDC_CONTRACT, WALLET, FakeTransport, transfer_item


def make_wallet() -> Wallet:
    return Wallet(
        address=WALLET,
        label="main",
        tokens=(Token(contract=USDC_CONTRACT, symbol="USDC", decimals=6),),
    )


class CheckWalletTests(unittest.TestCase):
    def setUp(self):
        self.transport = FakeTransport()
        self.client = BlockscoutClient(transport=self.transport)
        self.wallet = make_wallet()

    def test_first_check_records_baseline_without_alerting(self):
        self.transport.native_balance = 10**18
        self.transport.transfers = [transfer_item("0xold", OTHER, WALLET, 5_000_000)]
        report, baseline = check_wallet(self.client, self.wallet, None)
        self.assertTrue(report.first_check)
        self.assertEqual(report.new_deposits, [])
        self.assertIn("0xold", baseline.seen_tx_hashes)

    def test_new_incoming_transfer_is_a_deposit(self):
        _, baseline = check_wallet(self.client, self.wallet, None)
        self.transport.transfers = [transfer_item("0xnew", OTHER, WALLET, 2_500_000)]
        report, _ = check_wallet(self.client, self.wallet, baseline)
        self.assertEqual(len(report.new_deposits), 1)
        self.assertEqual(report.new_deposits[0].amount, "2.5")
        self.assertTrue(report.has_new_deposit)

    def test_seen_transfer_is_not_reported_twice(self):
        self.transport.transfers = [transfer_item("0xaaa", OTHER, WALLET, 1_000_000)]
        _, baseline = check_wallet(self.client, self.wallet, None)
        report, _ = check_wallet(self.client, self.wallet, baseline)
        self.assertEqual(report.new_deposits, [])
        self.assertFalse(report.has_new_deposit)

    def test_outgoing_transfer_is_not_a_deposit(self):
        _, baseline = check_wallet(self.client, self.wallet, None)
        self.transport.transfers = [transfer_item("0xout", WALLET, OTHER, 9_000_000)]
        report, _ = check_wallet(self.client, self.wallet, baseline)
        self.assertEqual(report.new_deposits, [])
        self.assertFalse(report.has_new_deposit)

    def test_native_balance_increase_counts_as_deposit(self):
        self.transport.native_balance = 10**18
        _, baseline = check_wallet(self.client, self.wallet, None)
        self.transport.native_balance = 2 * 10**18
        report, _ = check_wallet(self.client, self.wallet, baseline)
        self.assertTrue(report.balance_increased)
        self.assertTrue(report.has_new_deposit)

    def test_token_balance_increase_counts_as_deposit(self):
        _, baseline = check_wallet(self.client, self.wallet, None)
        self.transport.token_balances[USDC_CONTRACT] = 10_000_000
        report, _ = check_wallet(self.client, self.wallet, baseline)
        self.assertTrue(report.balance_increased)

    def test_balance_decrease_is_not_a_deposit(self):
        self.transport.native_balance = 2 * 10**18
        _, baseline = check_wallet(self.client, self.wallet, None)
        self.transport.native_balance = 10**18
        report, _ = check_wallet(self.client, self.wallet, baseline)
        self.assertFalse(report.has_new_deposit)


class CheckAllTests(unittest.TestCase):
    def test_check_all_persists_baselines(self):
        transport = FakeTransport()
        client = BlockscoutClient(transport=transport)
        config = Config()
        config.add_wallet(make_wallet())
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.json")
            store.load()
            reports = check_all(client, config, store)
            self.assertEqual(len(reports), 1)
            reloaded = StateStore(Path(tmp) / "state.json")
            reloaded.load()
            self.assertIsNotNone(reloaded.get(WALLET))


if __name__ == "__main__":
    unittest.main()
