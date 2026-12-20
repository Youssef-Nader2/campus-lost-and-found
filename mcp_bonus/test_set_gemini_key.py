import io
import unittest
from unittest.mock import Mock, patch

from mcp_bonus.deploy import set_gemini_key


class GeminiKeySetupTests(unittest.TestCase):
    def test_model_discovery_skips_unavailable_model_and_verifies_tool_turns(self):
        def entry(name):
            return {
                "name": f"models/{name}",
                "supportedGenerationMethods": ["generateContent"],
            }

        responses = [
            (
                200,
                {"models": [entry("gemini-3.5-flash-lite")], "nextPageToken": "next"},
            ),
            (200, {"models": [entry("gemini-2.5-flash-lite")]}),
            (404, {}),
            (
                200,
                {
                    "choices": [
                        {
                            "message": {
                                "tool_calls": [
                                    {
                                        "id": "probe_1",
                                        "function": {
                                            "name": "campus_bonus_probe",
                                            "arguments": '{"code":"campus"}',
                                        },
                                    }
                                ]
                            }
                        }
                    ]
                },
            ),
            (200, {"choices": [{"message": {"content": "campus_verified"}}]}),
        ]
        with patch.object(set_gemini_key, "request", side_effect=responses) as request:
            self.assertEqual(
                set_gemini_key.validate("synthetic"), "gemini-2.5-flash-lite"
            )
        requests = request.call_args_list
        self.assertIn("pageToken=next", requests[1].args[1])
        self.assertEqual(requests[2].args[3]["model"], "gemini-3.5-flash-lite")
        self.assertEqual(requests[4].args[3]["messages"][-1]["tool_call_id"], "probe_1")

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
