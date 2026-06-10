from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class MarkdownExtraction:
    markdown: str = ""
    status: str = "not_run"
    error: str | None = None
    quality: dict[str, Any] = field(default_factory=dict)


class MarkItDownService:
    """Optional Markdown extraction layer for LLM-friendly document preprocessing."""

    SUPPORTED_FILE_TYPES = {"pdf", "ppt", "pptx", "doc", "docx"}

    def extract_markdown(self, path: Path, *, file_type: str) -> MarkdownExtraction:
        suffix = file_type.lower().lstrip(".")
        if suffix not in self.SUPPORTED_FILE_TYPES:
            return MarkdownExtraction(status="skipped", error=f"Unsupported file type for MarkItDown: {suffix}")
        try:
            markdown = self._convert_local(path)
        except ImportError as exc:
            return MarkdownExtraction(status="unavailable", error=str(exc))
        except Exception as exc:
            return MarkdownExtraction(status="failed", error=str(exc))

        quality = score_markdown_quality(markdown)
        if not quality["is_usable"]:
            return MarkdownExtraction(markdown=markdown, status="empty", error=quality["reason"], quality=quality)
        return MarkdownExtraction(markdown=markdown, status="success", quality=quality)

    def _convert_local(self, path: Path) -> str:
        from markitdown import MarkItDown

        converter = MarkItDown(enable_plugins=False)
        result = converter.convert_local(str(path))
        return str(getattr(result, "text_content", "") or getattr(result, "markdown", "") or "")


def score_markdown_quality(markdown: str) -> dict[str, Any]:
    text = markdown.strip()
    char_count = len(text)
    line_count = len([line for line in text.splitlines() if line.strip()])
    replacement_count = text.count("\ufffd")
    has_structure = any(marker in text for marker in ("#", "-", "|", "*", "##"))
    is_usable = char_count >= 20 and replacement_count <= max(2, char_count // 100)

    if not text:
        reason = "Markdown is empty."
    elif char_count < 20:
        reason = "Markdown is too short."
    elif not is_usable:
        reason = "Markdown contains too many replacement characters."
    else:
        reason = "Markdown looks usable."

    structure_bonus = 0.2 if has_structure else 0.0
    length_score = min(char_count / 2000, 1.0) * 0.7
    replacement_penalty = min(replacement_count / 10, 0.4)
    score = max(0.0, min(1.0, length_score + structure_bonus - replacement_penalty))

    return {
        "score": round(score, 3),
        "char_count": char_count,
        "line_count": line_count,
        "replacement_count": replacement_count,
        "has_structure": has_structure,
        "is_usable": is_usable,
        "reason": reason,
    }
