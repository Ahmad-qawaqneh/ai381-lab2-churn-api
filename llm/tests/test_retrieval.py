from llm.retrieval import retrieve


def test_billing_terms_find_the_discount_without_rewriting_the_source():
    question = "What percentage discount applies when I commit to two years instead of paying month to month?"
    plans = retrieve(question)[0]
    assert plans.source == "01_plans.md"
    assert "two-year contract saves 15%" in plans.text


def test_equivalent_contract_spellings_return_the_same_hits():
    assert retrieve("one year vs month to month") == retrieve("one-year vs month-to-month")


def test_two_year_cancellation_still_finds_the_cancellation_policy():
    assert retrieve("Do I pay a fee if I cancel a two year contract early?")[0].source == "04_cancellation.md"
