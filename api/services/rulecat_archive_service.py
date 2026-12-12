import io
import os
import re
import tempfile
import zipfile
from typing import Any, Dict, List, Optional, Tuple

from engine.seclang.seclang_parser import RuleSetParser

MAX_ZIP_BYTES = 10 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 20 * 1024 * 1024
FROM_FILE_REGEX = re.compile(r"@(?:pmFromFile|ipMatchFromFile|pmf)\s+([^\s\"']+)", re.IGNORECASE)


class RulecatArchiveError(Exception):
    """Raised when exporting or importing a SecLang rule category archive fails."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class RulecatArchiveService:
    """Exports and imports NXGuard rule categories as SecLang .zip archives."""

    @staticmethod
    def _safe_slug(name: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", str(name or "category").strip()).strip("-._")
        return cleaned or "category"

    @staticmethod
    def _safe_conf_filename(category: Dict[str, Any]) -> str:
        raw_file = os.path.basename(str(category.get("file") or "").strip())
        if raw_file and raw_file.endswith(".conf"):
            return raw_file
        slug = RulecatArchiveService._safe_slug(category.get("name") or category.get("_id") or "category")
        return f"{slug}.conf"

    @staticmethod
    def _extract_attachment_filename(raw_rule: str, fallback_name: str) -> str:
        match = FROM_FILE_REGEX.search(raw_rule or "")
        if match:
            candidate = os.path.basename(match.group(1).strip())
            if candidate and candidate not in (".", ".."):
                return candidate
        return fallback_name

    @classmethod
    def export_category_zip(cls, category: Dict[str, Any]) -> Tuple[bytes, str]:
        """Builds an in-memory .zip containing the category .conf and any referenced .data files."""
        conf_filename = cls._safe_conf_filename(category)
        zip_slug = cls._safe_slug(os.path.splitext(conf_filename)[0] or category.get("name") or "category")
        zip_filename = f"{zip_slug}.zip"

        rules: List[Dict[str, Any]] = category.get("rules") or []
        header_lines = [
            "# NXGuard RuleCategory SecLang Export",
            f"# Name: {category.get('name') or ''}",
            f"# Phase: {category.get('phase') or 2}",
            f"# Scope: {category.get('scope') or 'request'}",
        ]
        if category.get("seq") is not None:
            header_lines.append(f"# Seq: {category.get('seq')}")

        rule_blocks: List[str] = []
        attachments: Dict[str, str] = {}

        for idx, rule in enumerate(rules, 1):
            if not isinstance(rule, dict):
                continue
            raw_text = str(rule.get("raw") or "").strip()
            if raw_text:
                rule_blocks.append(raw_text)

            attachment_content = rule.get("attachment")
            if attachment_content is not None and str(attachment_content) != "":
                fallback = f"rule-{rule.get('code') or rule.get('_id') or idx}.data"
                att_filename = cls._extract_attachment_filename(raw_text, fallback)
                attachments[att_filename] = str(attachment_content)

        conf_content = "\n".join(header_lines) + "\n\n"
        if rule_blocks:
            conf_content += "\n\n".join(rule_blocks) + "\n"

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(conf_filename, conf_content.encode("utf-8"))
            for att_name, att_body in attachments.items():
                zf.writestr(att_name, att_body.encode("utf-8"))

        return buf.getvalue(), zip_filename

    @staticmethod
    def _validate_zip_member(member_name: str) -> Optional[str]:
        normalized = member_name.replace("\\", "/").strip()
        if not normalized or normalized.endswith("/"):
            return None
        if normalized.startswith("/") or normalized.startswith(".."):
            raise RulecatArchiveError("INVALID_ARCHIVE_PATH", "Unsafe archive entry path")
        parts = [p for p in normalized.split("/") if p not in ("", ".")]
        if any(p == ".." for p in parts):
            raise RulecatArchiveError("INVALID_ARCHIVE_PATH", "Unsafe archive entry path")
        return os.path.join(*parts) if parts else None

    @staticmethod
    def _parse_header_metadata(conf_text: str) -> Dict[str, Any]:
        meta: Dict[str, Any] = {}
        for line in conf_text.splitlines():
            stripped = line.strip()
            if not stripped.startswith("#"):
                break
            content = stripped.lstrip("#").strip()
            if content.lower().startswith("name:"):
                meta["name"] = content.split(":", 1)[1].strip()
            elif content.lower().startswith("phase:"):
                val = content.split(":", 1)[1].strip()
                if val.isdigit():
                    meta["phase"] = int(val)
            elif content.lower().startswith("scope:"):
                val = content.split(":", 1)[1].strip().lower()
                if val in ("request", "response"):
                    meta["scope"] = val
            elif content.lower().startswith("seq:"):
                val = content.split(":", 1)[1].strip()
                if val.isdigit():
                    meta["seq"] = int(val)
        return meta

    @classmethod
    def parse_category_zip(cls, zip_bytes: bytes) -> Dict[str, Any]:
        """Parses an uploaded SecLang .zip archive into category metadata and rules."""
        if not zip_bytes:
            raise RulecatArchiveError("EMPTY_FILE", "Uploaded archive is empty")
        if len(zip_bytes) > MAX_ZIP_BYTES:
            raise RulecatArchiveError("ARCHIVE_TOO_LARGE", "Archive exceeds 10 MB limit")

        try:
            zf = zipfile.ZipFile(io.BytesIO(zip_bytes), mode="r")
        except zipfile.BadZipFile as exc:
            raise RulecatArchiveError("INVALID_ZIP", "Uploaded file is not a valid ZIP archive") from exc

        with zf, tempfile.TemporaryDirectory() as tmpdir:
            total_size = 0
            conf_rel_paths: List[str] = []

            for info in zf.infolist():
                safe_rel = cls._validate_zip_member(info.filename)
                if not safe_rel:
                    continue
                total_size += info.file_size
                if total_size > MAX_UNCOMPRESSED_BYTES:
                    raise RulecatArchiveError("ARCHIVE_TOO_LARGE", "Uncompressed archive exceeds 20 MB limit")

                dest_path = os.path.abspath(os.path.join(tmpdir, safe_rel))
                if not dest_path.startswith(os.path.abspath(tmpdir) + os.sep):
                    raise RulecatArchiveError("INVALID_ARCHIVE_PATH", "Unsafe archive entry path")

                os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                with zf.open(info, "r") as src, open(dest_path, "wb") as dst:
                    dst.write(src.read())

                if safe_rel.lower().endswith(".conf"):
                    conf_rel_paths.append(safe_rel)

            if not conf_rel_paths:
                raise RulecatArchiveError("NO_CONF_FILE", "No .conf SecLang file found inside archive")

            # Prefer top-level .conf file if multiple exist
            conf_rel_paths.sort(key=lambda p: (p.count(os.sep), p))
            primary_conf_rel = conf_rel_paths[0]
            conf_full_path = os.path.join(tmpdir, primary_conf_rel)
            conf_base_dir = os.path.dirname(conf_full_path)
            conf_basename = os.path.basename(conf_full_path)

            with open(conf_full_path, "r", encoding="utf-8", errors="replace") as f:
                conf_text = f.read()

            meta = cls._parse_header_metadata(conf_text)
            if not meta.get("name"):
                meta["name"] = os.path.splitext(conf_basename)[0]
            meta["file"] = conf_basename

            try:
                parsed_rules = RuleSetParser().load(conf_basename, base_path=conf_base_dir)
            except FileNotFoundError as exc:
                raise RulecatArchiveError("MISSING_ATTACHMENT", f"Referenced data file not found: {exc.filename}") from exc
            except Exception as exc:
                raise RulecatArchiveError("PARSE_FAILED", f"Failed to parse SecLang file: {exc}") from exc

            serialized_rules: List[Dict[str, Any]] = []
            for idx, r in enumerate(parsed_rules, 1):
                rule_dict = dict(r)
                code = rule_dict.get("code")
                if code is not None:
                    rule_dict["_id"] = str(code)
                elif not rule_dict.get("_id"):
                    rule_dict["_id"] = f"rule-{idx}"
                rule_dict.setdefault("seq", idx)
                serialized_rules.append(rule_dict)

            return {
                "name": meta.get("name"),
                "file": meta.get("file"),
                "phase": meta.get("phase", 2),
                "scope": meta.get("scope", "request"),
                "seq": meta.get("seq"),
                "rules": serialized_rules,
            }
