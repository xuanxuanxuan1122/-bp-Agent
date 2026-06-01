from collections.abc import Iterable


def compact_text(text: str, max_chars: int = 24000) -> str:
    normalized = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if len(normalized) <= max_chars:
        return normalized
    return normalized[:max_chars] + "\n\n[内容过长，已截断用于本次模型分析]"


def join_page_texts(pages: Iterable[dict], max_chars: int = 24000) -> str:
    chunks = []
    for page in pages:
        page_number = page.get("page_number")
        text = page.get("text") or ""
        section = page.get("possible_section") or "unknown"
        chunks.append(f"[第 {page_number} 页 / {section}]\n{text}")
    return compact_text("\n\n".join(chunks), max_chars=max_chars)
