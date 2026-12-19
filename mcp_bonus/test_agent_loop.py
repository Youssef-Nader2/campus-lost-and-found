"""Agent loop test with a scripted, OpenAI-compatible fake LLM.

Unit test (always runs): MCP-to-LLM tool schema translation. Live test (runs
when MCP_SERVER_URL and CAMPUS_MCP_TOKEN are
set): the real agent against a running MCP server, with the fake LLM serving
on 127.0.0.1, which proves tools are discovered from the server and chained.

    python -m unittest mcp_bonus.test_agent_loop
    python -m mcp_bonus.test_agent_loop --serve 0.0.0.0:18999   # fake LLM only
"""

import asyncio
import json
import os
import sys
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from uuid import uuid4

from mcp_bonus.agent import LLMConfig, run_agent, tools_for_llm

SEEN_TOOLS: list[list[str]] = []


def scripted_reply(body: dict) -> dict:
    """search -> create (if nothing found) -> answer, driven by tool results."""
    SEEN_TOOLS.append([tool["function"]["name"] for tool in body.get("tools", [])])
    results = [m["content"] for m in body["messages"] if m["role"] == "tool"]
    task = next(m["content"] for m in body["messages"] if m["role"] == "user")
    marker = task.split("marker=")[-1].split()[0] if "marker=" in task else "wallet"

    def call(name, args):
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": f"call_{len(results)}",
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(args)},
                }
            ],
        }

    if not results:
        return call("search_reports", {"q": marker, "kind": "found"})
    if len(results) == 1 and '"total": 0' in results[0]:
        return call(
            "create_report",
            {
                "title": f"Black wallet {marker}",
                "description": "Black leather wallet found near the library entrance.",
                "kind": "found",
                "category": "Wallets",
                "location": "Library entrance",
                "event_date": date.today().isoformat(),
            },
        )
    return {"role": "assistant", "content": f"Done after {len(results)} tool calls."}


class FakeLLM(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        payload = json.dumps(
            {"choices": [{"message": scripted_reply(body)}]}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


def serve(host: str, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), FakeLLM)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class SchemaTest(unittest.TestCase):
    def test_tools_come_from_discovered_list(self):
        tool = SimpleNamespace(
            name="get_report",
            description="Retrieve one report",
            input_schema={
                "type": "object",
                "title": "x",
                "properties": {
                    "report_id": {"type": "string", "format": "uuid"},
                    "title": {"type": "string", "title": "Title"},
                },
                "required": ["report_id", "title"],
            },
        )
        spec = tools_for_llm([tool])[0]["function"]
        self.assertEqual(spec["name"], "get_report")
        self.assertEqual(
            spec["parameters"],
            {
                "type": "object",
                # A field named "title" survives; only schema metadata is dropped.
                "properties": {
                    "report_id": {"type": "string"},
                    "title": {"type": "string"},
                },
                "required": ["report_id", "title"],
            },
        )


@unittest.skipUnless(
    os.getenv("MCP_SERVER_URL") and os.getenv("CAMPUS_MCP_TOKEN"),
    "set MCP_SERVER_URL and CAMPUS_MCP_TOKEN to run against a live MCP server",
)
class LiveLoopTest(unittest.TestCase):
    def test_search_then_create_then_answer(self):
        server = serve("127.0.0.1", 0)
        llm = LLMConfig(
            base_url=f"http://127.0.0.1:{server.server_port}/v1",
            model="fake",
            api_key="fake",
        )
        marker = uuid4().hex[:12]
        try:
            steps = asyncio.run(
                run_agent(
                    f"I found a black wallet marker={marker} today; report it.",
                    os.environ["CAMPUS_MCP_TOKEN"],
                    mcp_url=os.environ["MCP_SERVER_URL"],
                    llm=llm,
                    today=date.today().isoformat(),
                )
            )
        finally:
            server.shutdown()
        kinds = [step.kind for step in steps]
        calls = [step.data["tool"] for step in steps if step.kind == "tool_call"]
        self.assertEqual(steps[0].kind, "discover")
        self.assertEqual(
            set(steps[0].data["tools"]),
            {"search_reports", "get_report", "create_report"},
        )
        self.assertEqual(set(SEEN_TOOLS[0]), set(steps[0].data["tools"]))
        self.assertEqual(calls, ["search_reports", "create_report"])
        self.assertFalse(
            any(s.data.get("is_error") for s in steps if s.kind == "tool_result")
        )
        self.assertEqual(kinds[-1], "answer")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--serve":
        host, port = sys.argv[2].rsplit(":", 1)
        print(f"Fake LLM on http://{host}:{port}/v1 (Ctrl+C to stop)")
        serve(host, int(port))
        threading.Event().wait()
    else:
        unittest.main()
