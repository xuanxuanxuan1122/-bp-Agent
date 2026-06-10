from pathlib import Path

import fitz
from docx import Document
from pptx import Presentation
from sqlalchemy.orm import Session

from app.schemas.file_schema import ParsedFile, ParsedPage
from app.services.converted_file_service import ConvertedFileService
from app.services.markitdown_service import MarkItDownService
from app.storage.models import FileAsset


SECTION_KEYWORDS = {
    "cover": ["项目名称", "logo", "融资计划", "联系方式", "BP", "商业计划书"],
    "problem": ["痛点", "问题", "现状", "需求", "挑战"],
    "solution": ["解决方案", "产品", "方案", "平台", "系统", "服务"],
    "market": ["市场规模", "行业趋势", "TAM", "SAM", "SOM", "市场"],
    "business_model": ["收入", "收费", "价格", "盈利模式", "商业模式"],
    "competition": ["竞品", "竞争", "对比", "优势", "差异化"],
    "team": ["创始人", "核心团队", "团队", "顾问"],
    "financing": ["融资", "资金用途", "估值", "出让股份"],
    "milestone": ["进展", "客户", "数据", "计划", "里程碑"],
}


class FileParseService:
    PARSE_METHODS = {
        "pdf": "pymupdf",
        "ppt": "python-pptx",
        "pptx": "python-pptx",
        "doc": "python-docx",
        "docx": "python-docx",
    }

    def parse_file(self, db: Session, *, file_id: str, user_id: str) -> FileAsset:
        file_asset = self._get_file(db, file_id=file_id, user_id=user_id)
        file_asset.parse_status = "parsing"
        file_asset.error_message = None
        db.commit()

        try:
            parsed = self._parse_by_type(file_asset)
            if parsed.markdown_parse_status == "success" and parsed.full_markdown.strip():
                converted = ConvertedFileService().save_markdown(
                    db,
                    source_file=file_asset,
                    markdown=parsed.full_markdown,
                    meta={
                        "parse_method": parsed.parse_method,
                        "markdown_quality": parsed.markdown_quality,
                        "original_name": file_asset.original_name,
                    },
                )
                parsed = parsed.model_copy(
                    update={
                        "converted_file_id": converted.id,
                        "converted_storage_url": converted.storage_url,
                    }
                )
            file_asset.parse_status = "success"
            file_asset.parsed_text = parsed.full_text
            file_asset.parsed_json = parsed.model_dump()
        except Exception as exc:
            file_asset.parse_status = "failed"
            file_asset.error_message = str(exc)
        db.commit()
        db.refresh(file_asset)
        return file_asset

    def _get_file(self, db: Session, *, file_id: str, user_id: str) -> FileAsset:
        file_asset = db.get(FileAsset, file_id)
        if file_asset is None or file_asset.user_id != user_id:
            raise ValueError("File not found.")
        return file_asset

    def _parse_by_type(self, file_asset: FileAsset) -> ParsedFile:
        if not file_asset.storage_url:
            raise ValueError("File storage path is empty.")
        path = Path(file_asset.storage_url)
        suffix = (file_asset.file_type or path.suffix.lstrip(".")).lower()
        if suffix == "pdf":
            pages = self._parse_pdf(path)
        elif suffix in {"ppt", "pptx"}:
            pages = self._parse_pptx(path)
        elif suffix in {"doc", "docx"}:
            pages = self._parse_docx(path)
        else:
            raise ValueError(f"Unsupported file type: {suffix}")
        full_text = "\n\n".join(page.text for page in pages)
        markdown = MarkItDownService().extract_markdown(path, file_type=suffix)
        base_method = self.PARSE_METHODS.get(suffix, suffix)
        parse_method = f"{base_method}+markitdown" if markdown.status == "success" else base_method
        return ParsedFile(
            file_id=file_asset.id,
            file_name=file_asset.original_name or path.name,
            file_type=suffix,
            parse_status="success",
            page_count=len(pages),
            pages=pages,
            full_text=full_text,
            full_markdown=markdown.markdown,
            parse_method=parse_method,
            markdown_parse_status=markdown.status,
            markdown_error=markdown.error,
            markdown_quality=markdown.quality,
        )

    def _parse_pdf(self, path: Path) -> list[ParsedPage]:
        pages: list[ParsedPage] = []
        with fitz.open(path) as doc:
            for index, page in enumerate(doc, start=1):
                text = page.get_text("text").strip()
                pages.append(
                    ParsedPage(page_number=index, text=text, possible_section=detect_possible_section(text, index))
                )
        return pages

    def _parse_pptx(self, path: Path) -> list[ParsedPage]:
        presentation = Presentation(str(path))
        pages: list[ParsedPage] = []
        for index, slide in enumerate(presentation.slides, start=1):
            texts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    texts.append(shape.text.strip())
            text = "\n".join(part for part in texts if part)
            pages.append(ParsedPage(page_number=index, text=text, possible_section=detect_possible_section(text, index)))
        return pages

    def _parse_docx(self, path: Path) -> list[ParsedPage]:
        doc = Document(str(path))
        paragraphs = [paragraph.text.strip() for paragraph in doc.paragraphs if paragraph.text.strip()]
        if not paragraphs:
            return [ParsedPage(page_number=1, text="", possible_section="unknown")]
        pages: list[ParsedPage] = []
        chunk_size = 10
        for offset in range(0, len(paragraphs), chunk_size):
            chunk = "\n".join(paragraphs[offset : offset + chunk_size])
            page_number = len(pages) + 1
            pages.append(
                ParsedPage(page_number=page_number, text=chunk, possible_section=detect_possible_section(chunk, page_number))
            )
        return pages


def detect_possible_section(text: str, page_number: int | None = None) -> str:
    if page_number == 1:
        return "cover"
    lowered = text.lower()
    for section, keywords in SECTION_KEYWORDS.items():
        if any(keyword.lower() in lowered for keyword in keywords):
            return section
    return "unknown"
