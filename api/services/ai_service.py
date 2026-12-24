import json
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional

from jinja2 import Environment, FileSystemLoader
import requests

import config
from api.repository.config_repository import ConfigDao
from api.repository.seclang_repository import RuleCategoryDao, RuleDao

logger = logging.getLogger(__name__)

DEFAULT_MODELS = {
    "gemini": "gemini-flash-lite-latest",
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
    "suggest_block": 1536,
    "suggest_allow": 1536,
}

RULE_EXPLAIN_TEMPLATE = "explain_rule.j2"
RULE_EXPLAIN_MAX_OUTPUT_TOKENS = 512

APPLY_ERROR_EXPLAIN_TEMPLATE = "explain_apply_error.j2"
APPLY_ERROR_EXPLAIN_MAX_OUTPUT_TOKENS = 768

RULESET_ANALYZE_TEMPLATE = "analyze_ruleset.j2"
RULESET_ANALYZE_MAX_OUTPUT_TOKENS = 4096
PROMPT_MAX_RULESET_RULES = 50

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
            "gemini-flash-lite-latest",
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
        custom_prompt: Optional[str] = None,
        previous_secrule: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Analyze a transaction log to explain it or suggest a SecRule."""
        if not self.api_key:
            raise AiConfigError("AI API key is not configured")

        if mode not in PROMPT_TEMPLATES:
            raise ValueError(f"Unsupported AI analysis mode: {mode}")

        sanitized = self._sanitize_transaction(transaction)
        compact = self._compact_transaction(sanitized)
        is_rule_mode = mode in ("suggest_allow", "suggest_block")
        next_rule_id = self._get_next_custom_rule_id() if is_rule_mode else None
        clean_custom_prompt = (custom_prompt or "").strip() or None if is_rule_mode else None
        clean_previous_secrule = (previous_secrule or "").strip() or None if is_rule_mode else None
        prompt = self._build_prompt(
            compact,
            mode,
            lang,
            next_rule_id=next_rule_id,
            custom_prompt=clean_custom_prompt,
            previous_secrule=clean_previous_secrule,
        )
        max_tokens = MAX_OUTPUT_TOKENS[mode]

        if self.provider == "gemini":
            parsed = self._call_gemini(prompt, max_tokens)
        else:
            parsed = self._call_openai_compatible(OPENAI_COMPATIBLE_URLS[self.provider], prompt, max_tokens)

        suggestions: List[Dict[str, Any]] = []
        raw_suggestions = parsed.get("suggestions")
        if isinstance(raw_suggestions, list):
            for idx, item in enumerate(raw_suggestions[:2]):
                if not isinstance(item, dict):
                    continue
                raw_rule = item.get("secrule") or None
                if not raw_rule:
                    continue
                normalized_rule = self._normalize_secrule_actions(str(raw_rule))
                variant = str(item.get("variant") or ("permissive" if idx == 0 else "specific")).strip().lower()
                if variant not in ("permissive", "specific"):
                    variant = "permissive" if idx == 0 else "specific"
                suggestions.append(
                    {
                        "variant": variant,
                        "title": str(item.get("title") or "").strip(),
                        "description": str(item.get("description") or "").strip(),
                        "secrule": normalized_rule,
                    }
                )

        secrule = parsed.get("secrule") or None
        if secrule:
            secrule = self._normalize_secrule_actions(secrule)
        elif suggestions:
            secrule = suggestions[0]["secrule"]

        if secrule and not suggestions:
            suggestions.append(
                {
                    "variant": "specific",
                    "title": "",
                    "description": "",
                    "secrule": secrule,
                }
            )

        return {
            "mode": mode,
            "provider": self.provider,
            "model": self.model,
            "explanation": str(parsed.get("explanation") or "").strip(),
            "secrule": secrule,
            "suggestions": suggestions,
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

    def explain_apply_error(
        self,
        error_text: str,
        lang: str = "en_US",
    ) -> Dict[str, Any]:
        """Explain a NGINX/ModSecurity configuration validation or apply error."""
        if not self.api_key:
            raise AiConfigError("AI API key is not configured")

        language_name = "Portuguese (pt-BR)" if str(lang).startswith("pt") else "English (en-US)"
        truncated_error = self._truncate(str(error_text or "").strip(), 6000)

        categories_catalog: List[Dict[str, Any]] = []
        try:
            with RuleCategoryDao() as cat_dao:
                cats = (cat_dao.get_all(include_system=True, order_by="seq") or {}).get("data") or []
            cats_sorted = sorted(cats, key=lambda c: (0 if c.get("srctype") == "user" else 1, c.get("seq") or 0))
            for cat in cats_sorted[:60]:
                categories_catalog.append(
                    self._drop_empty(
                        {
                            "_id": cat.get("_id"),
                            "name": cat.get("name"),
                            "phase": cat.get("phase"),
                            "scope": cat.get("scope"),
                            "srctype": cat.get("srctype"),
                        }
                    )
                )
        except Exception as exc:
            logger.warning("Failed to load RuleCategory catalog for AI prompt: %s", type(exc).__name__)

        categories_catalog_json = json.dumps(categories_catalog, ensure_ascii=False, separators=(",", ":"))
        prompt = _AI_JINJA_ENV.get_template(APPLY_ERROR_EXPLAIN_TEMPLATE).render(
            language_name=language_name,
            error_text=truncated_error,
            categories_catalog_json=categories_catalog_json,
        )

        if self.provider == "gemini":
            parsed = self._call_gemini(prompt, APPLY_ERROR_EXPLAIN_MAX_OUTPUT_TOKENS)
        else:
            parsed = self._call_openai_compatible(
                OPENAI_COMPATIBLE_URLS[self.provider],
                prompt,
                APPLY_ERROR_EXPLAIN_MAX_OUTPUT_TOKENS,
            )

        allowed_prefixes = (
            "/rule-categories",
            "/sensors",
            "/services",
            "/upstreams",
            "/certificates",
            "/settings",
        )
        raw_route = str(parsed.get("target_route") or "").strip()
        target_route = raw_route if any(raw_route.startswith(p) for p in allowed_prefixes) else None
        target_label = str(parsed.get("target_label") or "").strip() or None

        return {
            "provider": self.provider,
            "model": self.model,
            "explanation": str(parsed.get("explanation") or "").strip(),
            "target_route": target_route,
            "target_label": target_label,
        }

    def analyze_ruleset(
        self,
        category: Dict[str, Any],
        lang: str = "en_US",
        custom_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Analyze a RuleCategory and its rules to propose ModSecurity v3 improvements."""
        if not self.api_key:
            raise AiConfigError("AI API key is not configured")

        compact = self._compact_category(category)
        clean_custom_prompt = (custom_prompt or "").strip() or None
        prompt = self._build_ruleset_prompt(compact, lang, custom_prompt=clean_custom_prompt)

        if self.provider == "gemini":
            parsed = self._call_gemini(prompt, RULESET_ANALYZE_MAX_OUTPUT_TOKENS)
        else:
            parsed = self._call_openai_compatible(
                OPENAI_COMPATIBLE_URLS[self.provider],
                prompt,
                RULESET_ANALYZE_MAX_OUTPUT_TOKENS,
            )

        raw_findings = parsed.get("findings") if isinstance(parsed.get("findings"), list) else []
        findings: List[Dict[str, Any]] = []
        for item in raw_findings:
            if not isinstance(item, dict):
                continue
            suggested_raw = item.get("suggested_raw") or None
            if suggested_raw:
                suggested_raw = self._normalize_secrule_actions(suggested_raw)
            action = str(item.get("action") or ("modify" if suggested_raw else "none")).strip().lower()
            if action not in ("modify", "delete", "consolidate", "none"):
                action = "modify" if suggested_raw else "none"

            raw_remove = item.get("remove_rule_ids")
            remove_rule_ids: List[Any] = []
            if isinstance(raw_remove, list):
                remove_rule_ids = [rid for rid in raw_remove if rid not in (None, "")]
            if action == "delete" and not remove_rule_ids and item.get("rule_id") not in (None, ""):
                remove_rule_ids = [item.get("rule_id")]

            findings.append(
                {
                    "rule_id": item.get("rule_id"),
                    "action": action,
                    "remove_rule_ids": remove_rule_ids,
                    "severity": str(item.get("severity") or "medium").lower(),
                    "category": str(item.get("category") or "security").lower(),
                    "issue": str(item.get("issue") or "").strip(),
                    "recommendation": str(item.get("recommendation") or "").strip(),
                    "suggested_raw": suggested_raw,
                }
            )

        score = str(parsed.get("score") or "needs_attention").lower()
        if score not in ("good", "needs_attention", "critical"):
            score = "needs_attention"

        return {
            "provider": self.provider,
            "model": self.model,
            "summary": str(parsed.get("summary") or "").strip(),
            "score": score,
            "findings": findings,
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
    def _normalize_secrule_actions(secrule: str) -> str:
        """Fix common AI quoting mistakes in SecRule msg/logdata actions."""
        text = str(secrule or "")
        # Fix `msg: '...'` -> `msg:'...'` (space after colon before opening quote)
        text = re.sub(r"\b(msg|logdata):\s+'", r"\1:'", text)
        # Fix `msg:Some text'` -> `msg:'Some text'` (missing opening single quote)
        text = re.sub(r"\b(msg|logdata):\s*([^'\",\s][^,]*)'", r"\1:'\2'", text)
        return text

    @staticmethod
    def _parse_json_content(text: str) -> Dict[str, Any]:
        cleaned = str(text or "").strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("Expected JSON object from AI provider")
        return parsed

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
        mtls = transaction.get("mtls") if isinstance(transaction.get("mtls"), dict) else {}
        geoip = transaction.get("geoip") if isinstance(transaction.get("geoip"), dict) else {}
        rate_limit = transaction.get("rate_limit") if isinstance(transaction.get("rate_limit"), dict) else {}
        reputation = transaction.get("reputation") if isinstance(transaction.get("reputation"), dict) else {}
        sensor = transaction.get("sensor") if isinstance(transaction.get("sensor"), dict) else {}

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
                "msg": cls._truncate(message.get("message")),
                "match": cls._truncate(message.get("match")),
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
            "mtls": (
                {"enabled": mtls.get("enabled"), "verified": mtls.get("verified")}
                if mtls.get("enabled") is not None
                else None
            ),
            "geoip_action": geoip.get("action"),
            "rate_limit_action": rate_limit.get("action"),
            "sensor_action": sensor.get("action"),
            "reputation": (
                {
                    "action": reputation.get("action"),
                    "score": reputation.get("score"),
                    "trusted": reputation.get("trusted"),
                    "reasons": reputation.get("reasons"),
                }
                if reputation
                else None
            ),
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
        custom_prompt: Optional[str] = None,
        previous_secrule: Optional[str] = None,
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
            custom_prompt=custom_prompt,
            previous_secrule=previous_secrule,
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

    @classmethod
    def _compact_category(cls, category: Dict[str, Any]) -> Dict[str, Any]:
        """Keep only essential category metadata and rule definitions for ruleset review."""
        raw_rules = [r for r in (category.get("rules") or []) if isinstance(r, dict)]
        raw_rules.sort(key=lambda r: (r.get("seq") is None, r.get("seq") if r.get("seq") is not None else 0))
        rules_out: List[Dict[str, Any]] = []
        for rule in raw_rules[:PROMPT_MAX_RULESET_RULES]:
            rules_out.append(
                cls._drop_empty(
                    {
                        "code": rule.get("code") if rule.get("code") not in (None, "") else rule.get("_id"),
                        "seq": rule.get("seq"),
                        "schema_type": rule.get("schema_type"),
                        "phase": rule.get("phase"),
                        "severity": rule.get("severity"),
                        "action": rule.get("action"),
                        "raw": cls._truncate(rule.get("raw"), PROMPT_MAX_RULE_RAW_CHARS),
                    }
                )
            )
        return cls._drop_empty(
            {
                "name": category.get("name"),
                "phase": category.get("phase"),
                "scope": category.get("scope"),
                "srctype": category.get("srctype"),
                "rules": rules_out,
            }
        )

    @staticmethod
    def _build_ruleset_prompt(
        category: Dict[str, Any],
        lang: str,
        custom_prompt: Optional[str] = None,
    ) -> str:
        language_name = "Portuguese (pt-BR)" if str(lang).startswith("pt") else "English (en-US)"
        category_json = json.dumps(category, ensure_ascii=False, separators=(",", ":"))
        return _AI_JINJA_ENV.get_template(RULESET_ANALYZE_TEMPLATE).render(
            language_name=language_name,
            category_json=category_json,
            custom_prompt=custom_prompt,
        )
