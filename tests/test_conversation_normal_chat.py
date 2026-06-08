from app.agent.graphs import conversation_graph


def test_normal_chat_node_uses_simple_llm_response(monkeypatch):
    captured = {}

    def fake_call_text(self, messages, task_type, **kwargs):
        captured["messages"] = messages
        captured["task_type"] = task_type
        return "\u4f60\u597d\uff0c\u5c0f\u8f69\u3002\u6211\u662f\u522b\u6709\u950b\u9b4f\u7684 AI \u5206\u8eab\uff0c\u4e5f\u53ef\u4ee5\u548c\u4f60\u505a\u7b80\u5355\u5bf9\u8bdd\u3002"

    monkeypatch.setattr(conversation_graph.LLMGateway, "call_text", fake_call_text)

    state = conversation_graph.normal_chat_node(
        {
            "user_id": "user_1",
            "conversation_id": "conv_1",
            "user_message": "\u6211\u53eb\u5c0f\u8f69",
            "intent": {
                "intent": "normal_chat",
                "is_industry_analysis": False,
                "boundary_reason": "\u95f2\u804a",
            },
            "errors": [],
        }
    )

    assert state["assistant_content"].startswith("\u4f60\u597d\uff0c\u5c0f\u8f69")
    assert state["result"]["type"] == "normal_chat"
    assert captured["task_type"] == "normal_chat"
    system_prompt = captured["messages"][0]["content"]
    assert "别有锋魏" in system_prompt
    assert "魏锋" in system_prompt
    assert "AI 分身" in system_prompt
    assert "\u4e0d\u542f\u52a8\u4e13\u5bb6\u5206\u6790" not in state["assistant_content"]
