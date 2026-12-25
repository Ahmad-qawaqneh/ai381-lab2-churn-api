from llm.agent import focus_context, wants_prediction
from llm.retrieval import retrieve


def test_tool_routing_keeps_decimals_and_bilingual_requests():
    assert wants_prediction("Will the customer paying 79.5 for fiber leave?")
    assert wants_prediction("هل سيغادر العميل بعد خمس مكالمات دعم؟")
    assert not wants_prediction("What is the price of Fiber 500?")
    assert not wants_prediction("إذا كان احتمال المغادرة مرتفعاً، كم مدة الخصم؟")


def test_price_context_separates_neighboring_offers():
    question = "كم تكلفة باقة DSL؟"
    context, _ = focus_context(question, retrieve(question))
    assert "DSL" in context and "الألياف" not in context


def test_savings_not_confused_with_early_termination():
    question = "How much do I save with a one-year contract?"
    context, sources = focus_context(question, retrieve(question))
    assert "10%" in context and "50%" not in context
    assert sources == ["01_plans.md"]


def test_comparisons_keep_multiple_plans():
    question = "Compare the price of Fiber 100 and Fiber 500."
    context, _ = focus_context(question, retrieve(question))
    assert "25 JOD" in context and "39 JOD" in context
