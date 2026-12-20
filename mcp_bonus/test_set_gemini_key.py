import io
import unittest
from unittest.mock import Mock, patch

from mcp_bonus.deploy import set_gemini_key


class GeminiKeySetupTests(unittest.TestCase):
    def test_masked_paste_accepts_plain_and_dotted_key_values(self):
        plain = "a" * 39
        dotted = "AQ." + "b" * 60
        self.assertEqual(set_gemini_key.normalize(plain), plain)
        self.assertEqual(set_gemini_key.normalize(f' \ufeff "{dotted}"\r\n'), dotted)

    def test_rejects_empty_paste_and_nonkey_clipboard_content(self):
        for raw in ("\r\n", "https://example.test/", "API key: " + "a" * 39):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                set_gemini_key.normalize(raw)

    def test_provider_rejection_leaves_the_existing_secret_alone(self):
        with (
            patch.object(
                set_gemini_key.sys, "stdin", Mock(buffer=io.BytesIO(b"x" * 39))
            ),
            patch.object(
                set_gemini_key, "validate", side_effect=ValueError("HTTP 401")
            ),
            patch.object(set_gemini_key, "install") as install,
            self.assertRaises(SystemExit),
        ):
            set_gemini_key.main()
        install.assert_not_called()
