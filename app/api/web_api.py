from fastapi import APIRouter
from fastapi.responses import HTMLResponse, Response


router = APIRouter(tags=["web"])


@router.get("/", response_class=HTMLResponse)
def web_home() -> HTMLResponse:
    return HTMLResponse(
        HTML_PAGE,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/web-app.js")
def web_app_js() -> Response:
    return Response(
        WEB_APP_SCRIPT,
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "no-store"},
    )


HTML_PAGE = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>别有锋魏 AI 分身</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f6f7f9;
      --surface: #ffffff;
      --surface-2: #eef2f7;
      --text: #111827;
      --muted: #64748b;
      --line: #d8dee8;
      --primary: #176b87;
      --primary-dark: #0f5268;
      --danger: #b42318;
      --ok: #24745d;
      --shadow: 0 10px 28px rgba(15, 23, 42, 0.08);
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

    .app {
      display: grid;
      grid-template-columns: 320px minmax(0, 1fr);
      min-height: 100vh;
    }

    aside {
      border-right: 1px solid var(--line);
      background: var(--surface);
      padding: 24px;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }

    main {
      display: grid;
      grid-template-rows: auto 1fr auto;
      min-height: 100vh;
    }

    header {
      padding: 22px 28px;
      border-bottom: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.86);
    }

    h1 {
      font-size: 22px;
      line-height: 1.25;
      margin: 0 0 6px;
      font-weight: 720;
    }

    h2 {
      font-size: 15px;
      margin: 0 0 10px;
      font-weight: 680;
    }

    p {
      margin: 0;
      color: var(--muted);
      line-height: 1.55;
      font-size: 14px;
    }

    label {
      display: block;
      font-size: 13px;
      color: var(--muted);
      margin-bottom: 6px;
    }

    input, textarea {
      width: 100%;
      border: 1px solid var(--line);
      background: #fff;
      color: var(--text);
      border-radius: 6px;
      padding: 10px 11px;
      font: inherit;
      outline: none;
    }

    textarea {
      min-height: 82px;
      resize: vertical;
      line-height: 1.5;
    }

    input:focus, textarea:focus {
      border-color: var(--primary);
      box-shadow: 0 0 0 3px rgba(23, 107, 135, 0.12);
    }

    button {
      border: 0;
      background: var(--primary);
      color: #fff;
      border-radius: 6px;
      padding: 10px 12px;
      font: inherit;
      font-weight: 650;
      cursor: pointer;
      min-height: 40px;
    }

    button:hover { background: var(--primary-dark); }
    button:disabled { cursor: not-allowed; opacity: 0.55; }

    .nav-link {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 40px;
      padding: 10px 12px;
      border-radius: 6px;
      text-decoration: none;
      font-weight: 650;
    }

    .secondary {
      background: var(--surface-2);
      color: var(--text);
      border: 1px solid var(--line);
    }

    .secondary:hover { background: #e3e9f2; }

    .danger {
      background: #fff1ef;
      color: var(--danger);
      border: 1px solid #ffc9c2;
    }

    .danger:hover { background: #ffe4df; }

    .stack {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .row {
      display: flex;
      gap: 10px;
      align-items: center;
    }

    .row > * { flex: 1; }

    .status {
      padding: 10px 12px;
      border: 1px solid var(--line);
      background: #fbfcfe;
      border-radius: 6px;
      font-size: 13px;
      color: var(--muted);
      line-height: 1.45;
      word-break: break-word;
    }

    .status strong {
      color: var(--text);
      font-weight: 680;
    }

    .messages {
      padding: 24px 28px;
      overflow: auto;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }

    .empty {
      margin: auto;
      max-width: 540px;
      text-align: center;
      color: var(--muted);
      line-height: 1.7;
    }

    .message {
      max-width: 860px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
      background: var(--surface);
      box-shadow: var(--shadow);
      line-height: 1.65;
      font-size: 15px;
      transition: border-color 0.18s ease, box-shadow 0.18s ease;
    }

    .message.user {
      align-self: flex-end;
      max-width: min(720px, 86%);
      background: #e8f4f7;
      border-color: #b9dbe5;
      box-shadow: none;
    }

    .message.assistant {
      align-self: flex-start;
      width: min(940px, 100%);
      background: var(--surface);
    }

    .message-content {
      color: var(--text);
      line-height: 1.78;
      word-break: break-word;
    }

    .message-content p {
      margin: 9px 0;
      color: var(--text);
      font-size: 15px;
    }

    .message-content h1,
    .message-content h2,
    .message-content h3 {
      margin: 18px 0 8px;
      color: #0f172a;
      line-height: 1.35;
      letter-spacing: 0;
    }

    .message-content h1 {
      font-size: 21px;
      padding-bottom: 8px;
      border-bottom: 1px solid var(--line);
    }

    .message-content h2 {
      font-size: 18px;
      padding-left: 10px;
      border-left: 3px solid var(--primary);
    }

    .message-content h3 { font-size: 16px; }

    .message-content .auto-heading {
      margin-top: 18px;
      margin-bottom: 8px;
      padding: 0;
      color: #102a43;
      font-size: 17px;
      font-weight: 780;
    }

    .message-content strong {
      color: #0f5268;
      font-weight: 760;
    }

    .message-content ul,
    .message-content ol {
      margin: 8px 0 10px 20px;
      padding: 0;
    }

    .message-content li { margin: 5px 0; }

    .message-content hr {
      border: 0;
      border-top: 1px solid var(--line);
      margin: 18px 0 14px;
    }

    .message-content blockquote {
      margin: 12px 0;
      padding: 10px 12px;
      border-left: 3px solid #b8c7d8;
      background: #f7fafc;
      color: var(--muted);
      border-radius: 0 6px 6px 0;
    }

    .message-content code {
      padding: 2px 5px;
      border-radius: 4px;
      background: #eef3f7;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-size: 0.92em;
    }

    .message-content .deep-cta {
      margin: 12px 0 2px;
      color: var(--muted);
      line-height: 1.7;
    }

    .message-content table {
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0;
      font-size: 14px;
    }

    .message-content th,
    .message-content td {
      border: 1px solid var(--line);
      padding: 8px 10px;
      text-align: left;
      vertical-align: top;
    }

    .message-content th {
      background: #f2f6fa;
      color: #334155;
      font-weight: 720;
    }

    .message.user .message-content {
      white-space: pre-wrap;
    }

    .message.assistant.thinking {
      border-style: dashed;
      background: #fbfcfe;
      box-shadow: none;
    }

    .stream-status,
    .thinking-line {
      display: block;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.6;
    }

    .thinking-line {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }

    .thinking-dots::after {
      content: "";
      animation: thinkingDots 1.2s steps(4, end) infinite;
    }

    @keyframes thinkingDots {
      0% { content: ""; }
      25% { content: "."; }
      50% { content: ".."; }
      75%, 100% { content: "..."; }
    }

    .role {
      display: block;
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 6px;
      font-weight: 700;
    }

    .composer {
      border-top: 1px solid var(--line);
      background: var(--surface);
      padding: 18px 28px;
    }

    .quick {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    .user-presets {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }

    .user-presets button {
      min-height: 36px;
      padding: 8px 10px;
      font-size: 13px;
    }

    .user-presets button.active {
      background: #dff3ee;
      border-color: #8cc9ba;
      color: #125c4b;
    }

    .conversation-list {
      max-height: 220px;
      overflow: auto;
      display: flex;
      flex-direction: column;
      gap: 8px;
      padding-right: 2px;
    }

    .conversation-item {
      width: 100%;
      text-align: left;
      background: #fbfcfe;
      color: var(--text);
      border: 1px solid var(--line);
      box-shadow: none;
      min-height: auto;
      padding: 10px;
    }

    .conversation-item:hover {
      background: #eef5f8;
    }

    .conversation-item.active {
      border-color: #77bdd0;
      background: #e8f4f7;
    }

    .conversation-title {
      display: block;
      font-weight: 680;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .conversation-meta {
      display: block;
      margin-top: 4px;
      font-size: 12px;
      color: var(--muted);
    }

    .quick button {
      text-align: left;
      font-weight: 560;
      min-height: auto;
      padding: 9px 10px;
    }

    .small {
      font-size: 12px;
      color: var(--muted);
    }

    .ok { color: var(--ok); }
    .bad { color: var(--danger); }

    @media (max-width: 840px) {
      .app { grid-template-columns: 1fr; }
      aside { border-right: 0; border-bottom: 1px solid var(--line); }
      main { min-height: 68vh; }
      .row { flex-direction: column; align-items: stretch; }
      .messages { padding: 18px 16px; }
      .message.user { max-width: 94%; }
    }
  </style>
</head>
<body>
  <div class="app">
    <aside>
      <section class="stack">
        <div>
          <h1>别有锋魏 AI 分身</h1>
          <p>我是别有锋魏主理人、专业投资人魏锋的 AI 分身。你有什么行业、创业、商业模式或项目判断问题，都可以直接问我。</p>
        </div>
        <div>
          <label>测试用户</label>
          <div class="user-presets">
            <button type="button" class="secondary userPreset active" data-user-id="test_user_a">用户 A</button>
            <button type="button" class="secondary userPreset" data-user-id="test_user_b">用户 B</button>
            <button type="button" class="secondary userPreset" data-user-id="test_user_c">用户 C</button>
          </div>
        </div>
        <div>
          <label for="userId">当前用户 ID</label>
          <input id="userId" value="test_user_a" />
        </div>
        <div class="row">
          <button type="button" id="createBtn">新建对话</button>
          <button type="button" id="createTempBtn" class="secondary">新建临时会话</button>
        </div>
        <div class="row">
          <button type="button" id="loadBtn" class="secondary">刷新会话</button>
          <button type="button" id="closeBtn" class="danger" disabled>关闭清理</button>
        </div>
        <div id="sessionStatus" class="status">还没有会话，请先新建对话。</div>
      </section>

      <section class="stack">
        <div>
          <h2>当前用户的会话</h2>
          <p class="small">切换测试用户后，会只加载该用户自己的会话。</p>
        </div>
        <div id="conversationList" class="conversation-list">
          <div class="status">暂无会话</div>
        </div>
      </section>

      <section class="stack">
        <div>
          <h2>快捷问题</h2>
          <p class="small">点一下会填入输入框。</p>
        </div>
        <div class="quick">
          <button class="secondary quickBtn" data-text="AI创业辅导这个方向值得做吗？">AI创业辅导值得做吗？</button>
          <button class="secondary quickBtn" data-text="银发经济里做陪诊服务怎么样？">陪诊服务怎么样？</button>
          <button class="secondary quickBtn" data-text="企业AI培训这个赛道还有机会吗？">企业AI培训还有机会吗？</button>
        </div>
      </section>

      <section class="stack">
        <h2>接口入口</h2>
        <a class="secondary nav-link" href="/bp-diagnosis" target="_blank" rel="noopener noreferrer">BP 诊断测试台</a>
        <button class="secondary" onclick="window.open('/docs', '_blank')">打开 API 文档</button>
        <button class="secondary" onclick="window.open('/health', '_blank')">检查健康状态</button>
      </section>
    </aside>

    <main>
      <header>
        <h1>和魏锋 AI 分身对话</h1>
        <p>普通问题我会简短回应；涉及行业、赛道、创业方向和商业模式时，我会用更完整的商业判断框架拆机会、风险和下一步验证。</p>
      </header>

      <section id="messages" class="messages">
        <div class="message assistant">
          <span class="role">魏锋 AI 分身</span>你好，我是魏锋的 AI 分身。

你可以把我当成一个陪你拆行业、看项目、想商业模式的投资人和创业者的双重视角助手。一个赛道值不值得看，一个创业方向要不要继续，一个项目最大的风险在哪里，都可以直接问我。

我不会只看概念热不热。通常我会先帮你把几个底层问题问清楚：真正的客户是谁，谁付费，为什么现在愿意付费；这门生意能不能从 Time for Money 走向 Asset for Money；团队有没有踩到合适的 GTM 节点；这个机会来自结构性变化，还是短期情绪和资本噪音。

你可以这样问：
“AI 创业辅导这个方向值得做吗？”
“低空经济普通创业者还有机会吗？”
“这个项目最大风险是什么？”
“如果我是技术团队，应该从哪个切入点开始？”

我会尽量给你一个直接、克制、可执行的判断；不讨好、不编造，也不把不确定的事情说成确定。
        </div>
      </section>

      <section class="composer">
        <div class="stack">
          <textarea id="input" placeholder="输入你的问题，例如：AI 创业辅导这个方向值得做吗？"></textarea>
          <div class="row">
            <button type="button" id="sendBtn" disabled>发送</button>
            <button type="button" id="clearBtn" class="secondary">清空页面消息</button>
          </div>
        </div>
      </section>
    </main>
  </div>

  <script src="/web-app.js?v=20260608-1" defer></script>
</body>
</html>
"""


WEB_APP_SCRIPT = r"""    let conversationId = null;
    const STORAGE_USER_KEY = "industry_agent_test_user_id";
    const STORAGE_CONVERSATION_PREFIX = "industry_agent_current_conversation_";
    const $ = (id) => document.getElementById(id);
    const messages = $("messages");
    const statusBox = $("sessionStatus");
    const conversationList = $("conversationList");
    const DEFAULT_THINKING_MESSAGE = "正在分析思考";
    const STREAM_RENDER_INTERVAL_MS = 16;
    const STREAM_RENDER_CHARS_PER_TICK = 3;
    const OPENING_MESSAGE = [
      "你好，我是魏锋的 AI 分身。",
      "",
      "你可以把我当成一个陪你拆行业、看项目、想商业模式的投资人和创业者的双重视角助手。一个赛道值不值得看，一个创业方向要不要继续，一个项目最大的风险在哪里，都可以直接问我。",
      "",
      "我不会只看概念热不热。通常我会先帮你把几个底层问题问清楚：真正的客户是谁，谁付费，为什么现在愿意付费；这门生意能不能从 Time for Money 走向 Asset for Money；团队有没有踩到合适的 GTM 节点；这个机会来自结构性变化，还是短期情绪和资本噪音。",
      "",
      "你可以这样问：",
      "“AI 创业辅导这个方向值得做吗？”",
      "“低空经济普通创业者还有机会吗？”",
      "“这个项目最大风险是什么？”",
      "“如果我是技术团队，应该从哪个切入点开始？”",
      "",
      "我会尽量给你一个直接、克制、可执行的判断；不讨好、不编造，也不把不确定的事情说成确定。"
    ].join("\n");

    function userId() {
      return $("userId").value.trim() || "test_user_a";
    }

    function conversationStorageKey() {
      return STORAGE_CONVERSATION_PREFIX + userId();
    }

    function setStatus(text, ok = true) {
      statusBox.innerHTML = text;
      statusBox.className = "status " + (ok ? "ok" : "bad");
    }

    function updateButtons() {
      $("sendBtn").disabled = !conversationId;
      $("closeBtn").disabled = !conversationId;
    }

    function roleLabel(role) {
      return role === "user" ? "你" : "魏锋 AI 分身";
    }

    function renderMessageContent(item, role, text, options = {}) {
      const status = options.status ? `<span class="stream-status">${escapeHtml(options.status)}</span>` : "";
      const contentClass = role === "assistant" ? "message-content assistant-markdown" : "message-content";
      const content = role === "assistant" ? markdownToHtml(text) : escapeHtml(text);
      item.innerHTML = `<span class="role">${roleLabel(role)}</span>${status}<div class="${contentClass}">${content}</div>`;
      messages.scrollTop = messages.scrollHeight;
    }

    function wait(ms) {
      return new Promise((resolve) => setTimeout(resolve, ms));
    }

    async function flushAssistantChunks(pending, state) {
      if (state.flushing) return state.flushPromise;
      state.flushing = true;
      state.flushPromise = (async () => {
        while (state.chunkQueue.length) {
          const chunk = state.chunkQueue.shift() || "";
          for (let index = 0; index < chunk.length; index += STREAM_RENDER_CHARS_PER_TICK) {
            state.text += chunk.slice(index, index + STREAM_RENDER_CHARS_PER_TICK);
            pending.classList.remove("thinking");
            renderMessageContent(pending, "assistant", state.text);
            await wait(STREAM_RENDER_INTERVAL_MS);
          }
        }
        state.flushing = false;
      })();
      return state.flushPromise;
    }

    function enqueueAssistantChunk(pending, state, content) {
      if (!content) return;
      state.chunkQueue.push(content);
      state.flushPromise = flushAssistantChunks(pending, state);
    }

    function setThinkingMessage(item, status = DEFAULT_THINKING_MESSAGE) {
      item.classList.add("thinking");
      item.innerHTML = `<span class="role">${roleLabel("assistant")}</span><span class="thinking-line">${escapeHtml(status)}<span class="thinking-dots"></span></span>`;
      messages.scrollTop = messages.scrollHeight;
    }

    function appendMessage(role, text, options = {}) {
      const empty = messages.querySelector(".empty");
      if (empty) empty.remove();
      const item = document.createElement("div");
      item.className = "message " + role + (options.className ? " " + options.className : "");
      renderMessageContent(item, role, text, options);
      messages.appendChild(item);
      messages.scrollTop = messages.scrollHeight;
      return item;
    }

    function renderOpeningMessage(note = "") {
      messages.innerHTML = "";
      appendMessage("assistant", note ? `${OPENING_MESSAGE}\n\n${note}` : OPENING_MESSAGE);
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

    function isAutoHeading(line) {
      if (!line || line.length > 42) return false;
      if (/^[\-*>#|]/.test(line)) return false;
      if (/[。！？!?；;，,]$/.test(line)) return false;
      const headingMarkers = [
        "谁买单", "为什么买单", "市场结构", "竞争格局", "替代方案", "供应链",
        "选址", "厨师", "商业模式", "单位经济", "回本周期", "客户画像",
        "私域", "获客", "配送", "生产", "履约", "风险", "壁垒",
        "验证路径", "下一步", "解决办法", "预算", "团队", "前提条件",
        "能成立", "不成立", "关键假设", "反证", "判断"
      ];
      return headingMarkers.some((marker) => line.includes(marker));
    }

    function isDeepCtaLine(line) {
      return line.includes("继续做深度分析") || line.includes("可以继续做一版深度分析") || line.includes("你可以直接回复");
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
        const raw = lines[index];
        const line = raw.trim();
        if (!line) {
          closeList();
          continue;
        }

        if (/^-{3,}$/.test(line)) {
          closeList();
          html.push("<hr>");
          continue;
        }

        if (isDeepCtaLine(line)) {
          closeList();
          html.push(`<div class="deep-cta">${renderInlineMarkdown(line)}</div>`);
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

        if (isAutoHeading(line)) {
          closeList();
          html.push(`<h2 class="auto-heading">${renderInlineMarkdown(line)}</h2>`);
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

    function formatDate(value) {
      if (!value) return "";
      const date = new Date(value);
      if (Number.isNaN(date.getTime())) return "";
      return date.toLocaleString("zh-CN", { hour12: false });
    }

    async function api(path, options = {}) {
      const response = await fetch(path, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          "X-User-Id": userId(),
          ...(options.headers || {})
        }
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.detail || `请求失败：${response.status}`);
      }
      return data;
    }

    function parseSsePacket(packet) {
      const lines = packet.replaceAll("\r", "").split("\n");
      const dataLines = lines
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).trimStart());
      if (!dataLines.length) return null;
      try {
        return JSON.parse(dataLines.join("\n"));
      } catch {
        return null;
      }
    }

    function handleStreamEvent(payload, pending, state) {
      const type = payload.type;
      const data = payload.data || {};
      if (type === "agent_start" || type === "agent_thinking" || type === "context_loaded") {
        if (!state.text) {
          setThinkingMessage(pending, data.message || DEFAULT_THINKING_MESSAGE);
        }
        return;
      }
      if (type === "llm_chunk") {
        enqueueAssistantChunk(pending, state, data.content || "");
        return;
      }
      if (type === "message_saved") {
        state.saved = true;
        return;
      }
      if (type === "agent_finish") {
        state.finished = true;
        return;
      }
      if (type === "error") {
        const error = new Error(data.message || "流式响应失败");
        error.isServerStreamError = true;
        throw error;
      }
    }

    async function readStreamingResponse(response, pending) {
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || `请求失败：${response.status}`);
      }
      if (!response.body) {
        throw new Error("当前浏览器不支持流式响应");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      const state = {
        text: "",
        chunkQueue: [],
        flushing: false,
        flushPromise: null,
        saved: false,
        finished: false
      };
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const packets = buffer.split("\n\n");
        buffer = packets.pop() || "";
        packets.forEach((packet) => {
          const payload = parseSsePacket(packet);
          if (payload) handleStreamEvent(payload, pending, state);
        });
      }

      buffer += decoder.decode();
      if (buffer.trim()) {
        const payload = parseSsePacket(buffer);
        if (payload) handleStreamEvent(payload, pending, state);
      }
      if (state.flushPromise) {
        await state.flushPromise;
      }
      if (!state.text) {
        throw new Error("流式响应为空");
      }
      return state.text;
    }

    async function sendStreamingMessage(text, pending) {
      const response = await fetch(`/api/conversations/${conversationId}/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Id": userId()
        },
        body: JSON.stringify({ content: text })
      });
      return readStreamingResponse(response, pending);
    }

    function setActivePreset() {
      const current = userId();
      document.querySelectorAll(".userPreset").forEach((button) => {
        button.classList.toggle("active", button.dataset.userId === current);
      });
    }

    function saveCurrentConversation() {
      if (conversationId) {
        localStorage.setItem(conversationStorageKey(), conversationId);
      } else {
        localStorage.removeItem(conversationStorageKey());
      }
    }

    function renderConversationList(items) {
      if (!items.length) {
        conversationList.innerHTML = '<div class="status">这个测试用户还没有会话，点击“新建对话”开始。</div>';
        return;
      }
      conversationList.innerHTML = "";
      items.forEach((item) => {
        const button = document.createElement("button");
        button.className = "conversation-item" + (item.id === conversationId ? " active" : "");
        button.dataset.conversationId = item.id;
        const title = item.title || (item.is_temporary ? "临时会话" : "未命名会话");
        const meta = `${item.status || "idle"} · ${formatDate(item.updated_at)}`;
        button.innerHTML = `
          <span class="conversation-title">${escapeHtml(title)}</span>
          <span class="conversation-meta">${escapeHtml(meta)}</span>
        `;
        button.addEventListener("click", () => selectConversation(item.id, title));
        conversationList.appendChild(button);
      });
    }

    async function loadConversations({ restore = true } = {}) {
      const items = await api("/api/conversations");
      if (restore) {
        const storedId = localStorage.getItem(conversationStorageKey());
        const hasStored = items.some((item) => item.id === storedId);
        if (storedId && hasStored) {
          conversationId = storedId;
        } else if (conversationId && !items.some((item) => item.id === conversationId)) {
          conversationId = null;
        }
      }
      renderConversationList(items);
      updateButtons();
      return items;
    }

    async function loadConversationMessages() {
      if (!conversationId) return;
      const rows = await api(`/api/conversations/${conversationId}/messages`);
      messages.innerHTML = "";
      if (!rows.length) {
        renderOpeningMessage("这是一个新会话，可以从一个具体问题开始。");
        return;
      }
      rows.forEach((row) => appendMessage(row.role === "assistant" ? "assistant" : "user", row.content || ""));
    }

    async function selectConversation(id, title = "会话") {
      conversationId = id;
      saveCurrentConversation();
      renderConversationList(await api("/api/conversations"));
      await loadConversationMessages();
      setStatus(`<strong>已切换会话</strong><br>${escapeHtml(title)}<br>${conversationId}`);
      updateButtons();
    }

    async function createConversation(temporary) {
      try {
        setStatus(temporary ? "正在创建临时会话..." : "正在创建新对话...");
        const data = await api("/api/conversations", {
          method: "POST",
          body: JSON.stringify({
            title: `${temporary ? "Web 临时对话" : "Web 对话"} - ${userId()}`,
            temporary
          })
        });
        conversationId = data.id;
        saveCurrentConversation();
        renderOpeningMessage("新会话已创建，可以从一个具体问题开始。");
        await loadConversations({ restore: false });
        setStatus(`<strong>${temporary ? "临时会话" : "新对话"}已创建</strong><br>${conversationId}`);
        updateButtons();
      } catch (error) {
        setStatus(error.message, false);
      }
    }

    async function refreshConversationList() {
      try {
        setStatus("正在刷新当前用户的会话...");
        await loadConversations();
        if (conversationId) {
          await loadConversationMessages();
          setStatus(`<strong>会话已刷新</strong><br>${conversationId}`);
        } else {
          renderOpeningMessage("当前测试用户还没有选中的会话。");
          setStatus("已刷新。当前测试用户还没有选中的会话。");
        }
      } catch (error) {
        setStatus(error.message, false);
      }
    }

    async function closeCurrentConversation() {
      if (!conversationId) return;
      try {
        const id = conversationId;
        setStatus("正在关闭并清理临时会话...");
        const data = await api(`/api/conversations/${id}/close`, { method: "POST" });
        conversationId = null;
        saveCurrentConversation();
        await loadConversations({ restore: false });
        renderOpeningMessage("当前会话已关闭。可以新建或选择其他会话。");
        setStatus(`<strong>已清理</strong><br>${JSON.stringify(data.deleted_counts)}`);
        updateButtons();
      } catch (error) {
        setStatus(error.message, false);
      }
    }

    async function sendCurrentMessage() {
      const text = $("input").value.trim();
      if (!text || !conversationId) return;
      appendMessage("user", text);
      $("input").value = "";
      $("sendBtn").disabled = true;
      const pending = appendMessage("assistant", "", { className: "thinking" });
      setThinkingMessage(pending, DEFAULT_THINKING_MESSAGE);
      try {
        try {
          await sendStreamingMessage(text, pending);
        } catch (streamError) {
          if (streamError && streamError.isServerStreamError) {
            throw streamError;
          }
          setThinkingMessage(pending, "流式连接不稳定，正在切换普通响应");
          const data = await api(`/api/conversations/${conversationId}/chat`, {
            method: "POST",
            body: JSON.stringify({ content: text })
          });
          pending.classList.remove("thinking");
          renderMessageContent(pending, "assistant", data.assistant_message.content || "");
        }
        setStatus(`<strong>会话进行中</strong><br>${conversationId}`);
      } catch (error) {
        if (pending && pending.classList.contains("assistant")) {
          pending.classList.remove("thinking");
          renderMessageContent(pending, "assistant", "请求失败：" + error.message);
        } else {
          appendMessage("assistant", "请求失败：" + error.message);
        }
        setStatus(error.message, false);
      } finally {
        updateButtons();
      }
    }

    function clearPageMessages() {
      renderOpeningMessage("页面消息已清空，会话数据仍在后端。需要清理数据请点击“关闭清理”。");
    }

    async function switchPresetUser(nextUserId) {
      $("userId").value = nextUserId || "test_user_a";
      localStorage.setItem(STORAGE_USER_KEY, userId());
      setActivePreset();
      conversationId = localStorage.getItem(conversationStorageKey());
      renderOpeningMessage("已切换测试用户。请选择已有会话，或点击“新建对话”。");
      try {
        await loadConversations();
        if (conversationId) {
          await loadConversationMessages();
          setStatus(`<strong>已切换到 ${escapeHtml(userId())}</strong><br>${conversationId}`);
        } else {
          setStatus(`<strong>已切换到 ${escapeHtml(userId())}</strong><br>这个用户还没有选中的会话。`);
        }
      } catch (error) {
        setStatus(error.message, false);
      }
    }


    $("createBtn").addEventListener("click", () => createConversation(false));
    $("createTempBtn").addEventListener("click", () => createConversation(true));
    $("loadBtn").addEventListener("click", refreshConversationList);
    $("closeBtn").addEventListener("click", closeCurrentConversation);
    $("sendBtn").addEventListener("click", sendCurrentMessage);
    $("clearBtn").addEventListener("click", clearPageMessages);
    document.querySelectorAll(".userPreset").forEach((button) => {
      button.addEventListener("click", () => switchPresetUser(button.dataset.userId));
    });

    window.createConversationFromButton = createConversation;
    window.refreshConversationList = refreshConversationList;
    window.closeCurrentConversation = closeCurrentConversation;
    window.sendCurrentMessage = sendCurrentMessage;
    window.clearPageMessages = clearPageMessages;
    window.switchPresetUser = switchPresetUser;
    window.__weifengPageReady = true;

    $("userId").addEventListener("change", async () => {
      localStorage.setItem(STORAGE_USER_KEY, userId());
      setActivePreset();
      conversationId = localStorage.getItem(conversationStorageKey());
      renderOpeningMessage("用户 ID 已切换。请选择已有会话，或点击“新建对话”。");
      try {
        await loadConversations();
        if (conversationId) await loadConversationMessages();
        setStatus(`<strong>当前用户</strong><br>${escapeHtml(userId())}`);
      } catch (error) {
        setStatus(error.message, false);
      }
    });

    document.querySelectorAll(".quickBtn").forEach((button) => {
      button.addEventListener("click", () => {
        $("input").value = button.dataset.text;
        $("input").focus();
      });
    });

    $("input").addEventListener("keydown", (event) => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        sendCurrentMessage();
      }
    });

    const storedUserId = localStorage.getItem(STORAGE_USER_KEY);
    if (storedUserId) $("userId").value = storedUserId;
    conversationId = localStorage.getItem(conversationStorageKey());
    setActivePreset();
    loadConversations()
      .then(() => {
        if (conversationId) {
          return loadConversationMessages().then(() => {
            setStatus(`<strong>已恢复会话</strong><br>${conversationId}`);
          });
        }
        setStatus("还没有会话，请先新建对话。");
      })
      .catch((error) => setStatus(error.message, false))
      .finally(updateButtons);
"""
