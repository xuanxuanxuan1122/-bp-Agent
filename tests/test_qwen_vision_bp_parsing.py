import fitz

from app.services.file_parse_service import FileParseService
from app.services.qwen_vision_service import QwenVisionService, VisionPageAnalysis, VisionPageRoute, infer_page_type


def test_qwen_vision_route_selects_plus_for_market_chart(monkeypatch):
    monkeypatch.setenv("QWEN_API_KEY", "test-key")
    service = QwenVisionService()

    route = service.route_page(
        native_text="市场规模 TAM SAM SOM",
        image_count=1,
        possible_section="market",
        page_number=3,
    )

    assert route.needs_vision is True
    assert route.page_type == "market_chart"
    assert route.model_role == "plus"


def test_infer_page_type_keeps_contract_and_certificate_separate():
    assert infer_page_type(native_text="资质证书 专利 认证", possible_section=None, page_number=8) == "certificate"
    assert infer_page_type(native_text="采购合同 订单", possible_section=None, page_number=9) == "contract_or_order"


def test_pdf_parse_merges_qwen_vision_text_into_page_context(tmp_path, monkeypatch):
    pdf_path = tmp_path / "image-heavy.pdf"
    doc = fitz.open()
    page = doc.new_page(width=300, height=220)
    page.insert_text((20, 20), "TAM SAM SOM", fontsize=10)
    image_doc = fitz.open()
    image_page = image_doc.new_page(width=40, height=40)
    image_page.draw_rect(fitz.Rect(0, 0, 40, 40), color=(1, 0, 0), fill=(1, 0, 0))
    pix = image_page.get_pixmap(alpha=False)
    page.insert_image(fitz.Rect(40, 60, 140, 160), pixmap=pix)
    doc.save(pdf_path)
    doc.close()
    image_doc.close()

    def fake_is_enabled(self):
        return True

    def fake_analyze(self, *, image_bytes, page_number, route, native_text=""):
        assert image_bytes.startswith(b"\x89PNG")
        assert route.page_type == "market_chart"
        return VisionPageAnalysis(
            page_type="market_chart",
            vision_text="图中写有 TAM 100 亿、SAM 10 亿",
            vision_summary="这一页试图证明市场规模，但没有看到数据来源。",
            business_signals=["声称市场规模较大"],
            risk_flags=["市场数据来源不明"],
            confidence="medium",
            model="qwen3-vl-plus",
            status="success",
        )

    monkeypatch.setattr(QwenVisionService, "is_enabled", fake_is_enabled)
    monkeypatch.setattr(QwenVisionService, "analyze_page_image", fake_analyze)

    parsed = FileParseService()._parse_pdf(pdf_path)
    page_result = parsed[0]

    assert page_result.needs_vision is True
    assert page_result.vision_status == "success"
    assert page_result.vision_model == "qwen3-vl-plus"
    assert "【视觉解析】" in page_result.text
    assert "TAM 100 亿" in page_result.text
    assert "市场数据来源不明" in page_result.text
