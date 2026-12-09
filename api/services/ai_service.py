import json
import logging
import os
from typing import Any, Dict, List, Optional

from jinja2 import Environment, FileSystemLoader
import requests

import config
from api.repository.config_repository import ConfigDao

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

    def list_models(self) -> List[str]:
        """List available chat/generation models for the configured AI provider."""
        if not self.api_key:
            raise AiConfigError("AI API key is not configured")

        if self.provider == "gemini":
            body = self._request_json(
                "GET",
                GEMINI_API_BASE,
                headers={"x-goog-api-key": self.api_key},
            )
            models = [
                str(m.get("name", "")).removeprefix("models/")
                for m in body.get("models", [])
                if "generateContent" in (m.get("supportedGenerationMethods") or [])
                and m.get("name")
            ]
            return sorted(set(models))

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
            chat_ids = [
                mid for mid in all_ids
                if mid.startswith(("gpt-", "o1", "o3", "o4", "chatgpt-"))
            ]
            return sorted(set(chat_ids or all_ids))
        text_ids = [mid for mid in all_ids if "whisper" not in mid.lower()]
        return sorted(set(text_ids or all_ids))

    def analyze_transaction(
        self,
        transaction: Dict[str, Any],
        mode: str,
        lang: str = "en_US",
    ) -> Dict[str, Any]:
        """Analyze a transaction log to explain it or suggest a SecRule."""
        if not self.api_key:
            raise AiConfigError("AI API key is not configured")

        sanitized = self._sanitize_transaction(transaction)
        prompt = self._build_prompt(sanitized, mode, lang)

        if self.provider == "gemini":
            parsed = self._call_gemini(prompt)
        else:
            parsed = self._call_openai_compatible(OPENAI_COMPATIBLE_URLS[self.provider], prompt)

        return {
            "mode": mode,
            "provider": self.provider,
            "model": self.model,
            "explanation": str(parsed.get("explanation") or "").strip(),
            "secrule": parsed.get("secrule") or None,
        }

    def _call_gemini(self, prompt: str) -> Dict[str, Any]:
        url = f"{GEMINI_API_BASE}/{self.model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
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

    def _call_openai_compatible(self, url: str, prompt: str) -> Dict[str, Any]:
        payload = {
            "model": self.model,
            "temperature": 0.2,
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

    def _request_json(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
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
            raise AiUpstreamError(f"Failed to reach {self.provider} API") from exc

        if response.status_code >= 400:
            logger.error("AI provider (%s) returned HTTP %s", self.provider, response.status_code)
            raise AiUpstreamError(f"{self.provider} API error (HTTP {response.status_code})")

        try:
            return response.json()
        except ValueError as exc:
            raise AiUpstreamError(f"Invalid JSON from {self.provider} API") from exc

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
                            item["value"] = "***"
                        sanitized_headers.append(item)
                    part["headers"] = sanitized_headers
        return cleaned

    @staticmethod
    def _build_prompt(transaction: Dict[str, Any], mode: str, lang: str) -> str:
        language_name = "Portuguese (pt-BR)" if str(lang).startswith("pt") else "English (en-US)"
        tx_json = json.dumps(transaction, ensure_ascii=False, indent=2)
        template_name = PROMPT_TEMPLATES.get(mode)
        if not template_name:
            raise ValueError(f"Unsupported AI analysis mode: {mode}")
        return _AI_JINJA_ENV.get_template(template_name).render(
            language_name=language_name,
            tx_json=tx_json,
        )
