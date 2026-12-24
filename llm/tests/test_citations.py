from llm.agent import validate_citations


def test_keep_valid_source_even_if_ranked_second():
    text = "15% [Source: plans.md]"
    assert validate_citations(text, ["other.md", "plans.md"], []) == text


def test_no_guess_for_invented_or_missing_source():
    for text in ("Unknown [Source: file.md]", "Unknown [المصدر: fake.md]", "Unknown"):
        assert validate_citations(text, ["plans.md"], []) == "Unknown"


def test_tool_label_requires_a_real_prediction():
    failed = {"name": "predict_churn", "result": {"error": "timeout"}}
    assert validate_citations("Unknown [Tool: predict_churn]", [], [failed]) == "Unknown"
    success = {"name": "predict_churn", "result": {"churn_probability": 0.0}}
    assert validate_citations("0%", [], [success]) == "0% [Tool: predict_churn]"
