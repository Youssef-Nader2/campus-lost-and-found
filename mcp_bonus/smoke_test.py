"""Exercise the local service over HTTP with two synthetic identities."""

import asyncio
import json
import os
from uuid import uuid4

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError


def report(title):
    return {
        "title": title,
        "description": "Synthetic fixture for the local MCP bonus test",
        "kind": "lost",
        "category": "Demo keys",
        "location": "Sample library desk",
        "event_date": "2026-01-12",
    }


def result_data(result):
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return result.structured_content


async def main():
    port = int(os.getenv("MCP_PORT", "18800"))
    endpoint = f"http://127.0.0.1:{port}/mcp"
    upstream = os.getenv("MCP_API_ORIGIN", "http://127.0.0.1:18081")
    users = json.loads(os.environ["MCP_USER_TOKENS"])
    alice = {"Authorization": f"Bearer {users['alice']}"}
    bob = {"Authorization": f"Bearer {users['bob']}"}
    internal = {"Authorization": f"Bearer {os.environ['MCP_API_TOKEN']}"}

    async with httpx2.AsyncClient(timeout=10, trust_env=False) as raw:
        for headers in ({}, {"Authorization": f"Bearer {uuid4().hex}"}, internal):
            response = await raw.post(endpoint, headers=headers)
            assert response.status_code == 401
            assert response.headers["WWW-Authenticate"] == "Bearer"
        response = await raw.post(
            endpoint, headers={**alice, "Origin": "http://invalid.test"}
        )
        assert response.status_code == 403
        response = await raw.post(endpoint, headers={**alice, "Host": "invalid.test"})
        assert response.status_code == 403
        forged = {**alice, "X-Campus-MCP-User": "bob"}
        assert (await raw.get(f"{upstream}/reports", headers=forged)).status_code == 401
        assert (
            await raw.get(f"{upstream}/reports", headers=internal)
        ).status_code == 401
        print("PASS: credentials, Origin/Host checks, and private API authentication")

        async with (
            httpx2.AsyncClient(
                headers=forged, trust_env=False, timeout=10
            ) as alice_http,
            httpx2.AsyncClient(headers=bob, trust_env=False, timeout=10) as bob_http,
            Client(
                streamable_http_client(endpoint, http_client=alice_http)
            ) as alice_mcp,
            Client(streamable_http_client(endpoint, http_client=bob_http)) as bob_mcp,
        ):
            tools = (await alice_mcp.list_tools()).tools
            assert {tool.name for tool in tools} == {
                "search_reports",
                "get_report",
                "create_report",
            }
            print("PASS: exactly three tools discovered over Streamable HTTP")

            marker = f"mcp-{uuid4().hex}"
            created = await asyncio.gather(
                alice_mcp.call_tool("create_report", report(f"{marker} Alice")),
                bob_mcp.call_tool("create_report", report(f"{marker} Bob")),
            )
            alice_report, bob_report = map(result_data, created)
            assert alice_report["id"] != bob_report["id"]
            assert alice_report["status"] == bob_report["status"] == "open"
            print("PASS: both users created separate reports")

            filters = {
                "q": marker,
                "kind": "lost",
                "status": "open",
                "category": " demo KEYS ",
                "limit": 1,
            }
            for client, owned, other in (
                (alice_mcp, alice_report, bob_report),
                (bob_mcp, bob_report, alice_report),
            ):
                page = result_data(await client.call_tool("search_reports", filters))
                assert page == {"items": [owned], "total": 1, "limit": 1, "offset": 0}
                page = result_data(
                    await client.call_tool("search_reports", {**filters, "offset": 1})
                )
                assert page == {"items": [], "total": 1, "limit": 1, "offset": 1}
                lookup = result_data(
                    await client.call_tool("get_report", {"report_id": owned["id"]})
                )
                assert lookup == owned
                denied = await client.call_tool(
                    "get_report", {"report_id": other["id"]}
                )
                missing = await client.call_tool(
                    "get_report", {"report_id": str(uuid4())}
                )
                assert denied.is_error and missing.is_error
                assert denied.content == missing.content
                assert "Report not found" in denied.content[0].text
            print(
                "PASS: filtered search, scoped totals and pagination, and two-way get isolation"
            )

            try:
                invalid = await alice_mcp.call_tool("search_reports", {"limit": 101})
            except MCPError:
                pass
            else:
                assert invalid.is_error
            invalid = await alice_mcp.call_tool(
                "create_report",
                {**report(f"{marker} Invalid"), "event_date": "2026-02-30"},
            )
            assert invalid.is_error
            after_invalid = result_data(
                await alice_mcp.call_tool("search_reports", filters)
            )
            assert after_invalid["total"] == 1
            print("PASS: bad search and create inputs rejected without adding a report")

        alice_service = {**internal, "X-Campus-MCP-User": "alice"}
        for path in ("/", "/docs", "/admin", f"/reports/{bob_report['id']}/photo"):
            response = await raw.get(f"{upstream}{path}", headers=alice_service)
            assert response.status_code == 404
        direct = await raw.get(
            f"{upstream}/reports/{bob_report['id']}", headers=alice_service
        )
        assert direct.status_code == 404
        print("PASS: direct API ownership checks and private listener route isolation")


if __name__ == "__main__":
    asyncio.run(main())
