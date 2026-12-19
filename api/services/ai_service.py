import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

from jinja2 import Environment, FileSystemLoader
import requests

import config
from api.repository.config_repository import ConfigDao
from api.repository.seclang_repository import RuleDao

logger = logging.getLogger(__name__)

DEFAULT_MODELS = {
    "gemini": "gemini-2.5-flash",
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-4o-mini",
}

OPENAI_COMPATIBLE_URLS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
}

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

PROMPT_TEMPLATES = {
    "explain": "explain.j2",
    "suggest_block": "suggest_block.j2",
    "suggest_allow": "suggest_allow.j2",
}

# Output token caps per mode: shorter generations return faster.
MAX_OUTPUT_TOKENS = {
    "explain": 320,
    "suggest_block": 768,
    "suggest_allow": 768,
}

RULE_EXPLAIN_TEMPLATE = "explain_rule.j2"
RULE_EXPLAIN_MAX_OUTPUT_TOKENS = 512

# Only these request headers are sent to the AI provider (allowlist).
PROMPT_REQUEST_HEADERS = {"host", "user-agent", "content-type", "referer", "origin", "accept"}
PROMPT_MAX_FIELD_CHARS = 500
PROMPT_MAX_BODY_CHARS = 1000
PROMPT_MAX_RULE_RAW_CHARS = 3000


def _get_ai_templates_dir() -> str:
    configured = os.path.join(config.APP_BASE, "engine", "templates", "ai")
    if os.path.isdir(configured):
        return configured
    return os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "engine", "templates", "ai")
    )


_AI_JINJA_ENV = Environment(
    loader=FileSystemLoader(_get_ai_templates_dir()),
    autoescape=False,
)


class AiConfigError(Exception):
    """Raised when AI provider credentials are not configured."""


class AiUpstreamError(Exception):
    """Raised when the AI provider API returns an error or invalid payload."""


class AiService:
    """Service for analyzing Threat Detection logs via Gemini, Groq Cloud, or OpenAI."""

    def __init__(
        self,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 30,
    ) -> None:
        db_ai: Dict[str, Any] = {}
        if provider is None or api_key is None or model is None:
            try:
                with ConfigDao() as config_dao:
                    active = config_dao.get_active() or {}
                    db_ai = active.get("ai") or {}
            except Exception as exc:
                logger.warning("Failed to load AI settings from ConfigDao: %s", type(exc).__name__)

        resolved_provider = provider if provider is not None else (db_ai.get("provider") or "gemini")
        self.provider = str(resolved_provider).strip().lower()
        if self.provider not in DEFAULT_MODELS:
            self.provider = "gemini"

        resolved_key = api_key if api_key is not None else db_ai.get("api_key")
        resolved_model = model if model is not None else db_ai.get("model")

        self.api_key = str(resolved_key or "").strip()
        self.model = str(resolved_model or "").strip() or DEFAULT_MODELS[self.provider]
        self.timeout = timeout

    PREFERRED_MODELS = {
        "gemini": [
            "gemini-2.5-flash-lite",
            "gemini-2.5-flash",
            "gemini-2.0-flash-lite",
            "gemini-2.0-flash",
            "gemini-1.5-flash",
            "gemini-2.5-pro",
        ],
        "groq": [
            "llama-3.1-8b-instant",
            "llama-3.3-70b-versatile",
            "gemma2-9b-it",
            "mixtral-8x7b-32768",
        ],
        "openai": [
            "gpt-4.1-nano",
            "gpt-4.1-mini",
            "gpt-4o-mini",
            "o4-mini",
            "o3-mini",
            "gpt-4.1",
            "gpt-4o",
        ],
    }

    @staticmethod
    def _prioritize_models(models: List[str], preferred: List[str]) -> List[str]:
        unique = sorted(set(models))
        rank = {name: idx for idx, name in enumerate(preferred)}
        return sorted(unique, key=lambda m: (rank.get(m, len(preferred)), m))

    def list_models(self) -> List[str]:
        """List valid text/JSON-capable models, prioritizing lightweight fast ones."""
        if not self.api_key:
            raise AiConfigError("AI API key is not configured")

        if self.provider == "gemini":
            body = self._request_json(
                "GET",
                GEMINI_API_BASE,
                headers={"x-goog-api-key": self.api_key},
            )
            excluded = (
                "image",
                "tts",
                "audio",
                "robotics",
                "computer-use",
                "embedding",
                "aqa",
                "deep-research",
                "customtools",
            )
            models = [
                str(m.get("name", "")).removeprefix("models/")
                for m in body.get("models", [])
                if "generateContent" in (m.get("supportedGenerationMethods") or [])
                and m.get("name")
                and str(m.get("name", "")).removeprefix("models/").startswith("gemini-")
                and not any(tag in str(m.get("name", "")).lower() for tag in excluded)
            ]
            return self._prioritize_models(models, self.PREFERRED_MODELS["gemini"])

        models_url = (
            "https://api.groq.com/openai/v1/models"
            if self.provider == "groq"
            else "https://api.openai.com/v1/models"
        )
        body = self._request_json(
            "GET",
            models_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        all_ids = [str(m.get("id", "")) for m in body.get("data", []) if m.get("id")]
        if self.provider == "openai":
            excluded_openai = ("audio", "realtime", "transcribe", "tts", "search", "image", "instruct", "embedding")
            chat_ids = [
                mid for mid in all_ids
                if mid.startswith(("gpt-", "o1", "o3", "o4", "chatgpt-"))
                and not any(tag in mid.lower() for tag in excluded_openai)
            ]
            return self._prioritize_models(chat_ids or all_ids, self.PREFERRED_MODELS["openai"])

        excluded_groq = ("whisper", "tts", "guard", "safeguard")
        text_ids = [mid for mid in all_ids if not any(tag in mid.lower() for tag in excluded_groq)]
        return self._prioritize_models(text_ids or all_ids, self.PREFERRED_MODELS["groq"])

    def analyze_transaction(
        self,
        transaction: Dict[str, Any],
        mode: str,
        lang: str = "en_US",
    ) -> Dict[str, Any]:
        """Analyze a transaction log to explain it or suggest a SecRule."""
        if not self.api_key:
            raise AiConfigError("AI API key is not configured")

        if mode not in PROMPT_TEMPLATES:
            raise ValueError(f"Unsupported AI analysis mode: {mode}")

        sanitized = self._sanitize_transaction(transaction)
        compact = self._compact_transaction(sanitized)
        next_rule_id = (
            self._get_next_custom_rule_id()
            if mode in ("suggest_allow", "suggest_block")
            else None
        )
        prompt = self._build_prompt(compact, mode, lang, next_rule_id=next_rule_id)
        max_tokens = MAX_OUTPUT_TOKENS[mode]

        if self.provider == "gemini":
            parsed = self._call_gemini(prompt, max_tokens)
        else:
            parsed = self._call_openai_compatible(OPENAI_COMPATIBLE_URLS[self.provider], prompt, max_tokens)

        return {
            "mode": mode,
            "provider": self.provider,
            "model": self.model,
            "explanation": str(parsed.get("explanation") or "").strip(),
            "secrule": parsed.get("secrule") or None,
        }

    def explain_rule(
        self,
        rule: Dict[str, Any],
        lang: str = "en_US",
    ) -> Dict[str, Any]:
        """Explain a ModSecurity / SecLang security rule using the configured AI provider."""
        if not self.api_key:
            raise AiConfigError("AI API key is not configured")

        compact = self._compact_rule(rule)
        prompt = self._build_rule_prompt(compact, lang)

        if self.provider == "gemini":
            parsed = self._call_gemini(prompt, RULE_EXPLAIN_MAX_OUTPUT_TOKENS)
        else:
            parsed = self._call_openai_compatible(
                OPENAI_COMPATIBLE_URLS[self.provider],
                prompt,
                RULE_EXPLAIN_MAX_OUTPUT_TOKENS,
            )

        return {
            "provider": self.provider,
            "model": self.model,
            "explanation": str(parsed.get("explanation") or "").strip(),
        }

    def _call_gemini(self, prompt: str, max_tokens: int) -> Dict[str, Any]:
        url = f"{GEMINI_API_BASE}/{self.model}:generateContent"
        generation_config: Dict[str, Any] = {
            "temperature": 0.2,
            "responseMimeType": "application/json",
            "maxOutputTokens": max_tokens,
        }
        # Gemini 2.5 Flash/Flash-Lite allow disabling thinking, which removes most of
        # the latency; 2.5 Pro does not accept a zero budget, older models lack thinking.
        if self.model.startswith("gemini-2.5-flash"):
            generation_config["thinkingConfig"] = {"thinkingBudget": 0}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": generation_config,
        }
        body = self._request_json(
            "POST",
            url,
            headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
            payload=payload,
        )
        try:
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            return self._parse_json_content(text)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.error("Unexpected Gemini response structure")
            raise AiUpstreamError("Invalid response from Gemini API") from exc

    def _call_openai_compatible(self, url: str, prompt: str, max_tokens: int) -> Dict[str, Any]:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_completion_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "You are a senior WAF/ModSecurity v3 (OWASP CRS) security analyst. Always reply with a valid JSON object.",
                },
                {"role": "user", "content": prompt},
            ],
        }
        body = self._request_json(
            "POST",
            url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            payload=payload,
        )
        try:
            text = body["choices"][0]["message"]["content"]
            return self._parse_json_content(text)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.error("Unexpected %s response structure", self.provider)
            raise AiUpstreamError(f"Invalid response from {self.provider} API") from exc

    TRANSIENT_STATUS_CODES = (429, 502, 503, 504)

    def _request_json(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        payload: Optional[Dict[str, Any]] = None,
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        last_status: Optional[int] = None
        last_detail = ""
        for attempt in range(max_retries + 1):
            try:
                response = requests.request(
                    method,
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                logger.error("AI provider (%s) request failed: %s", self.provider, type(exc).__name__)
                if attempt < max_retries:
                    time.sleep(attempt + 1)
                    continue
                raise AiUpstreamError(f"Failed to reach {self.provider} API") from exc

            if response.status_code < 400:
                try:
                    return response.json()
                except ValueError as exc:
                    raise AiUpstreamError(f"Invalid JSON from {self.provider} API") from exc

            last_status = response.status_code
            try:
                err_body = response.json()
                last_detail = str(err_body.get("error", {}).get("message") or "")[:200]
            except ValueError:
                last_detail = ""

            logger.warning(
                "AI provider (%s) returned HTTP %s (attempt %s/%s)",
                self.provider,
                last_status,
                attempt + 1,
                max_retries + 1,
            )
            if last_status in self.TRANSIENT_STATUS_CODES and attempt < max_retries:
                time.sleep(attempt + 1)
                continue
            break

        suffix = f": {last_detail}" if last_detail else ""
        raise AiUpstreamError(f"{self.provider} API error (HTTP {last_status}){suffix}")

    @staticmethod
    def _parse_json_content(text: str) -> Dict[str, Any]:
        cleaned = str(text or "").strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
        return json.loads(cleaned)

    @staticmethod
    def _sanitize_transaction(transaction: Dict[str, Any]) -> Dict[str, Any]:
        """Remove sensitive headers and raw certificates before external transmission."""
        cleaned = json.loads(json.dumps(transaction, default=str))
        http_section = cleaned.get("http")
        if isinstance(http_section, dict):
            for direction in ("request", "response"):
                part = http_section.get(direction)
                if isinstance(part, dict) and isinstance(part.get("headers"), list):
                    sanitized_headers = []
                    for header in part["headers"]:
                        if not isinstance(header, dict):
                            continue
                        item = {k: v for k, v in header.items() if k != "certificate"}
                        name = str(item.get("name") or "").lower()
                        if name in config.MASKED_HEADERS_SET:
                            for field in ("content", "value"):
                                if field in item:
                                    item[field] = "***"
                        sanitized_headers.append(item)
                    part["headers"] = sanitized_headers
        return cleaned

    @staticmethod
    def _truncate(value: Any, limit: int = PROMPT_MAX_FIELD_CHARS) -> Any:
        if isinstance(value, str) and len(value) > limit:
            return value[:limit] + "...[truncated]"
        return value

    @classmethod
    def _compact_transaction(cls, transaction: Dict[str, Any]) -> Dict[str, Any]:
        """Keep only the fields relevant for analysis to reduce prompt tokens."""
        http_section = transaction.get("http") if isinstance(transaction.get("http"), dict) else {}
        request = http_section.get("request") if isinstance(http_section.get("request"), dict) else {}
        response = http_section.get("response") if isinstance(http_section.get("response"), dict) else {}
        source = transaction.get("source") if isinstance(transaction.get("source"), dict) else {}
        geo = source.get("geo") if isinstance(source.get("geo"), dict) else {}
        audit = transaction.get("audit") if isinstance(transaction.get("audit"), dict) else {}

        headers = {}
        for header in request.get("headers") or []:
            if not isinstance(header, dict):
                continue
            name = str(header.get("name") or "")
            if name.lower() in PROMPT_REQUEST_HEADERS:
                headers[name] = cls._truncate(header.get("content", header.get("value")))

        matched_rules = []
        for message in audit.get("messages") or []:
            if not isinstance(message, dict):
                continue
            matched_rules.append({
                "id": message.get("ruleId") or message.get("rule_code"),
                "msg": cls._truncate(message.get("message") or message.get("match")),
                "data": cls._truncate(message.get("data")),
                "severity": message.get("severity"),
            })

        waf_mode = audit.get("mode") or transaction.get("audit_mode")
        compact = {
            "action": transaction.get("action"),
            "blocked_by": transaction.get("blocked_by"),
            "waf_mode": waf_mode,
            "is_interrupted": audit.get("is_interrupted"),
            "score": transaction.get("score"),
            "route": transaction.get("route_name"),
            "source_ip": source.get("ip"),
            "country": geo.get("country"),
            "request": {
                "method": request.get("method"),
                "uri": cls._truncate(request.get("uri"), PROMPT_MAX_BODY_CHARS),
                "headers": headers,
                "body": cls._truncate(request.get("body"), PROMPT_MAX_BODY_CHARS),
            },
            "status_code": response.get("status_code"),
            "matched_rules": matched_rules,
        }
        return cls._drop_empty(compact)

    @classmethod
    def _drop_empty(cls, value: Any) -> Any:
        if isinstance(value, dict):
            cleaned = {k: cls._drop_empty(v) for k, v in value.items()}
            return {k: v for k, v in cleaned.items() if v not in (None, "", [], {})}
        if isinstance(value, list):
            return [cls._drop_empty(v) for v in value]
        return value

    @staticmethod
    def _get_next_custom_rule_id() -> int:
        with RuleDao() as rule_dao:
            return rule_dao.get_next_custom_code()

    @staticmethod
    def _build_prompt(
        transaction: Dict[str, Any],
        mode: str,
        lang: str,
        next_rule_id: Optional[int] = None,
    ) -> str:
        language_name = "Portuguese (pt-BR)" if str(lang).startswith("pt") else "English (en-US)"
        tx_json = json.dumps(transaction, ensure_ascii=False, separators=(",", ":"))
        template_name = PROMPT_TEMPLATES.get(mode)
        if not template_name:
            raise ValueError(f"Unsupported AI analysis mode: {mode}")
        return _AI_JINJA_ENV.get_template(template_name).render(
            language_name=language_name,
            tx_json=tx_json,
            next_rule_id=next_rule_id,
        )

    @classmethod
    def _compact_rule(cls, rule: Dict[str, Any]) -> Dict[str, Any]:
        """Keep only the rule fields relevant for explanation."""
        compact = {
            "code": rule.get("code") if rule.get("code") not in (None, "") else rule.get("_id"),
            "schema_type": rule.get("schema_type"),
            "action": rule.get("action"),
            "phase": rule.get("phase"),
            "severity": rule.get("severity"),
            "msg": cls._truncate(rule.get("msg"), PROMPT_MAX_FIELD_CHARS),
            "comment": cls._truncate(rule.get("comment"), PROMPT_MAX_FIELD_CHARS),
            "scope": rule.get("scope"),
            "condition": cls._truncate(rule.get("condition"), PROMPT_MAX_FIELD_CHARS),
            "tags": rule.get("tags"),
            "logging": rule.get("logging"),
            "auditLog": rule.get("auditLog"),
            "raw": cls._truncate(rule.get("raw"), PROMPT_MAX_RULE_RAW_CHARS),
        }
        return cls._drop_empty(compact)

    @staticmethod
    def _build_rule_prompt(rule: Dict[str, Any], lang: str) -> str:
        language_name = "Portuguese (pt-BR)" if str(lang).startswith("pt") else "English (en-US)"
        rule_json = json.dumps(rule, ensure_ascii=False, separators=(",", ":"))
        return _AI_JINJA_ENV.get_template(RULE_EXPLAIN_TEMPLATE).render(
            language_name=language_name,
            rule_json=rule_json,
        )
