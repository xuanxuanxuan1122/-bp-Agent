from app.agent.graphs.conversation_graph import _subject_hint_from_message


def test_subject_hint_prefers_specific_direction_over_broad_intent_subject():
    question = "\u0041\u0049\u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f"
    hint = _subject_hint_from_message(question, "AI")

    assert hint == "\u0041\u0049\u521b\u4e1a\u8f85\u5bfc"


def test_subject_hint_prefers_pattern_over_full_question_intent_subject():
    question = "\u0041\u0049\u521b\u4e1a\u8f85\u5bfc\u8fd9\u4e2a\u65b9\u5411\u503c\u5f97\u505a\u5417\uff1f"
    hint = _subject_hint_from_message(question, question)

    assert hint == "\u0041\u0049\u521b\u4e1a\u8f85\u5bfc"


def test_subject_hint_extracts_common_how_about_question():
    question = "\u94f6\u53d1\u7ecf\u6d4e\u91cc\u505a\u966a\u8bca\u670d\u52a1\u600e\u4e48\u6837\uff1f"
    hint = _subject_hint_from_message(question, None)

    assert hint == "\u94f6\u53d1\u7ecf\u6d4e\u91cc\u505a\u966a\u8bca\u670d\u52a1"
