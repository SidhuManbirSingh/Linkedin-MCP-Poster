"""Configure local or Docker MCP JSON files and LinkedIn profile directory on Windows."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

LINKEDIN_SERVER_NAME = "mcp-server-linkedin"
DEFAULT_HTTP_URL = "http://127.0.0.1:8000/mcp"
LINKEDIN_STDIO_ENTRY: dict[str, Any] = {
    "command": "cmd",
    "args": [
        "/c",
        "uvx",
        "mcp-server-linkedin@latest",
    ],
    "env": {
        "UV_HTTP_TIMEOUT": "300",
    },
}


def get_default_config_paths(user_profile: Path) -> list[Path]:
    """Return the standard Gemini CLI and Antigravity MCP config paths."""
    return [
        user_profile / ".gemini" / "settings.json",
        user_profile / ".gemini" / "antigravity" / "mcp_config.json",
        user_profile / ".gemini" / "config" / "mcp_config.json",
    ]


def build_server_entry(config_path: Path, mode: str, url: str) -> dict[str, Any]:
    """Build the mcp-server-linkedin config entry for the target client and mode."""
    if mode == "stdio":
        return LINKEDIN_STDIO_ENTRY
    if mode == "docker":
        # Gemini CLI expects "httpUrl" for Streamable HTTP ("url" is legacy SSE there),
        # whereas Antigravity mcp_config.json uses "url" for Streamable HTTP.
        key = "httpUrl" if config_path.name == "settings.json" else "url"
        return {key: url}
    raise ValueError(f"Unsupported mode: {mode}")


def load_json_object(config_path: Path) -> dict[str, Any]:
    """Load an existing JSON object from disk, or return an empty dict if missing."""
    if not config_path.exists():
        return {}
    raw = config_path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {config_path}, got {type(data).__name__}")
    return data


def update_mcp_config(config_path: Path, entry: dict[str, Any]) -> None:
    """Safely insert or update the mcp-server-linkedin entry without clobbering siblings."""
    config_path.parent.mkdir(parents=True, exist_ok=True)
    data = load_json_object(config_path)

    mcp_servers = data.get("mcpServers")
    if mcp_servers is None:
        mcp_servers = {}
    elif not isinstance(mcp_servers, dict):
        raise ValueError(
            f"Expected 'mcpServers' in {config_path} to be a JSON object, got {type(mcp_servers).__name__}"
        )

    mcp_servers[LINKEDIN_SERVER_NAME] = entry
    data["mcpServers"] = mcp_servers

    serialized = json.dumps(data, indent=2) + "\n"
    config_path.write_text(serialized, encoding="utf-8")

    # Validate round-trip JSON syntax and expected server entry.
    verified = json.loads(config_path.read_text(encoding="utf-8"))
    if LINKEDIN_SERVER_NAME not in verified.get("mcpServers", {}):
        raise RuntimeError(f"Validation failed for {config_path}")


def ensure_profile_dir(user_profile: Path) -> Path:
    """Ensure the local LinkedIn MCP session profile directory exists."""
    profile_dir = user_profile / ".linkedin-mcp" / "profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    return profile_dir


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description="Configure Gemini CLI / Antigravity MCP JSON files for mcp-server-linkedin."
    )
    parser.add_argument(
        "--mode",
        choices=("docker", "stdio"),
        default="stdio",
        help="Transport mode to configure: 'docker' (Streamable HTTP) or 'stdio' (local uvx).",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_HTTP_URL,
        help=f"Streamable HTTP endpoint URL for docker mode (default: {DEFAULT_HTTP_URL}).",
    )
    parser.add_argument(
        "--config",
        action="append",
        dest="extra_configs",
        default=[],
        help="Optional additional or override MCP config JSON path to update.",
    )
    return parser.parse_args()


def main() -> int:
    """Update MCP configs, ensure profile directory exists in stdio mode, and print results."""
    args = parse_args()
    user_profile = Path(os.environ.get("USERPROFILE") or Path.home())

    if args.mode == "stdio":
        profile_dir = ensure_profile_dir(user_profile)
        print(f"Profile directory ready: {profile_dir}")

    target_paths = get_default_config_paths(user_profile)
    for raw_extra in args.extra_configs:
        extra_path = Path(raw_extra).expanduser()
        if extra_path not in target_paths:
            target_paths.append(extra_path)

    for config_path in target_paths:
        entry = build_server_entry(config_path, args.mode, args.url)
        update_mcp_config(config_path, entry)
        print(f"Updated and validated ({args.mode}): {config_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
