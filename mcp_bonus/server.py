"""Local Streamable HTTP adapter to the private Campus Lost & Found API."""

import json
import logging
import os
import re
import argparse
from contextvars import ContextVar
from datetime import date, datetime
from ipaddress import IPv4Address
from pathlib import Path
from secrets import compare_digest
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

import httpx2
import uvicorn
from mcp.server import MCPServer
from mcp.server.context import CallNext, HandlerResult, ServerRequestContext
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field, ValidationError
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

audit = logging.getLogger("campus.mcp.audit")
TOOL_NAMES = frozenset({"search_reports", "get_report", "create_report"})
TOKEN = re.compile(r"[A-Za-z0-9_-]{32,128}")
USER_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
Kind = Literal["lost", "found"]
Status = Literal["open", "resolved"]
principal: ContextVar[str] = ContextVar("mcp_principal")


class Report(BaseModel):
    id: UUID
    title: str
    description: str
    kind: Kind
    category: str
    location: str
    event_date: date
    status: Status
    created_at: datetime


class ReportPage(BaseModel):
    items: list[Report]
    total: int
    limit: int
    offset: int


def configured_users(api_token: str, *, demo: bool = False) -> dict[str, str]:
    raw = (
        Path("/run/secrets/mcp_user_tokens").read_text(encoding="utf-8")
        if demo
        else os.getenv("MCP_USER_TOKENS", "")
    )
    try:
        users = json.loads(raw)
    except ValueError:
        users = None
    if (
        not isinstance(users, dict)
        or not users
        or any(
            not USER_ID.fullmatch(user)
            or not isinstance(token, str)
            or not TOKEN.fullmatch(token)
            for user, token in users.items()
        )
    ):
        raise ValueError(
            "Set MCP_USER_TOKENS to a JSON object of user IDs and generated tokens"
        )
    tokens = set(users.values())
    if len(tokens) != len(users) or api_token in tokens:
        raise ValueError("User tokens and the internal API token must be distinct")
    return users


def authenticated_user(headers: Headers, users: dict[str, str]) -> str | None:
    values = headers.getlist("authorization")
    if len(values) != 1:
        return None
    scheme, _, supplied = values[0].partition(" ")
    if scheme.lower() != "bearer" or not TOKEN.fullmatch(supplied):
        return None
    match = None
    for user, token in users.items():
        if compare_digest(supplied, token):
            match = user
    return match


async def audit_tool_call(
    ctx: ServerRequestContext, call_next: CallNext
) -> HandlerResult:
    if ctx.method != "tools/call":
        return await call_next(ctx)

    name = (ctx.params or {}).get("name")
    tool = name if isinstance(name, str) and name in TOOL_NAMES else "unknown"
    outcome = "error"
    try:
        result = await call_next(ctx)
        if isinstance(result, dict) and not result.get("isError"):
            outcome = "ok"
        return result
    finally:
        audit.info("mcp_tool_call tool=%s outcome=%s", tool, outcome)


def create_app(port: int, *, demo: bool = False) -> ASGIApp:
    if demo:
        origin = os.environ["MCP_DEMO_PUBLIC_ORIGIN"]
        parsed = urlsplit(origin)
        if not parsed.hostname or origin != f"https://{parsed.hostname}" + (
            f":{parsed.port}" if parsed.port and parsed.port != 443 else ""
        ):
            raise ValueError("MCP_DEMO_PUBLIC_ORIGIN must be a canonical HTTPS origin")
        host = parsed.netloc
        trusted_peer = str(IPv4Address(os.environ["MCP_DEMO_PROXY_IP"]))
        api_origin = "http://mcp-api:18081"
        api_token = (
            Path("/run/secrets/mcp_api_token").read_text(encoding="utf-8").strip()
        )
    else:
        host = f"127.0.0.1:{port}"
        origin = f"http://{host}"
        trusted_peer = "127.0.0.1"
        api_origin = os.getenv("MCP_API_ORIGIN", "http://127.0.0.1:18081")
        try:
            api_port = urlsplit(api_origin).port
        except ValueError:
            api_port = None
        if (
            not api_port
            or api_origin != f"http://127.0.0.1:{api_port}"
            or api_port == port
        ):
            raise ValueError(
                "MCP_API_ORIGIN must be a distinct http://127.0.0.1:<port> origin"
            )
        api_token = os.getenv("MCP_API_TOKEN", "")
    if not TOKEN.fullmatch(api_token):
        raise ValueError("Set MCP_API_TOKEN to a generated URL-safe token")
    users = configured_users(api_token, demo=demo)

    mcp = MCPServer("Campus Lost & Found", middleware=[audit_tool_call])

    async def request_api(method, path, result_type, *, params=None, payload=None):
        headers = {
            "Authorization": f"Bearer {api_token}",
            "X-Campus-MCP-User": principal.get(),
        }
        try:
            async with httpx2.AsyncClient(
                base_url=api_origin, timeout=5.0, trust_env=False
            ) as client:
                response = await client.request(
                    method, path, params=params, json=payload, headers=headers
                )
        except httpx2.RequestError:
            message = (
                "Creation outcome unknown. Search for the report before trying again."
                if method == "POST"
                else "Report API unavailable"
            )
            raise ToolError(message) from None

        if response.status_code == 404:
            raise ToolError("Report not found")
        if response.status_code == 422:
            raise ToolError("Invalid report fields or search filters")
        expected = 201 if method == "POST" else 200
        if response.status_code != expected:
            raise ToolError("Report API could not complete the request")
        try:
            return result_type.model_validate_json(response.content)
        except ValidationError:
            raise ToolError("Report API returned an invalid response") from None

    @mcp.tool()
    async def search_reports(
        q: Annotated[str | None, Field(min_length=1, max_length=200)] = None,
        kind: Kind | None = None,
        category: Annotated[str | None, Field(min_length=1, max_length=80)] = None,
        status: Status | None = None,
        limit: Annotated[int, Field(ge=1, le=100)] = 50,
        offset: Annotated[int, Field(ge=0, le=2**63 - 1)] = 0,
    ) -> ReportPage:
        """Find your reports by keyword and optional filters. Returns a paginated list."""
        params: dict[str, str | int] = {"limit": limit, "offset": offset}
        filters = {"q": q, "kind": kind, "category": category, "status": status}
        params.update(
            {key: value for key, value in filters.items() if value is not None}
        )
        return await request_api("GET", "/reports", ReportPage, params=params)

    @mcp.tool()
    async def get_report(report_id: UUID) -> Report:
        """Retrieve one of your reports by its UUID."""
        return await request_api("GET", f"/reports/{report_id}", Report)

    @mcp.tool()
    async def create_report(
        title: Annotated[str, Field(min_length=1, max_length=120)],
        description: Annotated[str, Field(min_length=1, max_length=5000)],
        kind: Kind,
        category: Annotated[str, Field(min_length=1, max_length=80)],
        location: Annotated[str, Field(min_length=1, max_length=160)],
        event_date: Annotated[str, Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")],
    ) -> Report:
        """Create a lost or found report with an ISO calendar date and return its UUID."""
        payload = {
            "title": title,
            "description": description,
            "kind": kind,
            "category": category,
            "location": location,
            "event_date": event_date,
        }
        return await request_api("POST", "/reports", Report, payload=payload)

    transport = mcp.streamable_http_app(
        stateless_http=True,
        max_request_body_size=65536,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[host],
            allowed_origins=[origin],
        ),
    )

    async def app(scope, receive, send):
        if scope["type"] != "http":
            await transport(scope, receive, send)
            return
        headers = Headers(scope=scope)
        peer = scope.get("client")
        if (
            not peer
            or peer[0] != trusted_peer
            or headers.getlist("host") != [host]
            or headers.getlist("origin") not in ([], [origin])
        ):
            await JSONResponse({"error": "Forbidden"}, status_code=403)(
                scope, receive, send
            )
            return
        user = authenticated_user(headers, users)
        if user is None:
            audit.info("mcp_request_rejected reason=authentication")
            await JSONResponse(
                {"error": "Authentication required"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )(scope, receive, send)
            return
        marker = principal.set(user)
        try:
            await transport(scope, receive, send)
        finally:
            principal.reset(marker)

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compose-demo", action="store_true")
    demo = parser.parse_args().compose_demo
    listen_port = int(os.getenv("MCP_PORT", "18800"))
    if not 1 <= listen_port <= 65535:
        raise ValueError("MCP_PORT must be between 1 and 65535")
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s"
    )
    audit.setLevel(logging.INFO)
    # SDK and access logs can include caller-controlled names, URLs, or exceptions.
    logging.getLogger("mcp").setLevel(logging.CRITICAL + 1)
    uvicorn.run(
        create_app(listen_port, demo=demo),
        host="0.0.0.0" if demo else "127.0.0.1",
        port=listen_port,
        proxy_headers=False,
        access_log=False,
    )
