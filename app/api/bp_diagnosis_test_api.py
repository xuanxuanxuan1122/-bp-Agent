from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.bp_diagnosis_test_schema import BPDiagnosisTestStartResponse, BPDiagnosisTestStatusResponse
from app.services.bp_diagnosis_test_service import BPDiagnosisTestService
from app.storage.database import get_db


router = APIRouter(tags=["bp-diagnosis-test"])


@router.post("/api/bp-diagnosis/test", response_model=BPDiagnosisTestStartResponse)
async def start_bp_diagnosis_test(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return await BPDiagnosisTestService().start(db, upload=file, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/api/bp-diagnosis/test/{analysis_id}", response_model=BPDiagnosisTestStatusResponse)
def get_bp_diagnosis_test_status(
    analysis_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    try:
        return BPDiagnosisTestService().get_status(db, analysis_id=analysis_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/bp-test", response_class=HTMLResponse)
def bp_test_page() -> HTMLResponse:
    return HTMLResponse(BP_TEST_HTML, headers={"Cache-Control": "no-store"})


@router.get("/bp-diagnosis", response_class=HTMLResponse)
def bp_diagnosis_page() -> HTMLResponse:
    return HTMLResponse(BP_TEST_HTML, headers={"Cache-Control": "no-store"})


@router.get("/bp-test.js")
def bp_test_script() -> Response:
    return Response(
        BP_TEST_JS,
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "no-store"},
    )


BP_TEST_HTML = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>BP 诊断测试台</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f5f7fa;
      --surface: #ffffff;
      --text: #172033;
      --muted: #667085;
      --line: #d9e0ea;
      --primary: #176b87;
      --primary-dark: #0f5268;
      --danger: #b42318;
      --ok: #23745b;
      --shadow: 0 12px 30px rgba(16, 24, 40, 0.08);
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
      letter-spacing: 0;
    }

    .shell {
      width: min(1120px, calc(100vw - 32px));
      margin: 0 auto;
      padding: 28px 0;
    }

    header {
      margin-bottom: 18px;
    }

    h1 {
      margin: 0 0 8px;
      font-size: 26px;
      line-height: 1.25;
    }

    h2 {
      margin: 0 0 12px;
      font-size: 17px;
    }

    p {
      margin: 0;
      color: var(--muted);
      line-height: 1.6;
      font-size: 14px;
    }

    .grid {
      display: grid;
      grid-template-columns: 340px minmax(0, 1fr);
      gap: 16px;
      align-items: start;
    }

    .panel {
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 18px;
      box-shadow: var(--shadow);
    }

    .stack {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    label {
      display: block;
      margin-bottom: 6px;
      color: var(--muted);
      font-size: 13px;
    }

    input[type="text"], input[type="file"] {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #fff;
      color: var(--text);
      padding: 10px;
      font: inherit;
    }

    button {
      border: 0;
      border-radius: 6px;
      background: var(--primary);
      color: #fff;
      min-height: 42px;
      padding: 10px 14px;
      font: inherit;
      font-weight: 680;
      cursor: pointer;
    }

    button:hover { background: var(--primary-dark); }
    button:disabled { opacity: 0.55; cursor: not-allowed; }

    .secondary {
      border: 1px solid var(--line);
      background: #eef3f7;
      color: var(--text);
    }

    .secondary:hover { background: #e3ebf2; }

    .status {
      border: 1px solid var(--line);
      background: #fbfcfe;
      border-radius: 6px;
      padding: 11px 12px;
      min-height: 44px;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.55;
      word-break: break-word;
    }

    .ok { color: var(--ok); }
    .bad { color: var(--danger); }

    .result {
      display: grid;
      gap: 14px;
    }

    .profile-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }

    .field {
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 10px;
      background: #fbfcfe;
      min-height: 64px;
    }

    .field span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 4px;
    }

    .report-body {
      margin: 0;
      word-break: break-word;
      line-height: 1.68;
      font-family: inherit;
      font-size: 15px;
    }

    .report-body p { margin: 8px 0; }

    .report-body h1 {
      margin: 18px 0 10px;
      padding-bottom: 8px;
      border-bottom: 1px solid var(--line);
      font-size: 22px;
      line-height: 1.35;
    }

    .report-body h2 {
      margin: 18px 0 10px;
      padding-left: 10px;
      border-left: 3px solid var(--primary);
      font-size: 18px;
      line-height: 1.35;
    }

    .report-body h3 {
      margin: 14px 0 8px;
      font-size: 16px;
      line-height: 1.35;
    }

    .report-body strong {
      color: var(--primary-dark);
      font-weight: 760;
    }

    .report-body ul,
    .report-body ol {
      margin: 8px 0 10px 20px;
      padding: 0;
    }

    .report-body li { margin: 5px 0; }

    .report-body blockquote {
      margin: 12px 0;
      padding: 10px 12px;
      border-left: 3px solid #b8c7d8;
      background: #f7fafc;
      color: var(--muted);
      border-radius: 0 6px 6px 0;
    }

    .report-body table {
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0;
      font-size: 14px;
    }

    .report-body th,
    .report-body td {
      border: 1px solid var(--line);
      padding: 8px 10px;
      text-align: left;
      vertical-align: top;
    }

    .report-body th {
      background: #f2f6fa;
      color: #334155;
      font-weight: 720;
    }

    .empty {
      color: var(--muted);
      line-height: 1.7;
      padding: 20px 0;
    }

    @media (max-width: 860px) {
      .grid { grid-template-columns: 1fr; }
      .profile-grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <header>
      <h1>BP 诊断测试台</h1>
      <p>这是独立沙盒入口：上传 BP 后直接解析、抽取项目画像并启动完整 BP 诊断，不接入正式对话上下文。</p>
    </header>

    <div class="grid">
      <section class="panel stack">
        <div>
          <h2>上传 BP</h2>
          <p>支持 PDF、PPTX、DOCX。测试数据仍按 X-User-Id 做隔离。</p>
        </div>
        <div>
          <label for="bpUserId">测试用户 ID</label>
          <input id="bpUserId" type="text" value="bp_test_user" />
        </div>
        <div>
          <label for="bpFile">BP 文件</label>
          <input id="bpFile" type="file" accept=".pdf,.pptx,.docx" />
        </div>
        <button type="button" id="bpUploadBtn">上传并开始诊断</button>
        <button type="button" id="bpClearBtn" class="secondary">清空页面结果</button>
        <div id="bpStatus" class="status">请选择一份 BP 文件开始测试。</div>
      </section>

      <main class="result">
        <section class="panel">
          <h2>项目画像</h2>
          <div id="bpProfile" class="empty">上传并抽取成功后，这里会显示系统识别到的项目名称、行业、客户、产品和商业模式。</div>
        </section>
        <section class="panel">
          <h2>诊断报告</h2>
          <div id="bpReport" class="report-body">报告生成后会显示在这里。</div>
        </section>
      </main>
    </div>
  </div>

  <script src="/bp-test.js?v=20260609-1" defer></script>
</body>
</html>
"""


BP_TEST_JS = r"""
const $ = (id) => document.getElementById(id);

function userId() {
  return $("bpUserId").value.trim() || "bp_test_user";
}

function setStatus(text, ok = true) {
  const box = $("bpStatus");
  box.textContent = text;
  box.className = "status " + (ok ? "ok" : "bad");
}

function escapeHtml(text) {
  return String(text || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderInlineMarkdown(text) {
  return escapeHtml(text)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
}

function isTableDelimiter(line) {
  return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line);
}

function renderMarkdownTable(lines) {
  const rows = lines
    .filter((line) => !isTableDelimiter(line))
    .map((line) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim()));
  if (!rows.length) return "";
  const head = rows[0].map((cell) => `<th>${renderInlineMarkdown(cell)}</th>`).join("");
  const body = rows.slice(1)
    .map((row) => `<tr>${row.map((cell) => `<td>${renderInlineMarkdown(cell)}</td>`).join("")}</tr>`)
    .join("");
  return `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

function markdownToHtml(text) {
  const lines = String(text || "").replaceAll("\r\n", "\n").split("\n");
  const html = [];
  let listType = null;

  function closeList() {
    if (listType) {
      html.push(`</${listType}>`);
      listType = null;
    }
  }

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index].trim();
    if (!line) {
      closeList();
      continue;
    }
    if (line.includes("|") && lines[index + 1] && isTableDelimiter(lines[index + 1])) {
      closeList();
      const tableLines = [line, lines[index + 1]];
      index += 2;
      while (index < lines.length && lines[index].includes("|") && lines[index].trim()) {
        tableLines.push(lines[index].trim());
        index += 1;
      }
      index -= 1;
      html.push(renderMarkdownTable(tableLines));
      continue;
    }
    const heading = /^(#{1,3})\s+(.+)$/.exec(line);
    if (heading) {
      closeList();
      const level = Math.min(heading[1].length, 3);
      html.push(`<h${level}>${renderInlineMarkdown(heading[2])}</h${level}>`);
      continue;
    }
    if (line.startsWith(">")) {
      closeList();
      html.push(`<blockquote>${renderInlineMarkdown(line.replace(/^>\s*/, ""))}</blockquote>`);
      continue;
    }
    const unordered = /^[-*]\s+(.+)$/.exec(line);
    if (unordered) {
      if (listType !== "ul") {
        closeList();
        listType = "ul";
        html.push("<ul>");
      }
      html.push(`<li>${renderInlineMarkdown(unordered[1])}</li>`);
      continue;
    }
    const ordered = /^\d+[.)]\s+(.+)$/.exec(line);
    if (ordered) {
      if (listType !== "ol") {
        closeList();
        listType = "ol";
        html.push("<ol>");
      }
      html.push(`<li>${renderInlineMarkdown(ordered[1])}</li>`);
      continue;
    }
    closeList();
    html.push(`<p>${renderInlineMarkdown(line)}</p>`);
  }
  closeList();
  return html.join("");
}

function renderReport(markdown) {
  $("bpReport").innerHTML = markdownToHtml(markdown);
}

function renderProfile(profile) {
  if (!profile) {
    $("bpProfile").className = "empty";
    $("bpProfile").textContent = "还没有项目画像。";
    return;
  }
  const fields = [
    ["项目名称", profile.project_name],
    ["一句话说明", profile.one_liner],
    ["所属行业", profile.industry],
    ["目标客户", (profile.target_customers || []).join("、")],
    ["产品形态", profile.product_form],
    ["商业模式", profile.business_model],
    ["当前进展", profile.current_progress],
    ["融资计划", profile.financing_plan],
  ];
  $("bpProfile").className = "profile-grid";
  $("bpProfile").innerHTML = fields
    .map(([label, value]) => `<div class="field"><span>${escapeHtml(label)}</span>${escapeHtml(value || "未提及")}</div>`)
    .join("");
}

async function uploadAndStart() {
  const file = $("bpFile").files[0];
  if (!file) {
    setStatus("请先选择 BP 文件。", false);
    return;
  }

  $("bpUploadBtn").disabled = true;
  renderReport("正在上传、解析并启动 BP 诊断...");
  setStatus("正在上传文件并抽取项目画像...");

  const form = new FormData();
  form.append("file", file);
  try {
    const response = await fetch("/api/bp-diagnosis/test", {
      method: "POST",
      headers: { "X-User-Id": userId() },
      body: form,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || `请求失败：${response.status}`);
    }
    renderProfile(data.profile);
    setStatus(`已启动诊断，analysis_id=${data.analysis_id}`);
    await pollAnalysis(data.analysis_id);
  } catch (error) {
    setStatus(error.message, false);
    renderReport("诊断启动失败：" + error.message);
  } finally {
    $("bpUploadBtn").disabled = false;
  }
}

async function pollAnalysis(analysisId) {
  const response = await fetch(`/api/bp-diagnosis/test/${analysisId}`, {
    headers: { "X-User-Id": userId() },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `查询失败：${response.status}`);
  }
  renderProfile(data.profile);
  if (data.analysis_status === "success") {
    setStatus(`诊断完成，综合评分：${data.overall_score ?? "未评分"}`);
    renderReport(data.analysis_markdown || JSON.stringify(data.analysis_json, null, 2));
    return;
  }
  if (data.analysis_status === "failed") {
    setStatus(data.error_message || "诊断失败。", false);
    renderReport(data.error_message || "诊断失败。");
    return;
  }
  setStatus(`诊断进行中：${data.analysis_status}`);
  renderReport("诊断进行中，请稍候...");
  window.setTimeout(() => pollAnalysis(analysisId).catch((error) => setStatus(error.message, false)), 1500);
}

function clearResult() {
  $("bpFile").value = "";
  $("bpProfile").className = "empty";
  $("bpProfile").textContent = "上传并抽取成功后，这里会显示系统识别到的项目名称、行业、客户、产品和商业模式。";
  renderReport("报告生成后会显示在这里。");
  setStatus("请选择一份 BP 文件开始测试。");
}

$("bpUploadBtn").addEventListener("click", uploadAndStart);
$("bpClearBtn").addEventListener("click", clearResult);
window.pollAnalysis = pollAnalysis;
window.__bpDiagnosisTestPageReady = true;
"""
