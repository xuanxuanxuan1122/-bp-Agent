from fastapi import APIRouter
from fastapi.responses import HTMLResponse


router = APIRouter(tags=["web"])


@router.get("/", response_class=HTMLResponse)
def web_home() -> str:
    return HTML_PAGE


HTML_PAGE = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>行业分析专家 Agent</title>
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
      gap: 14px;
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
      white-space: pre-wrap;
      line-height: 1.65;
      font-size: 15px;
    }

    .message.user {
      align-self: flex-end;
      background: #e8f4f7;
      border-color: #b9dbe5;
      box-shadow: none;
    }

    .message.assistant {
      align-self: flex-start;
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
    }
  </style>
</head>
<body>
  <div class="app">
    <aside>
      <section class="stack">
        <div>
          <h1>行业分析专家 Agent</h1>
          <p>用对话快速判断行业、赛道和创业方向，输出机会、风险和验证建议。</p>
        </div>
        <div>
          <label for="userId">用户 ID</label>
          <input id="userId" value="web_user" />
        </div>
        <div class="row">
          <button id="createBtn">新建临时会话</button>
          <button id="closeBtn" class="danger" disabled>关闭清理</button>
        </div>
        <div id="sessionStatus" class="status">还没有会话，请先新建临时会话。</div>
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
        <button class="secondary" onclick="window.open('/docs', '_blank')">打开 API 文档</button>
        <button class="secondary" onclick="window.open('/health', '_blank')">检查健康状态</button>
      </section>
    </aside>

    <main>
      <header>
        <h1>对话测试</h1>
        <p>当前页面调用 <code>/api/conversations/{id}/messages</code>，会真实请求 DeepSeek。</p>
      </header>

      <section id="messages" class="messages">
        <div class="empty">创建临时会话后开始提问。建议先问一个行业方向，再继续追问风险、切入点或验证问题。</div>
      </section>

      <section class="composer">
        <div class="stack">
          <textarea id="input" placeholder="输入你的行业、赛道或创业方向问题..."></textarea>
          <div class="row">
            <button id="sendBtn" disabled>发送</button>
            <button id="clearBtn" class="secondary">清空页面消息</button>
          </div>
        </div>
      </section>
    </main>
  </div>

  <script>
    let conversationId = null;
    const $ = (id) => document.getElementById(id);
    const messages = $("messages");
    const statusBox = $("sessionStatus");

    function userId() {
      return $("userId").value.trim() || "web_user";
    }

    function setStatus(text, ok = true) {
      statusBox.innerHTML = text;
      statusBox.className = "status " + (ok ? "ok" : "bad");
    }

    function updateButtons() {
      $("sendBtn").disabled = !conversationId;
      $("closeBtn").disabled = !conversationId;
    }

    function appendMessage(role, text) {
      const empty = messages.querySelector(".empty");
      if (empty) empty.remove();
      const item = document.createElement("div");
      item.className = "message " + role;
      item.innerHTML = `<span class="role">${role === "user" ? "你" : "智能体"}</span>${escapeHtml(text)}`;
      messages.appendChild(item);
      messages.scrollTop = messages.scrollHeight;
    }

    function escapeHtml(text) {
      return text
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;");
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

    $("createBtn").addEventListener("click", async () => {
      try {
        setStatus("正在创建临时会话...");
        const data = await api("/api/conversations", {
          method: "POST",
          body: JSON.stringify({ title: "Web 临时对话", temporary: true })
        });
        conversationId = data.id;
        setStatus(`<strong>临时会话已创建</strong><br>${conversationId}`);
        updateButtons();
      } catch (error) {
        setStatus(error.message, false);
      }
    });

    $("closeBtn").addEventListener("click", async () => {
      if (!conversationId) return;
      try {
        const id = conversationId;
        setStatus("正在关闭并清理临时会话...");
        const data = await api(`/api/conversations/${id}/close`, { method: "POST" });
        conversationId = null;
        setStatus(`<strong>已清理</strong><br>${JSON.stringify(data.deleted_counts)}`);
        updateButtons();
      } catch (error) {
        setStatus(error.message, false);
      }
    });

    $("sendBtn").addEventListener("click", async () => {
      const text = $("input").value.trim();
      if (!text || !conversationId) return;
      appendMessage("user", text);
      $("input").value = "";
      $("sendBtn").disabled = true;
      try {
        appendMessage("assistant", "正在思考...");
        const pending = messages.lastElementChild;
        const data = await api(`/api/conversations/${conversationId}/messages`, {
          method: "POST",
          body: JSON.stringify({ content: text })
        });
        pending.innerHTML = `<span class="role">智能体</span>${escapeHtml(data.assistant_message.content || "")}`;
        setStatus(`<strong>会话进行中</strong><br>${conversationId}`);
      } catch (error) {
        appendMessage("assistant", "请求失败：" + error.message);
        setStatus(error.message, false);
      } finally {
        updateButtons();
      }
    });

    $("clearBtn").addEventListener("click", () => {
      messages.innerHTML = '<div class="empty">页面消息已清空，会话数据仍在后端。需要清理数据请点击“关闭清理”。</div>';
    });

    document.querySelectorAll(".quickBtn").forEach((button) => {
      button.addEventListener("click", () => {
        $("input").value = button.dataset.text;
        $("input").focus();
      });
    });

    $("input").addEventListener("keydown", (event) => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        $("sendBtn").click();
      }
    });

    updateButtons();
  </script>
</body>
</html>
"""
