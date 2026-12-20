"""Validate a masked operator key from the bonus host before replacing its secret."""

import http.client
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def normalize(raw: str) -> str:
    key = raw.strip().strip("\ufeff").strip()
    if len(key) >= 2 and key[0] in "\"'" and key[-1] == key[0]:
        key = key[1:-1].strip()
    if not key:
        raise ValueError(
            "No key reached the masked prompt. Copy the API key value and paste it again."
        )
    if not 20 <= len(key) <= 1024 or not re.fullmatch(
        r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", key
    ):
        raise ValueError(
            "Paste only the API key value from Google AI Studio. Labels, URLs and internal whitespace are invalid."
        )
    return key


def validate(key: str) -> None:
    connection = http.client.HTTPSConnection(
        "generativelanguage.googleapis.com", timeout=30
    )
    try:
        connection.request(
            "POST",
            "/v1beta/openai/chat/completions",
            json.dumps(
                {
                    "model": "gemini-2.5-flash",
                    "messages": [{"role": "user", "content": "Reply OK."}],
                }
            ),
            {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        with connection.getresponse() as response:
            if response.status != 200:
                reasons = {
                    400: "Check that the key was copied correctly and Gemini API access is enabled.",
                    401: "Google rejected the key. If it is new, wait a minute for activation before retrying.",
                    403: "Check the key's Gemini API restrictions and project permissions.",
                    404: "The deployed Gemini model is unavailable to this key.",
                    429: "The Google project is over its current quota or rate limit.",
                }
                raise ValueError(
                    f"Gemini validation failed (HTTP {response.status}). "
                    + reasons.get(response.status, "Retry when Gemini is available.")
                )
            result = json.loads(response.read(32_768))
            if not isinstance(result, dict) or not result.get("choices"):
                raise ValueError("Gemini returned no completion during validation.")
    except (OSError, http.client.HTTPException, json.JSONDecodeError):
        raise ValueError("Gemini validation could not complete over HTTPS.") from None
    finally:
        connection.close()


def install(key: str, destination: Path) -> None:
    if destination.is_symlink() or not destination.is_file():
        raise ValueError(
            "The existing private agent secret slot could not be verified."
        )
    if destination.parent.stat().st_mode & 0o077:
        raise ValueError("The agent secret directory must be private to its owner.")
    with NamedTemporaryFile(
        mode="w", encoding="ascii", dir=destination.parent, delete=False
    ) as staged:
        path = Path(staged.name)
        try:
            staged.write(key)
            staged.close()
            path.chmod(0o444)
            os.replace(path, destination)
        finally:
            path.unlink(missing_ok=True)


def main() -> None:
    try:
        key = normalize(sys.stdin.buffer.read(4096).decode("utf-8"))
        validate(key)
        install(key, Path(".local-data/mcp-public/llm_api_key"))
    except UnicodeError:
        sys.exit("The masked input did not contain a supported API key.")
    except ValueError as error:
        sys.exit(str(error))
    except OSError:
        sys.exit("Could not update the private agent secret.")
    print("Gemini provider validation passed. The agent secret is ready.")


if __name__ == "__main__":
    main()
