import tempfile
import unittest
from pathlib import Path

from mcp_bonus.deploy.prepare import rehost


class RehostTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.env = self.root / ".env"
        self.initial = (
            f"MCP_DEMO_RUNTIME_DIR='{self.root.as_posix()}'\n"
            "MCP_DEMO_HTTPS_PORT=443\nCOMPOSE_PROFILES=public\nMCP_TLS=acme\n"
            "MCP_PUBLIC_HOST=old.example\nMCP_DEMO_PUBLIC_ORIGIN=https://old.example\n"
            "LLM_MODEL=keep-existing\n"
        )
        self.env.write_text(self.initial)
        self.secret = self.root / "mcp_user_tokens"
        for name in (
            "mcp_bootstrap_password",
            "mcp_migrator_password",
            "mcp_runtime_password",
            "mcp_api_token",
            "mcp_user_tokens",
        ):
            (self.root / name).write_bytes(b"synthetic")

    def test_rehost_preserves_secrets_and_unrelated_settings(self):
        rehost(self.root, "new.example")
        self.assertEqual(
            self.env.read_text(), self.initial.replace("old.example", "new.example")
        )
        self.assertEqual(self.secret.read_bytes(), b"synthetic")

    def test_missing_secret_does_not_modify_existing_configuration(self):
        self.secret.unlink()
        with self.assertRaises(ValueError):
            rehost(self.root, "new.example")
        self.assertEqual(self.env.read_text(), self.initial)

    def test_refuses_local_tls_or_ip_identity(self):
        with self.assertRaises(ValueError):
            rehost(self.root, "192.0.2.2")
        self.env.write_text(self.initial.replace("MCP_TLS=acme", "MCP_TLS=internal"))
        with self.assertRaises(ValueError):
            rehost(self.root, "new.example")
