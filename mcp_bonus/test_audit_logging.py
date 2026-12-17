"""Regression checks for the fields emitted by the MCP tool audit log."""

from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase

from mcp_bonus.server import audit_tool_call


class AuditLoggingTests(IsolatedAsyncioTestCase):
    async def test_logs_known_tools_without_arguments_or_results(self):
        async def next_handler(ctx):
            return {"structuredContent": ctx.params["arguments"]}

        for tool in ("create_report", "search_reports", "get_report"):
            with self.subTest(tool=tool), self.assertLogs("campus.mcp.audit") as logs:
                ctx = SimpleNamespace(
                    method="tools/call",
                    params={"name": tool, "arguments": {"input": "synthetic-canary"}},
                )
                await audit_tool_call(ctx, next_handler)
                self.assertEqual(
                    [row.getMessage() for row in logs.records],
                    [f"mcp_tool_call tool={tool} outcome=ok"],
                )

    async def test_logs_unknown_tool_and_error_without_caller_text(self):
        async def next_handler(ctx):
            return {"isError": True, "content": [{"text": ctx.params["name"]}]}

        ctx = SimpleNamespace(method="tools/call", params={"name": "synthetic-canary"})
        with self.assertLogs("campus.mcp.audit") as logs:
            await audit_tool_call(ctx, next_handler)
        self.assertEqual(
            [row.getMessage() for row in logs.records],
            ["mcp_tool_call tool=unknown outcome=error"],
        )

    async def test_logs_failure_without_exception_text(self):
        async def next_handler(ctx):
            raise ValueError("synthetic-canary")

        ctx = SimpleNamespace(method="tools/call", params={"name": "get_report"})
        with self.assertLogs("campus.mcp.audit") as logs, self.assertRaises(ValueError):
            await audit_tool_call(ctx, next_handler)
        self.assertEqual(
            [row.getMessage() for row in logs.records],
            ["mcp_tool_call tool=get_report outcome=error"],
        )
