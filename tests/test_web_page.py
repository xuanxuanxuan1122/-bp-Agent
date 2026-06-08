from fastapi.testclient import TestClient

from app.main import app


def test_web_page_supports_test_users_and_new_conversations():
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    html = response.text
    assert 'data-user-id="test_user_a"' in html
    assert 'data-user-id="test_user_b"' in html
    assert 'id="createBtn"' in html
    assert 'id="createTempBtn"' in html

    script = client.get("/web-app.js")
    assert script.status_code == 200
    assert "loadConversations" in script.text
    assert "/api/conversations" in script.text


def test_web_page_introduces_weifeng_ai_avatar():
    response = TestClient(app).get("/")

    assert response.status_code == 200
    html = response.text
    assert "别有锋魏" in html
    assert "主理人" in html
    assert "专业投资人" in html
    assert "AI 分身" in html
    assert "行业分析专家 Agent" not in html


def test_web_page_has_weifeng_opening_message():
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    assert "你好，我是魏锋的 AI 分身" in html
    assert "商业判断入口" not in html
    assert "投资人和创业者的双重视角" in html
    assert "谁付费，为什么现在愿意付费" in html
    assert "Time for Money" in html
    assert "Asset for Money" in html
    assert "不讨好、不编造" in html

    script = client.get("/web-app.js").text
    assert "renderOpeningMessage" in script
    assert '].join("\\n");' in script
    assert '].join("\\\\n");' not in script
    assert '].join("\n");' not in script
    assert "${OPENING_MESSAGE}\\n\\n${note}" in script
    assert "${OPENING_MESSAGE}\\\\n\\\\n${note}" not in script


def test_web_page_uses_streaming_chat_with_thinking_state():
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    script = client.get("/web-app.js").text
    assert "/api/conversations/${conversationId}/chat/stream" in script
    assert "readStreamingResponse" in script
    assert "agent_thinking" in script
    assert "thinking" in html
    assert "/api/conversations/${conversationId}/messages" in script


def test_web_page_renders_stream_chunks_incrementally():
    script = TestClient(app).get("/web-app.js").text

    assert "STREAM_RENDER_INTERVAL_MS" in script
    assert "function enqueueAssistantChunk" in script
    assert "async function flushAssistantChunks" in script
    assert "state.chunkQueue.push" in script
    assert "await state.flushPromise" in script


def test_web_page_exposes_stable_button_handlers():
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    script = client.get("/web-app.js").text
    assert 'type="button" id="createBtn"' in html
    assert 'type="button" id="createTempBtn"' in html
    assert 'type="button" class="secondary userPreset active" data-user-id="test_user_a"' in html
    assert 'window.createConversationFromButton = createConversation;' in script
    assert 'window.switchPresetUser = switchPresetUser;' in script
    assert "window.__weifengPageReady = true;" in script


def test_web_page_uses_external_script_for_browser_compatibility():
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    assert '<script src="/web-app.js?v=' in html
    assert "<script>" not in html

    script = client.get("/web-app.js")
    assert script.status_code == 200
    assert script.headers["Cache-Control"] == "no-store"
    assert script.headers["Content-Type"].startswith("application/javascript")
    assert "window.__weifengPageReady = true;" in script.text
