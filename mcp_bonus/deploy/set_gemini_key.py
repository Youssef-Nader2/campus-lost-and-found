"""Validate a masked operator key from the bonus host before replacing its secret."""

import http.client
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode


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


def request(method: str, path: str, headers: dict, body: dict | None = None):
    connection = http.client.HTTPSConnection(
        "generativelanguage.googleapis.com", timeout=30
    )
    try:
        connection.request(method, path, json.dumps(body) if body else None, headers)
        with connection.getresponse() as response:
            return response.status, (
                json.loads(response.read(1_048_576)) if response.status == 200 else {}
            )
    except (OSError, http.client.HTTPException, json.JSONDecodeError):
        raise ValueError("Gemini validation could not complete over HTTPS.") from None
    finally:
        connection.close()


def provider_error(operation: str, status: int) -> ValueError:
    reasons = {
        400: "Check that the key was copied correctly and Gemini API access is enabled.",
        401: "Google rejected the key. New keys may need a minute to activate.",
        403: "Check the key's Gemini API restrictions and project permissions.",
        429: "The Google project is over its current quota or rate limit.",
    }
    return ValueError(
        f"{operation} failed (HTTP {status}). "
        + reasons.get(status, "Retry when Gemini is available.")
    )


def validate(key: str) -> str:
    candidates = {}
    parameters = {"pageSize": 100}
    for _ in range(20):
        status, page = request(
            "GET", "/v1beta/models?" + urlencode(parameters), {"x-goog-api-key": key}
        )
        if status != 200:
            raise provider_error("Gemini model discovery", status)
        for entry in page.get("models", []):
            match = re.fullmatch(
                r"models/(gemini-(\d+)\.(\d+)-flash(-lite)?)", entry.get("name", "")
            )
            if match and "generateContent" in entry.get(
                "supportedGenerationMethods", []
            ):
                candidates[match[1]] = (bool(match[4]), int(match[2]), int(match[3]))
        if not page.get("nextPageToken"):
            break
        parameters["pageToken"] = page["nextPageToken"]
    if not candidates:
        raise ValueError(
            "The Gemini Models API listed no supported stable Flash or Flash-Lite model for this key."
        )

    probe = "campus_bonus_probe"
    attempted = []
    for model in sorted(candidates, key=candidates.get, reverse=True)[:6]:
        endpoint = "/v1beta/openai/chat/completions"
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        body = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": f"Call {probe} with code set to campus once. After reading the result, reply with its verification word.",
                }
            ],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": probe,
                        "description": "Check whether function calling works.",
                        "parameters": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                }
            ],
            "tool_choice": "auto",
            "temperature": 0,
        }
        status, response = request("POST", endpoint, headers, body)
        if status in {401, 403}:
            raise provider_error("Gemini function validation", status)
        if status == 200:
            for choice in response.get("choices", []):
                for call in choice.get("message", {}).get("tool_calls") or []:
                    function = call.get("function", {})
                    if (
                        function.get("name") == probe
                        and function.get("arguments")
                        and call.get("id")
                    ):
                        try:
                            arguments = json.loads(function["arguments"])
                        except (TypeError, json.JSONDecodeError):
                            continue
                        if arguments == {"code": "campus"}:
                            message = choice["message"]
                            followup = {
                                **body,
                                "messages": [
                                    *body["messages"],
                                    {
                                        "role": "assistant",
                                        "content": message.get("content") or "",
                                        "tool_calls": message["tool_calls"],
                                    },
                                    {
                                        "role": "tool",
                                        "tool_call_id": call["id"],
                                        "content": "Verification word: campus_verified.",
                                    },
                                ],
                            }
                            next_status, answer = request(
                                "POST", endpoint, headers, followup
                            )
                            if next_status == 200 and any(
                                item.get("message", {}).get("content")
                                and "campus_verified"
                                in item["message"]["content"].lower()
                                for item in answer.get("choices", [])
                            ):
                                return model
                            attempted.append(
                                f"{model}: tool-result turn HTTP {next_status}"
                            )
        attempted.append(
            f"{model}: HTTP {status}"
            + (" without the expected function call" if status == 200 else "")
        )
    raise ValueError(
        "No model passed Gemini function validation. " + "; ".join(attempted)
    )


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
        model = validate(key)
        directory = Path(".local-data/mcp-public")
        environment = directory / ".env"
        if environment.is_symlink() or not environment.is_file():
            raise ValueError(
                "The existing bonus runtime configuration could not be verified."
            )
        lines = environment.read_text(encoding="utf-8").splitlines()
        settings = [line for line in lines if not line.startswith("LLM_MODEL=")]
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, delete=False
        ) as staged:
            path = Path(staged.name)
            try:
                staged.write("\n".join([*settings, f"LLM_MODEL={model}"]) + "\n")
                staged.close()
                install(key, directory / "llm_api_key")
                os.replace(path, environment)
            finally:
                path.unlink(missing_ok=True)
    except UnicodeError:
        sys.exit("The masked input did not contain a supported API key.")
    except ValueError as error:
        sys.exit(str(error))
    except OSError:
        sys.exit("Could not update the private agent secret.")
    print(f"Gemini Models API and live function call passed. Selected model: {model}")


if __name__ == "__main__":
    main()
