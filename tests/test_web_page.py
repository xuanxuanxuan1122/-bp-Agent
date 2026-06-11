from fastapi.testclient import TestClient

from app.main import app


def test_web_page_supports_test_users_and_new_conversations():
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    html = response.text
    assert "魏锋 AI 分身" in html
    assert 'data-user-id="test_user_a"' in html
    assert 'data-user-id="test_user_b"' in html
    assert 'id="createBtn"' in html
    assert 'id="createTempBtn"' in html
    assert 'href="/bp-diagnosis" target="_blank" rel="noopener noreferrer"' in html
    assert "BP 诊断测试台" in html

    script = client.get("/web-app.js")
    assert script.status_code == 200
    assert "loadConversations" in script.text
    assert "/api/conversations" in script.text


def test_web_page_has_clean_opening_message_and_no_mojibake():
    client = TestClient(app)
    html = client.get("/").text
    script = client.get("/web-app.js").text

    assert "你好，我是魏锋的 AI 分身" in html
    assert "投资人和创业者的双重视角" in html
    assert "Time for Money" in html
    assert "Asset for Money" in html
    assert "鍒" not in html
    assert "鐢" not in script


def test_web_page_renders_markdown_answers_as_structured_html():
    client = TestClient(app)
    html = client.get("/").text
    script = client.get("/web-app.js").text

    assert ".message-content h1" in html
    assert ".message-content h2" in html
    assert ".message-content blockquote" in html
    assert "function markdownToHtml" in script
    assert "renderInlineMarkdown" in script
    assert "message-content assistant-markdown" in script
    assert "${escapeHtml(text)}" not in script


def test_web_page_has_readable_analysis_rendering_helpers():
    client = TestClient(app)
    html = client.get("/").text
    script = client.get("/web-app.js").text

    assert ".auto-heading" in html
    assert ".message-content hr" in html
    assert "function isAutoHeading" in script
    assert "function isDeepCtaLine" in script
    assert ".key-line" not in html
    assert ".key-label" not in html
    assert "function renderKeyLine" not in script
    assert "keyLine = renderKeyLine" not in script
    assert "第[一二三四五六七八九十]+阶段" not in script
    assert ".metric" not in html
    assert "function highlightMetrics" not in script
    assert '<span class="metric">' not in script


def test_web_page_uses_streaming_chat_with_thinking_state():
    client = TestClient(app)
    html = client.get("/").text
    script = client.get("/web-app.js").text

    assert "/api/conversations/${conversationId}/chat/stream" in script
    assert "readStreamingResponse" in script
    assert "agent_thinking" in script
    assert "thinking" in html
    assert "/api/conversations/${conversationId}/messages" in script


def test_web_page_does_not_retry_normal_chat_after_server_stream_error():
    script = TestClient(app).get("/web-app.js").text

    assert "isServerStreamError" in script
    assert "throw streamError;" in script
    assert "流式连接不稳定，正在切换普通响应" in script
    assert "/api/conversations/${conversationId}/chat`" in script


def test_web_page_renders_stream_chunks_incrementally():
    script = TestClient(app).get("/web-app.js").text

    assert "STREAM_RENDER_INTERVAL_MS" in script
    assert "function enqueueAssistantChunk" in script
    assert "async function flushAssistantChunks" in script
    assert "state.chunkQueue.push" in script
    assert "await state.flushPromise" in script


def test_web_page_exposes_stable_button_handlers():
    client = TestClient(app)
    html = client.get("/").text
    script = client.get("/web-app.js").text

    assert 'type="button" id="createBtn"' in html
    assert 'type="button" id="createTempBtn"' in html
    assert 'type="button" class="secondary userPreset active" data-user-id="test_user_a"' in html
    assert "window.createConversationFromButton = createConversation;" in script
    assert "window.switchPresetUser = switchPresetUser;" in script
    assert "window.__weifengPageReady = true;" in script


def test_web_page_uses_external_script_for_browser_compatibility():
    client = TestClient(app)
    html = client.get("/").text
    script = client.get("/web-app.js")

    assert '<script src="/web-app.js?v=' in html
    assert "<script>" not in html
    assert script.status_code == 200
    assert script.headers["Cache-Control"] == "no-store"
    assert script.headers["Content-Type"].startswith("application/javascript")
    assert "window.__weifengPageReady = true;" in script.text
