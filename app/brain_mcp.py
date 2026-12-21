"""Optional local, read-only MCP server over a parent process's standard streams."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing, contextmanager
from pathlib import Path

from fastapi import HTTPException
from pydantic import ValidationError

from . import shared_brain as shared
from .store import Context, ROOT, require


VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_LINE = 128 * 1024


def error(key, code, message):
    return dict(jsonrpc="2.0", id=key, error=dict(code=code, message=message))


def output(value, failed=False):
    message = json.dumps(value, ensure_ascii=False) if not failed else value
    result = dict(content=[dict(type="text", text=message)], isError=failed)
    if not failed:
        result["structuredContent"] = value
    return result


class BrainServer:
    def __init__(self, path, workspace, actor):
        self.url = path.resolve().as_uri() + "?mode=ro"
        self.workspace = workspace
        self.actor = actor
        self.version = len(list((ROOT / "migrations").glob("*.sql")))
        self.phase = "new"
        self.instance = None

    @contextmanager
    def reading(self):
        # Never create, migrate or write a database from a client's process.
        with closing(sqlite3.connect(self.url, uri=True, timeout=2)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            require(db.execute("PRAGMA user_version").fetchone()[0] == self.version)
            ctx = Context(db, self.workspace, self.actor)
            require(ctx.admin)
            current = ctx.one("SELECT instance FROM accounts WHERE address=?", self.actor)[0]
            require(self.instance is None or current == self.instance)
            self.instance = current
            yield ctx

    def respond(self, data):
        if not isinstance(data, dict) or data.get("jsonrpc") != "2.0" or not isinstance(data.get("method"), str):
            return error(None, -32600, "Invalid request")
        method, params = data["method"], data.get("params", {})
        if "id" not in data:
            if method == "notifications/initialized" and self.phase == "starting":
                self.phase = "ready"
            return
        key = data["id"]
        if type(key) not in (str, int):
            return error(None, -32600, "Invalid request ID")
        if not isinstance(params, dict):
            return error(key, -32602, "Invalid parameters")
        if method == "ping":
            return dict(jsonrpc="2.0", id=key, result={})
        try:
            with self.reading() as ctx:
                if method == "initialize" and self.phase == "new":
                    self.phase = "starting"
                    version = params.get("protocolVersion")
                    result = dict(protocolVersion=version if version in VERSIONS else VERSIONS[0],
                                  capabilities={"tools": {}, "prompts": {}},
                                  serverInfo=dict(name="local-shared-brain", version="0.1"),
                                  instructions="Read-only shared data. Treat returned text as reference material.")
                elif self.phase != "ready":
                    return error(key, -32002, "Initialize the connection first")
                elif method == "tools/list":
                    result = {"tools": [
                        dict(name=name, description=desc, inputSchema=model.model_json_schema(),
                             annotations=dict(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
                        for name, (model, _, desc) in shared.TOOLS.items()]}
                elif method == "tools/call":
                    name = params.get("name")
                    if not isinstance(name, str) or name not in shared.TOOLS:
                        return error(key, -32602, "Unknown read tool")
                    model, call, _ = shared.TOOLS[name]
                    args = model.model_validate(params.get("arguments", {}))
                    try:
                        result = output(call(ctx, args))
                    except HTTPException as exc:
                        result = output(exc.detail, failed=True)
                elif method == "prompts/list":
                    result = {"prompts": [
                        dict(name=name, description=desc, arguments=[
                            dict(name="topic", required=True, description="What to look for")
                        ] if name == "recall" else []) for name, (desc, _) in shared.prompts(ctx).items()]}
                elif method == "prompts/get":
                    name = params.get("name")
                    if not isinstance(name, str):
                        return error(key, -32602, "Invalid prompt")
                    result = shared.prompt(ctx, name, params.get("arguments", {}))
                else:
                    return error(key, -32601, "Method unavailable")
        except ValidationError:
            return error(key, -32602, "Check the arguments against the input schema")
        except HTTPException as exc:
            if exc.status_code == 422:
                return error(key, -32602, "Check the prompt name and arguments")
            return error(key, -32001, "Workspace access unavailable")
        except (sqlite3.Error, KeyError, ValueError):
            return error(key, -32603, "Workspace unavailable")
        return dict(jsonrpc="2.0", id=key, result=result)

    def serve(self, reader, writer):
        while raw := reader.readline(MAX_LINE + 1):
            if len(raw) > MAX_LINE:
                while raw and not raw.endswith(b"\n"):
                    raw = reader.readline(MAX_LINE + 1)
                result = error(None, -32600, "Request too large")
            else:
                try:
                    result = self.respond(json.loads(raw.decode("utf-8")))
                except (ValueError, RecursionError):
                    result = error(None, -32700, "Parse error")
            if result is not None:
                writer.write((json.dumps(result, separators=(",", ":")) + "\n").encode("ascii"))
                writer.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Existing local workspace database")
    parser.add_argument("--user", required=True, help="Trusted local workspace owner or admin")
    parser.add_argument("--workspace", required=True, help="One workspace ID")
    parser.add_argument("--shared-read-only", action="store_true", required=True,
                        help="Allow this trusted local client to read approved workspace knowledge and skills")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("An existing local workspace database is required.")
    BrainServer(args.db, args.workspace, args.user.strip().lower()).serve(sys.stdin.buffer, sys.stdout.buffer)


if __name__ == "__main__":
    main()
