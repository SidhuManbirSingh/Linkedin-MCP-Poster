"""Verify that mcp-server-linkedin responds over stdio or Streamable HTTP and lists its MCP tools."""

from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

try:
    import winreg
except ImportError:  # pragma: no cover - Windows only
    winreg = None

STARTUP_TIMEOUT_SECONDS = 120.0
REQUEST_TIMEOUT_SECONDS = 30.0
DEFAULT_HTTP_URL = "http://127.0.0.1:8000/mcp"

INIT_REQUEST: dict[str, Any] = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "antigravity-verifier", "version": "1.0.0"},
    },
}
INITIALIZED_NOTIFICATION: dict[str, Any] = {
    "jsonrpc": "2.0",
    "method": "notifications/initialized",
}
TOOLS_LIST_REQUEST: dict[str, Any] = {
    "jsonrpc": "2.0",
    "id": 2,
    "method": "tools/list",
    "params": {},
}


def _read_registry_path(root: int, subkey: str) -> str:
    if winreg is None:
        return ""
    try:
        with winreg.OpenKey(root, subkey) as key:
            value, _ = winreg.QueryValueEx(key, "Path")
            return str(value)
    except OSError:
        return ""


def build_subprocess_env() -> dict[str, str]:
    """Build an environment dict with refreshed PATH and UV_HTTP_TIMEOUT."""
    env = os.environ.copy()
    env["UV_HTTP_TIMEOUT"] = "300"

    user_profile = Path(env.get("USERPROFILE") or Path.home())
    local_appdata = Path(env.get("LOCALAPPDATA") or (user_profile / "AppData" / "Local"))

    candidates = [
        str(user_profile / ".local" / "bin"),
        str(local_appdata / "Microsoft" / "WinGet" / "Links"),
        str(Path(sys.executable).resolve().parent / "Scripts"),
        str(Path(sys.executable).resolve().parent),
    ]

    if winreg is not None:
        machine_path = _read_registry_path(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
        )
        user_path = _read_registry_path(winreg.HKEY_CURRENT_USER, r"Environment")
        for segment in (machine_path, user_path):
            if segment:
                candidates.extend(p for p in segment.split(os.pathsep) if p)

    existing_parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    merged: list[str] = []
    seen: set[str] = set()
    for entry in [*candidates, *existing_parts]:
        expanded = os.path.expandvars(entry.strip())
        if expanded and expanded.lower() not in seen:
            seen.add(expanded.lower())
            merged.append(expanded)

    env["PATH"] = os.pathsep.join(merged)
    return env


def _pump_stream(stream: Any, out_queue: queue.Queue[str]) -> None:
    try:
        for line in iter(stream.readline, ""):
            out_queue.put(line)
    finally:
        stream.close()


def send_jsonrpc(proc: subprocess.Popen[str], payload: dict[str, Any]) -> None:
    """Write a single newline-delimited JSON-RPC 2.0 message to process stdin."""
    if proc.stdin is None:
        raise RuntimeError("Process stdin is unavailable")
    proc.stdin.write(json.dumps(payload) + "\n")
    proc.stdin.flush()


def wait_for_response(
    stdout_queue: queue.Queue[str],
    expected_id: int,
    timeout: float,
    stderr_lines: list[str],
) -> dict[str, Any]:
    """Read stdout lines until a JSON-RPC response matching expected_id arrives."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        remaining = max(0.1, deadline - time.monotonic())
        try:
            line = stdout_queue.get(timeout=min(0.5, remaining))
        except queue.Empty:
            continue

        text = line.strip()
        if not text:
            continue
        try:
            message = json.loads(text)
        except json.JSONDecodeError:
            stderr_lines.append(f"[non-json stdout] {text}")
            continue

        if isinstance(message, dict) and message.get("id") == expected_id:
            return message

    raise TimeoutError(
        f"Timed out after {timeout:.0f}s waiting for JSON-RPC response id={expected_id}. "
        f"Recent stderr/logs: {' | '.join(stderr_lines[-10:])}"
    )


def terminate_process(proc: subprocess.Popen[str]) -> None:
    """Gracefully close stdin and terminate the spawned MCP server tree."""
    try:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
    except OSError:
        pass

    if proc.poll() is not None:
        return

    try:
        proc.wait(timeout=3)
        return
    except subprocess.TimeoutExpired:
        pass

    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()


def print_discovered_tools(
    transport_label: str, init_resp: dict[str, Any], tools_resp: dict[str, Any]
) -> int:
    """Validate MCP responses and print server metadata plus discovered tools."""
    if "error" in init_resp:
        print(f"MCP initialize error: {init_resp['error']}", file=sys.stderr)
        return 1
    if "error" in tools_resp:
        print(f"MCP tools/list error: {tools_resp['error']}", file=sys.stderr)
        return 1

    server_info = init_resp.get("result", {}).get("serverInfo", {})
    print(
        f"Connected over {transport_label}: "
        f"{server_info.get('name', 'mcp-server-linkedin')} "
        f"v{server_info.get('version', 'unknown')}"
    )

    tools = tools_resp.get("result", {}).get("tools", [])
    print(f"Discovered {len(tools)} LinkedIn MCP tools:")
    for tool in tools:
        name = tool.get("name", "<unnamed>")
        desc = (tool.get("description") or "").strip().splitlines()[0] if tool.get("description") else ""
        if len(desc) > 100:
            desc = desc[:97] + "..."
        print(f"  - {name}: {desc}" if desc else f"  - {name}")
    return 0


def parse_http_jsonrpc_body(body: str, content_type: str, expected_id: int | None) -> dict[str, Any]:
    """Parse either application/json or text/event-stream (SSE) MCP HTTP responses."""
    text = body.strip()
    if not text:
        return {}

    if "text/event-stream" in content_type.lower() or text.startswith(("event:", "data:")):
        events: list[dict[str, Any]] = []
        data_buffer: list[str] = []
        for raw_line in text.splitlines():
            line = raw_line.rstrip("\r")
            if not line:
                if data_buffer:
                    payload = "\n".join(data_buffer).strip()
                    data_buffer.clear()
                    if payload:
                        try:
                            parsed = json.loads(payload)
                            if isinstance(parsed, dict):
                                events.append(parsed)
                        except json.JSONDecodeError:
                            pass
                continue
            if line.startswith("data:"):
                data_buffer.append(line[5:].lstrip())
        if data_buffer:
            payload = "\n".join(data_buffer).strip()
            if payload:
                try:
                    parsed = json.loads(payload)
                    if isinstance(parsed, dict):
                        events.append(parsed)
                except json.JSONDecodeError:
                    pass

        for event in events:
            if expected_id is None or event.get("id") == expected_id:
                return event
        if events:
            return events[-1]
        raise ValueError(f"No JSON-RPC message found in SSE body: {text[:300]}")

    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object response, got {type(parsed).__name__}")
    return parsed


def post_http_jsonrpc(
    url: str, payload: dict[str, Any], session_id: str | None = None
) -> tuple[int, dict[str, Any], str | None]:
    """Send a JSON-RPC request over Streamable HTTP and return (status, json, session_id)."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            status = resp.status
            content_type = resp.headers.get("Content-Type", "")
            returned_session = resp.headers.get("Mcp-Session-Id") or session_id
            body = resp.read().decode("utf-8", errors="replace")
            expected_id = payload.get("id")
            parsed = parse_http_jsonrpc_body(body, content_type, expected_id)
            return status, parsed, returned_session
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url}: {err_body[:400]}") from exc


def verify_http(url: str) -> int:
    """Run MCP Streamable HTTP handshake against the containerized server and print tools."""
    try:
        status, init_resp, session_id = post_http_jsonrpc(url, INIT_REQUEST)
        if status not in (200, 202):
            print(f"Unexpected HTTP status for initialize: {status}", file=sys.stderr)
            return 1

        notif_status, _, session_id = post_http_jsonrpc(url, INITIALIZED_NOTIFICATION, session_id)
        if notif_status not in (200, 202, 204):
            print(
                f"Unexpected HTTP status for notifications/initialized: {notif_status}",
                file=sys.stderr,
            )
            return 1

        tools_status, tools_resp, _ = post_http_jsonrpc(url, TOOLS_LIST_REQUEST, session_id)
        if tools_status not in (200, 202):
            print(f"Unexpected HTTP status for tools/list: {tools_status}", file=sys.stderr)
            return 1

        return print_discovered_tools(f"Streamable HTTP ({url})", init_resp, tools_resp)
    except Exception as exc:
        print(f"HTTP verification failed: {exc}", file=sys.stderr)
        return 1


def verify_stdio() -> int:
    """Run MCP stdio handshake against mcp-server-linkedin and print discovered tools."""
    env = build_subprocess_env()
    cmd = ["cmd", "/c", "uvx", "mcp-server-linkedin@latest"]

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    stdout_queue: queue.Queue[str] = queue.Queue()
    stderr_queue: queue.Queue[str] = queue.Queue()
    stderr_lines: list[str] = []

    t_out = threading.Thread(target=_pump_stream, args=(proc.stdout, stdout_queue), daemon=True)
    t_err = threading.Thread(target=_pump_stream, args=(proc.stderr, stderr_queue), daemon=True)
    t_out.start()
    t_err.start()

    try:
        send_jsonrpc(proc, INIT_REQUEST)
        init_resp = wait_for_response(stdout_queue, 1, STARTUP_TIMEOUT_SECONDS, stderr_lines)
        while not stderr_queue.empty():
            stderr_lines.append(stderr_queue.get_nowait().strip())

        if "error" in init_resp:
            print(f"MCP initialize error: {init_resp['error']}", file=sys.stderr)
            return 1

        send_jsonrpc(proc, INITIALIZED_NOTIFICATION)
        send_jsonrpc(proc, TOOLS_LIST_REQUEST)

        tools_resp = wait_for_response(stdout_queue, 2, REQUEST_TIMEOUT_SECONDS, stderr_lines)
        while not stderr_queue.empty():
            stderr_lines.append(stderr_queue.get_nowait().strip())

        return print_discovered_tools("stdio", init_resp, tools_resp)
    except Exception as exc:
        while not stderr_queue.empty():
            stderr_lines.append(stderr_queue.get_nowait().strip())
        print(f"Verification failed: {exc}", file=sys.stderr)
        if stderr_lines:
            print("Captured stderr:", file=sys.stderr)
            for line in stderr_lines[-20:]:
                print(f"  {line}", file=sys.stderr)
        return 1
    finally:
        terminate_process(proc)


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description="Verify mcp-server-linkedin connectivity over stdio or Streamable HTTP."
    )
    parser.add_argument(
        "--mode",
        choices=("stdio", "http"),
        default="stdio",
        help="Transport mode to verify (default: stdio).",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_HTTP_URL,
        help=f"Streamable HTTP endpoint URL for http mode (default: {DEFAULT_HTTP_URL}).",
    )
    return parser.parse_args()


def main() -> int:
    """Dispatch MCP verification for the selected transport mode."""
    args = parse_args()
    if args.mode == "http":
        return verify_http(args.url)
    return verify_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
