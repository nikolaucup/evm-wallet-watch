import unittest

from evm_wallet_watch.models import (
    Token,
    Transfer,
    Wallet,
    format_units,
    is_valid_address,
    normalize_address,
)

from tests.fakes import OTHER, USDC_CONTRACT, WALLET


class AddressTests(unittest.TestCase):
    def test_valid_address(self):
        self.assertTrue(is_valid_address(WALLET))
        self.assertTrue(is_valid_address("0x" + "aB" * 20))

    def test_invalid_addresses(self):
        for bad in ["", "0x123", WALLET[2:], "0x" + "g" * 40, WALLET + "00"]:
            self.assertFalse(is_valid_address(bad), bad)

    def test_normalize_lowercases_and_strips(self):
        self.assertEqual(normalize_address("  " + WALLET.upper().replace("X", "x") + " "), WALLET)

    def test_normalize_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            normalize_address("not an address")


class FormatUnitsTests(unittest.TestCase):
    def test_whole_amounts(self):
        self.assertEqual(format_units(10**18, 18), "1")
        self.assertEqual(format_units(0, 18), "0")
        self.assertEqual(format_units(42, 0), "42")

    def test_fractional_amounts(self):
        self.assertEqual(format_units(1_500_000, 6), "1.5")
        self.assertEqual(format_units(1, 6), "0.000001")
        self.assertEqual(format_units(123_456_789, 6), "123.456789")

    def test_negative_amounts(self):
        self.assertEqual(format_units(-1_500_000, 6), "-1.5")


class WalletAndTokenTests(unittest.TestCase):
    def test_wallet_round_trip(self):
        wallet = Wallet(
            address=WALLET,
            label="savings",
            tokens=(Token(contract=USDC_CONTRACT, symbol="USDC", decimals=6),),
        )
        self.assertEqual(Wallet.from_dict(wallet.to_dict()), wallet)

    def test_wallet_rejects_bad_address(self):
        with self.assertRaises(ValueError):
            Wallet(address="0x123")

    def test_token_rejects_negative_decimals(self):
        with self.assertRaises(ValueError):
            Token(contract=USDC_CONTRACT, symbol="USDC", decimals=-1)

    def test_display_name_falls_back_to_address(self):
        self.assertEqual(Wallet(address=WALLET).display_name, WALLET)
        self.assertEqual(Wallet(address=WALLET, label="main").display_name, "main")


class TransferTests(unittest.TestCase):
    def test_incoming_detection_is_case_insensitive(self):
        transfer = Transfer(
            tx_hash="0xabc",
            sender=OTHER,
            recipient=WALLET,
            token_symbol="USDC",
            token_contract=USDC_CONTRACT,
            raw_amount=1_000_000,
            decimals=6,
        )
        self.assertTrue(transfer.is_incoming_to(WALLET.upper().replace("X", "x")))
        self.assertFalse(transfer.is_incoming_to(OTHER))
        self.assertEqual(transfer.amount, "1")


if __name__ == "__main__":
    unittest.main()
