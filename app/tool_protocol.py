"""Opt-in, stateless, local MCP reads. No redirects, sign-in or implicit context."""

import json
import math
import re
import time
from contextlib import contextmanager

import httpx

from .store import require, valid

PROTOCOLS = ("2025-06-18", "2025-03-26", "2025-11-25")
MAX_TOOLS = 64
MAX_BYTES = 512_000
MAX_ARGS = 16_000


def endpoint(url):
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9]\d{3,4})(?:/[a-zA-Z0-9_-]+){1,6}/?", url, re.ASCII)
    valid(match and 1024 <= int(match.group(1)) <= 65535 and len(url) <= 255,
          "Use a local HTTP address with 127.0.0.1, a port above 1023 and a simple path. Omit keys.")
    return url


def allowed(config, url):
    require(endpoint(url) in config.get("tool_urls", ()),
            "This exact local tool address isn’t enabled by the operator. No request was made.")


def json_value(value):
    try:
        obj = json.loads(value)
        # Reject infinity, NaN, lone surrogates and very deep inputs.
        json.dumps(obj, ensure_ascii=False, allow_nan=False).encode()
        return obj
    except (TypeError, ValueError, RecursionError):
        valid(False, "Invalid JSON returned by the local tool service.")


def rpc(client, url, method, params, seq, version=None):
    message = {"jsonrpc": "2.0", "method": method, "params": params}
    if seq is not None:
        message["id"] = seq
    headers = {"Accept": "application/json, text/event-stream", "Accept-Encoding": "identity"}
    if version:
        headers["MCP-Protocol-Version"] = version
    client.cookies.clear()
    deadline = time.monotonic() + 12
    with client.stream("POST", url, json=message, headers=headers) as response:
        valid(response.status_code not in (401, 403), "This server requires sign-in. Only no-auth tools are supported.")
        valid("mcp-session-id" not in response.headers, "Use a stateless MCP server.")
        if seq is None:
            valid(response.status_code in (202, 204), "The server did not accept initialization.")
            return
        valid(response.status_code == 200, f"Local tool service returned HTTP {response.status_code}.")
        valid(response.headers.get("content-type", "").split(";")[0].strip() == "application/json",
              "This host needs stateless JSON responses. Streaming responses are unavailable.")
        valid(response.headers.get("content-encoding", "identity") == "identity", "Compressed replies are not supported.")
        raw = bytearray()
        for block in response.iter_bytes():
            valid(time.monotonic() <= deadline, "The local tool service took too long.")
            raw.extend(block)
            valid(len(raw) <= MAX_BYTES, "Tool response exceeds 512 KB.")
        data = json_value(raw)
    valid(isinstance(data, dict) and data.get("jsonrpc") == "2.0" and type(data.get("id")) is int
          and data["id"] == seq and "error" not in data and isinstance(data.get("result"), dict),
          "The local server could not confirm this request.")
    return data["result"]


def primitive(value, kind):
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return type(value) is bool
    if kind in ("integer", "number"):
        return ((type(value) is int and abs(value) <= 2**53 - 1)
                or (kind == "number" and type(value) is float and math.isfinite(value)))
    return False


def fields_for(schema):
    """Accept only a small, unambiguous subset of JSON Schema. Never resolve URLs."""
    invalid = "Only simple text, boolean and number fields are available."
    if (not isinstance(schema, dict) or schema.get("type") != "object" or
            set(schema) - {"type", "properties", "required", "additionalProperties", "title", "description"} or
            type(schema.get("additionalProperties", False)) is not bool):
        return [], invalid
    props, required = schema.get("properties", {}), schema.get("required", [])
    if (not isinstance(props, dict) or len(props) > 18 or not isinstance(required, list) or
            not all(isinstance(key, str) and key in props for key in required)):
        return [], invalid
    fields = []
    for key, raw in props.items():
        if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", key) or key in ("constructor", "prototype")
                or not isinstance(raw, dict) or set(raw) - {
                    "type", "title", "description", "enum", "default", "minLength", "maxLength", "minimum", "maximum"}):
            return [], invalid
        if re.search("password|secret|token|credential|api[_-]?key|authorization|cookie", key, re.I):
            return [], "Credentials are unavailable."
        kind = raw.get("type")
        if kind not in ("boolean", "string", "integer", "number"):
            return [], invalid
        spec = dict(key=key, type=kind, required=key in required)
        if "enum" in raw:
            choices = raw["enum"]
            if (not isinstance(choices, list) or not 0 < len(choices) <= 32
                    or not all(primitive(v, kind) and len(str(v)) <= 160 for v in choices)):
                return [], invalid
            spec["choices"] = choices
        if "description" in raw and isinstance(raw["description"], str):
            spec["description"] = raw["description"][:220]
        for bound in ("minimum", "maximum", "minLength", "maxLength"):
            if bound not in raw:
                continue
            length = bound.endswith("Length")
            if (length and (kind != "string" or not primitive(raw[bound], "integer") or raw[bound] < 0)
                    or not length and (kind not in ("number", "integer") or not primitive(raw[bound], "number"))):
                return [], invalid
            spec[bound] = raw[bound]
        fields.append(spec)
    return fields, ""


def describe(raw):
    valid(isinstance(raw, dict) and isinstance(raw.get("name"), str) and
          re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", raw["name"]), "Unsupported tool name.")
    annotations = raw.get("annotations", {})
    read = (isinstance(annotations, dict) and annotations.get("readOnlyHint") is True
            and annotations.get("destructiveHint", False) is False)
    fields, reason = fields_for(raw.get("inputSchema"))
    if not read:
        reason = "The server did not identify a read-only tool."
    elif annotations.get("openWorldHint") is not False:
        reason = "The service has not ruled out contact with other services."
    desc = raw.get("description", "")
    return dict(name=raw["name"], description=desc[:1200] if isinstance(desc, str) else "",
                readOnly=read, fields=fields if not reason else [], unavailable=reason)


def validate_args(spec, arguments):
    valid(not spec["unavailable"], "This tool isn’t available.")
    valid(isinstance(arguments, dict), "Enter a field object.")
    fields = {f["key"]: f for f in spec["fields"]}
    valid(not set(arguments) - set(fields), "Only listed fields can be sent to a tool.")
    for key, field in fields.items():
        valid(not field["required"] or key in arguments, f"Enter {key}.")
        if key not in arguments:
            continue
        value = arguments[key]
        valid(primitive(value, field["type"]), f"Check the type of {key}.")
        if "choices" in field:
            valid(value in field["choices"], f"Choose a listed value for {key}.")
        if field["type"] == "string":
            valid(field.get("minLength", 0) <= len(value) <= min(field.get("maxLength", 8000), 8000),
                  f"Check the length of {key}.")
        if "minimum" in field:
            valid(value >= field["minimum"], f"{key} is too small.")
        if "maximum" in field:
            valid(value <= field["maximum"], f"{key} is too large.")
    text = json.dumps(arguments, sort_keys=True, indent=2, allow_nan=False)
    valid(len(text) <= MAX_ARGS, "Reduce the request to 16,000 characters or less.")
    return text


@contextmanager
def discovered(config, url):
    allowed(config, url)
    try:
        with httpx.Client(trust_env=False, timeout=6, follow_redirects=False,
                          transport=config.get("tool_fixture")) as client:
            result = rpc(client, url, "initialize", {
                "protocolVersion": PROTOCOLS[0], "capabilities": {},
                "clientInfo": {"name": "local-tool-reader", "version": "0.1"}}, 1)
            version = result.get("protocolVersion")
            caps = result.get("capabilities")
            valid(version in PROTOCOLS and isinstance(caps, dict) and isinstance(caps.get("tools"), dict),
                  "This service doesn’t support a compatible tool list.")
            rpc(client, url, "notifications/initialized", {}, None, version)
            tools, cursor = {}, None
            for seq in range(2, 6):
                batch = rpc(client, url, "tools/list", {"cursor": cursor} if cursor else {}, seq, version)
                valid(isinstance(batch.get("tools"), list), "Missing tool list.")
                for raw in batch["tools"]:
                    spec = describe(raw)
                    valid(spec["name"] not in tools, "The service listed a tool twice.")
                    tools[spec["name"]] = spec
                    valid(len(tools) <= MAX_TOOLS, "This service has more than 64 tools.")
                cursor = batch.get("nextCursor")
                if cursor is None:
                    break
                valid(isinstance(cursor, str) and 0 < len(cursor) <= 2048, "Invalid list cursor.")
            valid(cursor is None, "This service requires more than four pages of tools.")
            yield tools, client, version
    except httpx.HTTPError:
        valid(False, "Local tool service unavailable. Check the address and try again.")


def call(config, request, check):
    """Read once after discovery and a final authorization check. Never follow returned links."""
    url, name, arguments = request["url"], request["name"], request["arguments"]
    if not check():
        return
    with discovered(config, url) as (tools, client, version):
        valid(tools.get(name) == request["spec"], "Tool details changed. Refresh the server and review again.")
        validate_args(tools[name], arguments)
        if not check():
            return
        reply = rpc(client, url, "tools/call", dict(name=name, arguments=arguments), 6, version)
    parts = reply.get("content")
    valid(reply.get("isError", False) is False, "The tool reported an error. Check its inputs.")
    valid(isinstance(parts, list) and parts and all(
        isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str)
        for part in parts), "This host accepts only text results.")
    text = "\n".join(part["text"] for part in parts)
    valid(text.strip() and len(text) <= 50000, "The reply is empty or larger than 50,000 characters.")
    return text
