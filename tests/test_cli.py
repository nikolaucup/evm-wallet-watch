import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from evm_wallet_watch import cli
from evm_wallet_watch.blockscout import BlockscoutClient

from tests.fakes import OTHER, USDC_CONTRACT, WALLET, FakeTransport, transfer_item


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.config_path = root / "config.json"
        self.state_path = root / "state.json"
        self.transport = FakeTransport()

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        args = [
            "--config", str(self.config_path),
            "--state", str(self.state_path),
            *argv,
        ]
        stdout, stderr = io.StringIO(), io.StringIO()
        fake_client = BlockscoutClient(transport=self.transport)
        with patch.object(cli, "BlockscoutClient", return_value=fake_client):
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = cli.main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def add_wallet(self) -> None:
        code, _, _ = self.run_cli(
            "add", WALLET, "--label", "main",
            "--token", f"USDC:{USDC_CONTRACT}:6",
        )
        self.assertEqual(code, cli.EXIT_OK)

    def test_add_list_remove(self):
        self.add_wallet()
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, cli.EXIT_OK)
        self.assertIn(WALLET, out)
        self.assertIn("USDC", out)

        code, out, _ = self.run_cli("remove", WALLET)
        self.assertEqual(code, cli.EXIT_OK)
        code, out, _ = self.run_cli("list")
        self.assertIn("no wallets", out)

    def test_remove_unknown_wallet_is_usage_error(self):
        code, _, _ = self.run_cli("remove", OTHER)
        self.assertEqual(code, cli.EXIT_USAGE)

    def test_add_invalid_address_is_usage_error(self):
        code, _, err = self.run_cli("add", "0x123")
        self.assertEqual(code, cli.EXIT_USAGE)
        self.assertIn("error", err)

    def test_check_without_wallets_is_usage_error(self):
        code, _, _ = self.run_cli("check")
        self.assertEqual(code, cli.EXIT_USAGE)

    def test_check_exit_codes_track_deposits(self):
        self.add_wallet()
        code, out, _ = self.run_cli("check")
        self.assertEqual(code, cli.EXIT_OK)
        self.assertIn("baseline recorded", out)

        code, out, _ = self.run_cli("check")
        self.assertEqual(code, cli.EXIT_OK)
        self.assertIn("no new deposits", out)

        self.transport.transfers = [transfer_item("0xdep", OTHER, WALLET, 3_000_000)]
        code, out, _ = self.run_cli("check")
        self.assertEqual(code, cli.EXIT_DEPOSIT)
        self.assertIn("DEPOSIT 3 USDC", out)

        code, _, _ = self.run_cli("check")
        self.assertEqual(code, cli.EXIT_OK)

    def test_check_json_output(self):
        self.add_wallet()
        self.run_cli("check")
        self.transport.transfers = [transfer_item("0xdep", OTHER, WALLET, 1_500_000)]
        code, out, _ = self.run_cli("--json", "check")
        self.assertEqual(code, cli.EXIT_DEPOSIT)
        payload = json.loads(out)
        self.assertTrue(payload["new_deposit"])
        deposit = payload["wallets"][0]["new_deposits"][0]
        self.assertEqual(deposit["amount"], "1.5")
        self.assertEqual(deposit["tx_hash"], "0xdep")

    def test_api_error_exit_code(self):
        self.add_wallet()

        def broken(url):
            return {"status": "0", "message": "boom", "result": "error"}

        self.transport = broken
        code, _, err = self.run_cli("check")
        self.assertEqual(code, cli.EXIT_API)
        self.assertIn("explorer API error", err)

    def test_watch_runs_bounded_iterations(self):
        self.add_wallet()
        code, out, _ = self.run_cli(
            "watch", "--interval", "0", "--iterations", "2"
        )
        self.assertEqual(code, cli.EXIT_OK)
        self.assertEqual(out.count(WALLET), 2)


if __name__ == "__main__":
    unittest.main()
