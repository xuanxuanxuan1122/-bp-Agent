from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI

from app.core.config import get_settings


PLUS_PAGE_TYPES = {
    "market_chart",
    "business_model_diagram",
    "competitor_matrix",
    "finance_table",
    "technical_architecture",
}
OCR_PAGE_TYPES = {"scanned_text", "certificate", "contract_or_order"}


@dataclass(frozen=True)
class VisionPageRoute:
    needs_vision: bool
    page_type: str = "other"
    model_role: str = "none"
    reason: str = ""


@dataclass(frozen=True)
class VisionPageAnalysis:
    page_type: str = "other"
    vision_text: str = ""
    vision_summary: str = ""
    business_signals: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    confidence: str = "medium"
    model: str = ""
    status: str = "success"
    error: str | None = None


class QwenVisionService:
    """Qwen VL page parser used before DeepSeek BP diagnosis."""

    def __init__(self, *, client: OpenAI | None = None) -> None:
        self.settings = get_settings()
        self.client = client

    def is_enabled(self) -> bool:
        return bool(self.settings.qwen_vision_enabled and self.settings.qwen_api_key)

    def route_page(
        self,
        *,
        native_text: str,
        image_count: int,
        possible_section: str | None,
        page_number: int,
    ) -> VisionPageRoute:
        text_len = len((native_text or "").strip())
        page_type = infer_page_type(native_text=native_text, possible_section=possible_section, page_number=page_number)
        if text_len >= self.settings.qwen_vision_min_text_chars and image_count == 0:
            return VisionPageRoute(False, page_type=page_type, model_role="none", reason="native_text_sufficient")
        if image_count <= 0:
            return VisionPageRoute(False, page_type=page_type, model_role="none", reason="no_images_detected")

        if page_type in OCR_PAGE_TYPES:
            model_role = "ocr"
        elif page_type in PLUS_PAGE_TYPES:
            model_role = "plus"
        else:
            model_role = "flash"
        return VisionPageRoute(True, page_type=page_type, model_role=model_role, reason="image_heavy_or_low_text_page")

    def analyze_page_image(
        self,
        *,
        image_bytes: bytes,
        page_number: int,
        route: VisionPageRoute,
        native_text: str = "",
    ) -> VisionPageAnalysis:
        if not self.is_enabled():
            return VisionPageAnalysis(
                page_type=route.page_type,
                status="skipped",
                error="Qwen vision is disabled or API key is missing.",
            )

        model = self._model_for_route(route)
        try:
            payload = self._call_qwen_json(
                model=model,
                image_bytes=image_bytes,
                prompt=_build_page_prompt(page_number=page_number, route=route, native_text=native_text),
            )
            return VisionPageAnalysis(
                page_type=str(payload.get("page_type") or route.page_type or "other"),
                vision_text=_to_text(payload.get("vision_text")),
                vision_summary=_to_text(payload.get("vision_summary")),
                business_signals=_to_string_list(payload.get("business_signals")),
                risk_flags=_to_string_list(payload.get("risk_flags")),
                confidence=str(payload.get("confidence") or "medium"),
                model=model,
                status="success",
            )
        except Exception as exc:
            return VisionPageAnalysis(
                page_type=route.page_type,
                model=model,
                status="failed",
                error=str(exc),
            )

    def _model_for_route(self, route: VisionPageRoute) -> str:
        if route.model_role == "plus":
            return self.settings.qwen_vision_plus_model
        if route.model_role == "ocr":
            return self.settings.qwen_vision_ocr_model
        return self.settings.qwen_vision_flash_model

    def _client(self) -> OpenAI:
        if self.client is not None:
            return self.client
        self.client = OpenAI(
            api_key=self.settings.qwen_api_key,
            base_url=self.settings.qwen_vision_base_url,
            timeout=self.settings.qwen_vision_timeout_seconds,
        )
        return self.client

    def _call_qwen_json(self, *, model: str, image_bytes: bytes, prompt: str) -> dict[str, Any]:
        data_url = "data:image/png;base64," + base64.b64encode(image_bytes).decode("ascii")
        response = self._client().chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                }
            ],
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        return _parse_json_object(content)


def infer_page_type(*, native_text: str, possible_section: str | None, page_number: int) -> str:
    text = (native_text or "").lower()
    section = (possible_section or "").lower()
    if section == "market" or any(keyword in text for keyword in ["tam", "sam", "som", "市场规模", "市场预测"]):
        return "market_chart"
    if section == "business_model" or any(keyword in text for keyword in ["商业模式", "收入来源", "收费", "盈利"]):
        return "business_model_diagram"
    if section == "competition" or any(keyword in text for keyword in ["竞品", "竞争", "对比", "矩阵"]):
        return "competitor_matrix"
    if section == "financing" or any(keyword in text for keyword in ["融资", "资金用途", "估值", "财务预测"]):
        return "finance_table"
    if section == "team" or "团队" in text or "创始人" in text:
        return "team_page"
    if any(keyword in text for keyword in ["证书", "资质", "专利", "认证"]):
        return "certificate"
    if any(keyword in text for keyword in ["合同", "订单", "采购"]):
        return "contract_or_order"
    if any(keyword in text for keyword in ["架构", "流程", "系统", "模块"]):
        return "technical_architecture"
    if page_number == 1 or section == "cover":
        return "cover"
    if len(text.strip()) < 30:
        return "scanned_text"
    return "other"


def build_final_page_text(*, native_text: str, analysis: VisionPageAnalysis | None) -> str:
    chunks = []
    if native_text.strip():
        chunks.append(native_text.strip())
    if analysis and analysis.status == "success":
        vision_parts = []
        if analysis.vision_text:
            vision_parts.append(f"图片文字：{analysis.vision_text}")
        if analysis.vision_summary:
            vision_parts.append(f"页面理解：{analysis.vision_summary}")
        if analysis.business_signals:
            vision_parts.append("商业信号：" + "；".join(analysis.business_signals))
        if analysis.risk_flags:
            vision_parts.append("风险提示：" + "；".join(analysis.risk_flags))
        if vision_parts:
            chunks.append("【视觉解析】\n" + "\n".join(vision_parts))
    return "\n\n".join(chunks)


def _build_page_prompt(*, page_number: int, route: VisionPageRoute, native_text: str) -> str:
    return f"""你是 BP 文档视觉解析器。请只做页面理解，不做投资判断。

当前页码：{page_number}
初步页面类型：{route.page_type}
已有文本解析：{native_text[:1200] or "无"}

请从图片中提取对 BP 诊断有用的信息，尤其关注：
1. 图片中的文字、表格、数字、标题；
2. 市场规模图、商业模式图、竞品矩阵、产品架构图、融资计划表；
3. 这页试图证明什么；
4. 哪些数据来源、口径、客户、合同、资质或证据需要人工复核。

不要把 logo 墙、客户名称、合同截图、证书截图直接当成真实合作事实，只能标记为“页面显示/声称”。
只输出 JSON：
{{
  "page_type": "market_chart/business_model_diagram/product_screenshot/competitor_matrix/team_page/customer_case/finance_table/certificate/contract_or_order/technical_architecture/scanned_text/other",
  "vision_text": "",
  "vision_summary": "",
  "business_signals": [],
  "risk_flags": [],
  "confidence": "high/medium/low"
}}"""


def _parse_json_object(content: str) -> dict[str, Any]:
    try:
        parsed = json.loads(content)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if not match:
            return {}
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else {}


def _to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "；".join(_to_text(item) for item in value if _to_text(item))
    return str(value).strip()


def _to_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [text for item in value if (text := _to_text(item))]
    text = _to_text(value)
    return [text] if text else []
