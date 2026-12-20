"""Exercise the synthetic demo through its TLS endpoint."""

import argparse
import asyncio
import json
import ssl
from datetime import date
from pathlib import Path
from uuid import UUID, uuid4

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


def data(result):
    assert not result.is_error and result.structured_content is not None, (
        "MCP tool did not return structured data"
    )
    return result.structured_content


async def verify(
    runtime: Path,
    report_id: UUID | None,
    ca_file: Path | None = None,
    *,
    agent: bool = False,
):
    env = dict(
        line.split("=", 1)
        for line in (runtime / ".env").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    )
    origin = env["MCP_DEMO_PUBLIC_ORIGIN"]
    endpoint = f"{origin}/mcp"
    tokens = json.loads((runtime / "mcp_user_tokens").read_text(encoding="utf-8"))
    # Local profile: trust the generated demo CA. Public profile: the certificate
    # is publicly trusted (Let's Encrypt), unless --ca names a test CA.
    if ca_file is None and env.get("COMPOSE_PROFILES") != "public":
        ca_file = runtime / "ca.crt"
    tls = ssl.create_default_context(cafile=str(ca_file) if ca_file else None)
    settings = {"verify": tls, "timeout": 10, "trust_env": False}
    alice_headers = {"Authorization": f"Bearer {tokens['alice']}"}
    bob_headers = {"Authorization": f"Bearer {tokens['bob']}"}

    async with httpx2.AsyncClient(**settings) as http:
        for headers in ({}, {"Authorization": f"Bearer {uuid4().hex}"}):
            denied = await http.post(endpoint, headers=headers)
            assert (
                denied.status_code == 401
                and denied.headers["WWW-Authenticate"] == "Bearer"
            )
        assert (
            await http.get(f"{origin}/reports", headers=alice_headers)
        ).status_code == 404
        for header in ({"Origin": "https://invalid.test"}, {"Host": "invalid.test"}):
            # Nginx forwards a foreign Host and the adapter answers 403; Caddy
            # never routes a foreign Host to the adapter and sends an empty reply.
            reply = await http.post(endpoint, headers={**alice_headers, **header})
            assert reply.status_code == 403 or (
                "Host" in header and not reply.content
            ), reply.status_code

    async with (
        httpx2.AsyncClient(
            headers={**alice_headers, "Origin": origin}, **settings
        ) as alice_http,
        httpx2.AsyncClient(headers=bob_headers, **settings) as bob_http,
        Client(streamable_http_client(endpoint, http_client=alice_http)) as alice,
        Client(streamable_http_client(endpoint, http_client=bob_http)) as bob,
    ):
        assert {tool.name for tool in (await alice.list_tools()).tools} == {
            "create_report",
            "search_reports",
            "get_report",
        }
        invalid = await alice.call_tool("create_report", {"kind": "invalid"})
        assert invalid.is_error, "MCP accepted an invalid report payload"
        invalid_query = await alice.call_tool("search_reports", {"limit": 0})
        assert invalid_query.is_error, "MCP accepted an invalid search limit"
        if report_id is None:
            title = f"Synthetic HTTPS keys {uuid4()}"
            created = data(
                await alice.call_tool(
                    "create_report",
                    {
                        "title": title,
                        "description": "Synthetic fixture for the Compose HTTPS verification",
                        "kind": "found",
                        "category": "Demo keys",
                        "location": "Synthetic campus desk",
                        "event_date": date.today().isoformat(),
                    },
                )
            )
            report_id = UUID(created["id"])
        args = {"report_id": str(report_id)}
        retrieved = data(await alice.call_tool("get_report", args))
        assert retrieved["id"] == str(report_id) and retrieved["status"] == "open"
        title = retrieved["title"]
        results = data(await alice.call_tool("search_reports", {"q": title}))
        assert any(item["id"] == str(report_id) for item in results["items"])
        assert data(await bob.call_tool("search_reports", {"q": title}))["total"] == 0
        denied = await bob.call_tool("get_report", args)
        assert denied.is_error and "Report not found" in denied.content[0].text
    print(
        "PASS: TLS and Streamable HTTP; missing/invalid token 401; hidden API; invalid inputs rejected"
    )
    print(
        "PASS: owner search and lookup; different identity received no search result and no UUID access"
    )
    print(f"Synthetic report ID: {report_id}")
    if agent:
        async with httpx2.AsyncClient(**settings) as http:
            reply = await http.post(
                f"{origin}/agent/api/run",
                headers=alice_headers,
                json={
                    "task": f"Search for the exact report title {title!r}, then use "
                    "get_report with the resulting UUID. Only read this report."
                },
                timeout=120,
            )
        if reply.status_code != 200:
            raise RuntimeError(f"Agent request failed (HTTP {reply.status_code})")
        steps = reply.json()["steps"]
        discovered = next(
            (step["data"]["tools"] for step in steps if step["kind"] == "discover"), []
        )
        assert set(discovered) == {"create_report", "search_reports", "get_report"}
        successful = [
            step["data"]
            for step in steps
            if step["kind"] == "tool_result" and not step["data"]["is_error"]
        ]
        search_index = next(
            (
                index
                for index, result in enumerate(successful)
                if result["tool"] == "search_reports"
                and str(report_id) in result["output"]
            ),
            None,
        )
        assert search_index is not None, "Agent search did not return the report"
        assert any(
            result["tool"] == "get_report" and str(report_id) in result["output"]
            for result in successful[search_index + 1 :]
        ), "Agent did not retrieve the searched report"
        print(
            "PASS: agent discovered three tools, searched and retrieved the same report"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime_dir", type=Path)
    parser.add_argument(
        "--report-id",
        type=UUID,
        help="Check an existing synthetic report after restart",
    )
    parser.add_argument("--ca", type=Path, help="Extra CA file to trust (rehearsal)")
    parser.add_argument(
        "--agent",
        action="store_true",
        help="Verify the live agent using its configured model",
    )
    args = parser.parse_args()
    asyncio.run(verify(args.runtime_dir, args.report_id, args.ca, agent=args.agent))
