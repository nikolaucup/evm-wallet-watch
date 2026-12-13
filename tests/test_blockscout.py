import unittest

from evm_wallet_watch.blockscout import BlockscoutClient, BlockscoutError

from tests.fakes import OTHER, USDC_CONTRACT, WALLET, FakeTransport, transfer_item


class BlockscoutClientTests(unittest.TestCase):
    def setUp(self):
        self.transport = FakeTransport()
        self.client = BlockscoutClient(transport=self.transport)

    def test_native_balance(self):
        self.transport.native_balance = 5 * 10**17
        self.assertEqual(self.client.native_balance(WALLET), 5 * 10**17)
        self.assertEqual(self.transport.requests[0]["action"], "balance")

    def test_token_balance(self):
        self.transport.token_balances[USDC_CONTRACT] = 158_000_200
        self.assertEqual(
            self.client.token_balance(WALLET, USDC_CONTRACT), 158_000_200
        )

    def test_token_transfers_parsed(self):
        self.transport.transfers = [
            transfer_item("0xaaa", OTHER, WALLET, 2_500_000),
            transfer_item("0xbbb", WALLET, OTHER, 1_000_000),
        ]
        transfers = self.client.token_transfers(WALLET)
        self.assertEqual(len(transfers), 2)
        self.assertEqual(transfers[0].tx_hash, "0xaaa")
        self.assertEqual(transfers[0].amount, "2.5")
        self.assertTrue(transfers[0].is_incoming_to(WALLET))
        self.assertFalse(transfers[1].is_incoming_to(WALLET))

    def test_empty_transfers_is_not_an_error(self):
        self.assertEqual(self.client.token_transfers(WALLET), [])

    def test_explorer_error_raises(self):
        def broken(url):
            return {"status": "0", "message": "Invalid address", "result": "error"}

        client = BlockscoutClient(transport=broken)
        with self.assertRaises(BlockscoutError):
            client.native_balance(WALLET)

    def test_bad_balance_payload_raises(self):
        def broken(url):
            return {"status": "1", "message": "OK", "result": "not a number"}

        client = BlockscoutClient(transport=broken)
        with self.assertRaises(BlockscoutError):
            client.native_balance(WALLET)

    def test_custom_base_url_is_used(self):
        seen = []

        def transport(url):
            seen.append(url)
            return {"status": "1", "message": "OK", "result": "0"}

        client = BlockscoutClient(
            base_url="https://base.blockscout.com/api/", transport=transport
        )
        client.native_balance(WALLET)
        self.assertTrue(seen[0].startswith("https://base.blockscout.com/api?"))


if __name__ == "__main__":
    unittest.main()
