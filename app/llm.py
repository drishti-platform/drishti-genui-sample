# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""One model abstraction for the live agent, after sajhamcpserver's LLMProvider / LLMModel design: a provider (how to reach one kind of
service) hands out a model (one id with its settings); the agent only calls ``model.chat(system, messages, tools)``.

Providers: anthropic (Messages API with tools), openai and openai_compatible (Chat Completions with tools: Ollama, LM Studio, OpenRouter,
Groq, vLLM ...), mock (a scripted model that needs no network). HTTP is the standard library's urllib; keys come from the environment
variable named by ``api_key_env`` and never appear in an error or a trace.

The neutral message form the agent keeps (each provider converts it):
  {"role": "user", "text": ...}
  {"role": "assistant", "text": ..., "calls": [{"id", "name", "args"}]}
  {"role": "tool", "results": [{"id", "name", "text", "is_error"}]}"""
from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Optional

from . import redact


class LLMError(Exception):
    """The model service could not answer: the message is safe to show (secrets scrubbed)."""


@dataclass
class Call:
    id: str
    name: str
    args: dict


@dataclass
class Reply:
    text: str = ""
    calls: list[Call] = field(default_factory=list)
    stop: str = ""
    tokens_in: int = 0
    tokens_out: int = 0


@dataclass
class ModelSettings:
    provider: str = "mock"
    model: str = ""
    base_url: str = ""
    api_key_env: str = ""
    max_tokens: int = 4096
    temperature: float = 0.2
    timeout: float = 60.0
    anthropic_version: str = "2023-06-01"


def _base(s: ModelSettings, kind: str) -> str:
    """The service address: model.base_url, else the provider's own from config.yaml (providers.<name>.base_url); no address is written in code."""
    from .config import CONFIG
    b = s.base_url or str(((CONFIG.get("providers") or {}).get(kind) or {}).get("base_url") or "")
    if not b:
        raise LLMError(f"model.base_url: give the address of the {s.provider} service (config.yaml providers.{kind}.base_url has none)")
    return b.rstrip("/")


def http_json(url: str, body: dict, headers: dict, timeout: float) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json", "Accept": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:      # noqa: S310 - the URL is the operator's own configuration
            raw = r.read()
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")[:400]
        except Exception:  # noqa: BLE001
            pass
        raise LLMError(redact.scrub(f"the model service answered HTTP {e.code}: {detail}".strip())) from None
    except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as e:
        raise LLMError(redact.scrub(f"the model service at {url.split('?')[0]} could not be reached: {getattr(e, 'reason', e)}")) from None
    try:
        return json.loads(raw)
    except ValueError:
        raise LLMError("the model service did not answer JSON") from None


class LLMModel:
    def __init__(self, provider: "LLMProvider", s: ModelSettings) -> None:
        self.provider, self.s = provider, s

    @property
    def id(self) -> str:
        return self.s.model

    def chat(self, system: str, messages: list[dict], tools: list[dict]) -> Reply:
        return self.provider.chat(self, system, messages, tools)


class LLMProvider:
    name = ""

    def __init__(self, s: ModelSettings) -> None:
        self.s = s

    def model(self) -> LLMModel:
        return LLMModel(self, self.s)

    def key(self, required: bool) -> str:
        if not self.s.api_key_env:
            if required:
                raise redact.SecretError(f"model.api_key_env: name the environment variable that holds the {self.name} key")
            return ""
        return redact.env_secret(self.s.api_key_env, "model.api_key_env")

    def chat(self, m: LLMModel, system: str, messages: list[dict], tools: list[dict]) -> Reply:
        raise NotImplementedError

    def ping(self) -> dict:
        """Cheap readiness without spending tokens: the settings are complete and the key variable is set. (A model call is never made.)"""
        self.key(self.name in ("anthropic", "openai"))
        return {"ok": True, "detail": "configured"}


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def chat(self, m, system, messages, tools):
        s = self.s
        url = _base(s, "anthropic") + "/v1/messages"
        msgs: list[dict] = []
        for x in messages:
            if x["role"] == "user":
                msgs.append({"role": "user", "content": x["text"]})
            elif x["role"] == "assistant":
                blocks = ([{"type": "text", "text": x["text"]}] if x.get("text") else []) + [
                    {"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["args"]} for c in x.get("calls", [])]
                msgs.append({"role": "assistant", "content": blocks})
            else:
                msgs.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": r["id"], "content": r["text"], "is_error": bool(r.get("is_error"))}
                                                         for r in x["results"]]})
        body: dict[str, Any] = {"model": s.model, "max_tokens": s.max_tokens, "temperature": s.temperature, "system": system, "messages": msgs}
        if tools:
            body["tools"] = [{"name": t["name"], "description": t.get("description", ""), "input_schema": t["inputSchema"]} for t in tools]
        out = http_json(url, body, {"x-api-key": self.key(True), "anthropic-version": s.anthropic_version}, s.timeout)
        text, calls = [], []
        for b in out.get("content") or []:
            if b.get("type") == "text":
                text.append(b.get("text", ""))
            elif b.get("type") == "tool_use":
                calls.append(Call(str(b["id"]), str(b["name"]), b.get("input") or {}))
        u = out.get("usage") or {}
        return Reply("".join(text), calls, str(out.get("stop_reason", "")), int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0)))


class OpenAIProvider(LLMProvider):
    """Chat Completions with tools; ``openai`` needs a key, ``openai_compatible`` (Ollama, LM Studio, OpenRouter, Groq, vLLM) takes one only if named."""
    name = "openai"

    def chat(self, m, system, messages, tools):
        s = self.s
        base = _base(s, "openai")
        msgs: list[dict] = [{"role": "system", "content": system}]
        for x in messages:
            if x["role"] == "user":
                msgs.append({"role": "user", "content": x["text"]})
            elif x["role"] == "assistant":
                a: dict[str, Any] = {"role": "assistant", "content": x.get("text") or None}
                if x.get("calls"):
                    a["tool_calls"] = [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": json.dumps(c["args"])}} for c in x["calls"]]
                msgs.append(a)
            else:
                msgs.extend({"role": "tool", "tool_call_id": r["id"], "content": r["text"]} for r in x["results"])
        body: dict[str, Any] = {"model": s.model, "messages": msgs, "temperature": s.temperature}
        body["max_completion_tokens" if self.name == "openai" else "max_tokens"] = s.max_tokens
        if tools:
            body["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""), "parameters": t["inputSchema"]}} for t in tools]
        key = self.key(self.name == "openai")
        out = http_json(base + "/chat/completions", body, {"Authorization": "Bearer " + key} if key else {}, s.timeout)
        ch = (out.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        calls = []
        for c in msg.get("tool_calls") or []:
            fn = c.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = {"_unparsed": str(fn.get("arguments"))[:200]}
            calls.append(Call(str(c.get("id") or f"call_{len(calls)}"), str(fn.get("name", "")), args if isinstance(args, dict) else {}))
        u = out.get("usage") or {}
        return Reply(msg.get("content") or "", calls, str(ch.get("finish_reason", "")), int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0)))


class OpenAICompatibleProvider(OpenAIProvider):
    name = "openai_compatible"


class MockProvider(LLMProvider):
    """A scripted model with no network: looks at the data once, then says plainly that it is a mock. For wiring checks; it cannot compose a Sutra."""
    name = "mock"

    def chat(self, m, system, messages, tools):
        have = {t["name"] for t in tools}
        done = sum(1 for x in messages if x["role"] == "tool")
        q = next((x["text"] for x in messages if x["role"] == "user"), "")
        if done == 0 and "describe_data" in have:
            return Reply("Looking at the data first.", [Call("mock-1", "describe_data", {"query": q[:60], "limit": 5})], "tool_use", 10, 10)
        return Reply("The mock model cannot write a Sutra. Set model.provider (anthropic, openai, openai_compatible) in config.yaml for a real one.", [], "end_turn", 10, 10)


PROVIDERS = {"anthropic": AnthropicProvider, "openai": OpenAIProvider, "openai_compatible": OpenAICompatibleProvider, "mock": MockProvider}


def settings_from(cfg: dict) -> ModelSettings:
    c = cfg or {}
    prov = str(c.get("provider") or "mock")
    if prov not in PROVIDERS:
        raise ValueError(f"model.provider: '{prov}' is not one of {', '.join(PROVIDERS)}")
    default = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-5", "openai_compatible": "llama3.1", "mock": "mock"}[prov]
    return ModelSettings(provider=prov, model=str(c.get("model") or default), base_url=str(c.get("base_url") or ""), api_key_env=str(c.get("api_key_env") or ""),
                         max_tokens=int(c.get("max_tokens") or 4096), temperature=float(c.get("temperature", 0.2)), timeout=float(c.get("timeout") or 60))


def build(cfg: dict) -> LLMModel:
    s = settings_from(cfg)
    return PROVIDERS[s.provider](s).model()
