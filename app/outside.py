"""Narrow text-only A2A support. No ambient credentials, prior history or tools."""

import json
from urllib.parse import urlsplit

import httpx
from pydantic import Field

from .actions import Input, Edit, action
from .store import uid, require, valid
from .web import validate_address


class Card(Input):
    url: str = Field(min_length=1, max_length=2048)
    operator: str = Field("", max_length=100)


class Message(Input):
    prompt: str = Field(min_length=1, max_length=6000)


def check(config, url):
    valid(isinstance(url, str) and len(url) <= 2048, "Missing agent endpoint.")
    origin = validate_address(url)
    require(origin in config.get("agents", []), "This Agent Card origin is not enabled by the local operator.")
    valid(str(httpx.URL(url).copy_with(path="/", query=None)).rstrip("/") == origin,
          "Use the canonical server origin.")
    return origin


def request(config, url, message=None):
    check(config, url)
    try:
        with httpx.Client(follow_redirects=False, trust_env=False, timeout=15,
                          transport=config.get("fixture")) as client:
            method = "POST" if message else "GET"
            with client.stream(method, url, json=message, headers={"Accept": "application/json"}) as result:
                valid(result.status_code == 200, f"Outside agent returned HTTP {result.status_code}.")
                data = bytearray()
                for chunk in result.iter_bytes(chunk_size=65536):
                    data.extend(chunk)
                    valid(len(data) <= 800000, "Agent response is too large.")
                obj = json.loads(data)
                valid(isinstance(obj, dict), "Expected an Agent Card or message response.")
                return obj
    except (httpx.HTTPError, ValueError):
        valid(False, "Couldn’t read the outside agent’s response. Check the address.")


def load_card(config, p):
    card = request(config, p.url)
    valid(not card.get("security") and not card.get("authentication"),
          "This agent requires sign-in. Credential storage is unavailable.")
    endpoint = card.get("url")
    valid(check(config, endpoint) == check(config, p.url), "The agent must use the same origin as its card.")
    name = card.get("name")
    valid(isinstance(name, str) and 0 < len(name.strip()) <= 100, "Missing agent name.")
    valid(card.get("preferredTransport", "JSONRPC") == "JSONRPC", "Only JSON-RPC Agent Cards are supported.")
    return dict(name=name, url=p.url, operator=p.operator, endpoint=endpoint,
                description=str(card.get("description", ""))[:1800])


def ask(config, agent, p):
    key = uid()
    message = {"role": "user", "messageId": uid(), "parts": [{"kind": "text", "text": p.prompt}]}
    body = {"jsonrpc": "2.0", "method": "message/send", "id": key, "params": {"message": message}}
    reply = request(config, agent["endpoint"], body)
    valid(reply.get("id") == key and not reply.get("error"), "The outside agent did not confirm this request.")
    result = reply.get("result")
    valid(isinstance(result, dict) and result.get("kind") == "message" and result.get("role") == "agent",
          "Only direct text replies are supported. The agent may have received the message.")
    parts = result.get("parts")
    valid(isinstance(parts, list) and parts and all(isinstance(part, dict) and part.get("kind") == "text"
          and isinstance(part.get("text"), str) for part in parts), "Unsupported reply format.")
    text = "\n".join(p["text"] for p in parts)
    valid(text.strip(), "The agent returned an empty message.")
    return text[:50000]


@action("outside.remove", Edit)
def disconnect(ctx, p):
    agent = ctx.get(p.id, "outside", own=True, version=p.version)
    for item in ctx.all("outsideTurn"):
        if item["agent"] == agent["id"]:
            ctx.remove(item)
    ctx.remove(agent)
