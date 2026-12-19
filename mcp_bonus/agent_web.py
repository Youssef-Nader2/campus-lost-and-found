"""Web page for the in-app AI agent, served at /agent behind the HTTPS proxy.

The page asks the user for their own MCP token. The agent forwards that token
to the MCP server on every request, so the agent can only reach the reports of
the user who is signed in; it holds no shared key of its own besides the LLM
API key.
"""

import logging
import os
from dataclasses import asdict
from datetime import date

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Route

from mcp_bonus.agent import LLMConfig, find_agent_error, run_agent

MCP_URL = os.getenv("MCP_SERVER_URL", "")

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Campus Lost &amp; Found - AI agent</title>
<style>
  :root { color-scheme: light; --ink:#1b2430; --muted:#5d6b7a; --line:#d9e0e7;
          --accent:#1f6feb; --ok:#1a7f37; --bad:#cf222e; --bg:#f6f8fa; }
  * { box-sizing: border-box; }
  body { margin:0; font:15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif;
         color:var(--ink); background:var(--bg); }
  main { max-width: 860px; margin: 0 auto; padding: 32px 20px 64px; }
  h1 { font-size: 22px; margin: 0 0 4px; }
  p.lead { color: var(--muted); margin: 0 0 24px; }
  label { display:block; font-weight:600; margin: 16px 0 6px; }
  input, textarea { width:100%; padding:10px 12px; border:1px solid var(--line);
                    border-radius:8px; font:inherit; background:#fff; }
  textarea { min-height: 96px; resize: vertical; }
  button { margin-top:14px; padding:10px 18px; border:0; border-radius:8px;
           background:var(--accent); color:#fff; font:inherit; font-weight:600;
           cursor:pointer; }
  button:disabled { opacity:.6; cursor:wait; }
  .examples { display:flex; flex-wrap:wrap; gap:8px; margin-top:8px; }
  .examples button { margin:0; background:#fff; color:var(--accent);
                     border:1px solid var(--line); font-weight:500; font-size:13px; }
  ol#steps { list-style:none; padding:0; margin:28px 0 0; }
  ol#steps li { background:#fff; border:1px solid var(--line); border-radius:8px;
                padding:10px 14px; margin-bottom:8px; }
  .tag { display:inline-block; font-size:12px; font-weight:700; letter-spacing:.03em;
         text-transform:uppercase; margin-right:8px; color:var(--muted); }
  .call .tag { color: var(--accent); } .result .tag { color: var(--ok); }
  .err .tag, .err { color: var(--bad); } .answer { border-color: var(--accent) !important; }
  pre { margin:6px 0 0; white-space:pre-wrap; word-break:break-word;
        font:12.5px/1.45 ui-monospace, Consolas, monospace; color:#33404d; }
</style>
</head>
<body>
<main>
  <h1>Lost &amp; Found AI agent</h1>
  <p class="lead">Describe what you lost or found. The agent discovers its tools from
  the MCP server, then searches and files reports for you, one step at a time.</p>

  <label for="token">Your MCP token</label>
  <input id="token" type="password" autocomplete="off"
         placeholder="Personal token (kept only in this browser tab)">

  <label for="task">Task</label>
  <textarea id="task">I found a black leather wallet near the library entrance today. Check whether I already reported it; if not, report it as found under the category Wallets.</textarea>
  <div class="examples">
    <button type="button" data-task="List my open reports and summarise them.">List my open reports</button>
    <button type="button" data-task="I lost my blue Casio calculator in lecture hall B2 yesterday. Report it unless I already did, then show me the report.">Report a lost calculator</button>
  </div>
  <button id="run" type="button">Run agent</button>

  <ol id="steps"></ol>
</main>
<script>
const $ = (id) => document.getElementById(id);
$("token").value = sessionStorage.getItem("mcpToken") || "";
document.querySelectorAll("[data-task]").forEach(b =>
  b.addEventListener("click", () => { $("task").value = b.dataset.task; }));

function add(cls, tag, text, detail) {
  const li = document.createElement("li");
  li.className = cls;
  const t = document.createElement("span"); t.className = "tag"; t.textContent = tag;
  li.append(t, document.createTextNode(text));
  if (detail) { const pre = document.createElement("pre"); pre.textContent = detail; li.append(pre); }
  $("steps").append(li);
}

$("run").addEventListener("click", async () => {
  const token = $("token").value.trim();
  sessionStorage.setItem("mcpToken", token);
  $("steps").replaceChildren();
  $("run").disabled = true;
  add("", "running", "Working...");
  try {
    const res = await fetch("api/run", {
      method: "POST",
      headers: {"Content-Type": "application/json", "Authorization": "Bearer " + token},
      body: JSON.stringify({task: $("task").value}),
    });
    const body = await res.json();
    $("steps").replaceChildren();
    if (!res.ok) { add("err", "error " + res.status, body.error || "Request failed"); return; }
    for (const s of body.steps) {
      if (s.kind === "discover") add("", "discover", "Tools listed by the MCP server: " + s.data.tools.join(", "));
      else if (s.kind === "tool_call") add("call", "tool call", s.data.tool, JSON.stringify(s.data.arguments, null, 2));
      else if (s.kind === "tool_result") {
        let out = s.data.output;
        try { out = JSON.stringify(JSON.parse(out), null, 2); } catch (e) {}
        add(s.data.is_error ? "err" : "result", s.data.is_error ? "tool error" : "tool result", s.data.tool, out);
      }
      else if (s.kind === "answer") add("answer", "answer", "", s.data.text);
      else add("err", "stopped", s.data.text);
    }
  } catch (e) {
    $("steps").replaceChildren(); add("err", "error", "Network error");
  } finally { $("run").disabled = false; }
});
</script>
</body>
</html>
"""


async def page(_: Request):
    return HTMLResponse(
        PAGE,
        headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; style-src 'unsafe-inline'; "
            "script-src 'unsafe-inline'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )


async def run(request: Request):
    values = request.headers.getlist("authorization")
    scheme, _, token = (values[0] if len(values) == 1 else "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return JSONResponse(
            {"error": "Authentication required"},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        body = await request.json()
        task = body["task"]
        if not isinstance(task, str):
            raise TypeError
    except (ValueError, KeyError, TypeError):
        return JSONResponse({"error": "Send JSON with a task string"}, status_code=422)
    try:
        steps = await run_agent(
            task,
            token,
            mcp_url=MCP_URL,
            llm=LLMConfig.from_env(),
            today=date.today().isoformat(),
        )
    except Exception as exc:  # report the type only; details can hold user data
        if known := find_agent_error(exc):
            return JSONResponse({"error": str(known)}, status_code=known.status)
        logging.getLogger("campus.agent").warning("agent_failed %s", type(exc).__name__)
        return JSONResponse({"error": "The agent could not finish"}, status_code=502)
    return JSONResponse(
        {"steps": [asdict(step) for step in steps]},
        headers={"Cache-Control": "no-store"},
    )


app = Starlette(
    routes=[
        Route("/agent", lambda _: RedirectResponse("/agent/", status_code=308)),
        Route("/agent/", page),
        Route("/agent/api/run", run, methods=["POST"]),
    ]
)


if __name__ == "__main__":
    if not MCP_URL:
        raise SystemExit("Set MCP_SERVER_URL")
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("campus.agent").setLevel(logging.INFO)
    logging.getLogger("mcp").setLevel(logging.CRITICAL + 1)
    uvicorn.run(
        app,
        host=os.getenv("AGENT_HOST", "127.0.0.1"),
        port=int(os.getenv("AGENT_PORT", "8090")),
        proxy_headers=False,
        access_log=False,
    )
