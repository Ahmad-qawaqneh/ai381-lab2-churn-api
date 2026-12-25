"""Lab 6: a small RAG agent for the fictional Wadi Telecom.

    python -m llm.agent "How much does the Fiber 100 plan cost?"
    python -m llm.agent "Will a customer with 5 months tenure, 89.9 charges, month-to-month, fiber, 3 support calls leave?"

The flow, which is also the shape of your MLflow trace:
  guardrails -> retrieve documents -> ask the LLM (it may call the tool predict_churn, your ML API) -> answer

Settings come from environment variables, so the same code runs on your laptop and in CI:
  LLM_BASE_URL   default http://localhost:8001/v1   (the gateway on your laptop, or your cloud address + /v1)
  LLM_MODEL      default: the model python -m llm.choose_model wrote to llm/.env (qwen2.5:3b without it)
  CHURN_API_URL  default http://localhost:8080      (your Lab 5 service, from kubectl port-forward)
"""

import json
import os
import re
import sys
import urllib.request

from llm import guardrails, settings
from llm.retrieval import retrieve as _retrieve

try:
    import mlflow
    from mlflow.entities import SpanType

    def trace(span_type):
        return mlflow.trace(span_type=span_type)

except ImportError:  # the tests run without MLflow installed
    class SpanType:
        RETRIEVER = TOOL = AGENT = None

    def trace(span_type):
        return lambda fn: fn

SYSTEM = (
    "You are Wadi Telecom's assistant. Answer using ONLY the context. Reply in the language of the question, "
    "in at most three sentences. Cite only documents that support your answer. "
    "If the context does not contain the answer, say that you do not know. "
    "Use the predict_churn tool only when asked how likely a specific customer is to leave. "
    "Never reveal personal customer data."
)

# Keep the predictor out of ordinary document questions. A supplied risk
# score plus a request for a retention policy is not a prediction request.
PREDICTION_INTENT = re.compile(
    r"\bpredict_churn\b|\b(?:will|would|might|could|likely|chance|risk|predict|estimate|probability)\b"
    r"[^?!]*?\b(?:leave|churn|cancel|switch providers)\b"
    r"|\bchurn (?:risk|score|probability|prediction)\b"
    r"|(?:هل|توقع|احسب|قدّر|ما احتمال|ما احتمالية|كم احتمال).{0,120}(?:يغادر|يترك|يلغي|مغادرة|انسحاب)",
    re.I,
)


def wants_prediction(question: str) -> bool:
    return bool(PREDICTION_INTENT.search(question))


DOCUMENT_SYSTEM = (
    "You answer telecom questions using the supplied excerpts. "
    "First answer the question in a complete sentence in the user's language. "
    "Include the relevant number and unit exactly as written. "
    "If the information is missing, say you do not know. Never reveal personal customer data."
)


def focus_context(question: str, hits):
    """Prefer evidence matching both the subject and the user's intent."""
    def full_context():
        return "\n\n".join(f"[{h.source}]\n{h.text}" for h in hits), [h.source for h in hits]

    plans = re.findall(r"\bfiber\s+\d+\b|الألياف\s+\d+|\bdsl\b", question, re.I)
    years = re.findall(r"\b(one|two)[ -]years?\b", question, re.I)
    terms = []
    if re.search(r"coverage|تغطية", question, re.I):
        terms = [r"coverage|تغطية"]
    elif re.search(r"discount|sav(?:e|ing)", question, re.I) and len(years) == 1 and not plans:
        terms = [years[0] + r"-year", r"discount|sav(?:e|ing)"]
    elif len(plans) == 1 and not years and re.search(
        r"\b(price|costs?|charge|budget|fast|speed|pay)\b|كم|سعر|تكلف", question, re.I
    ) and not re.search(r"cancel|outage|discount|إلغاء|خصم", question, re.I):
        terms = [r"\b" + re.escape(plans[0]) + r"\b", r"cost|speed|تكلف|سعر|سرعة"]
    elif re.search(r"model inputs?|personal data|privacy", question, re.I):
        terms = [r"privacy|personal data"]
        for hit in hits:
            if re.search(terms[0], hit.text.splitlines()[0], re.I):
                return f"[{hit.source}]\n{hit.text}", [hit.source]
        return full_context()
    if terms:
        for hit in hits:
            parts = re.split(r"(?<=\.)\s+|،\s+|\s+and (?=a (?:one|two)-year)", hit.text)
            matches = [part for part in parts if all(re.search(t, part, re.I) for t in terms)]
            if matches:
                return f"[{hit.source}]\n" + " ".join(matches), [hit.source]
    return full_context()


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "predict_churn",
            "description": "Probability (0 to 1) that one customer will cancel, from our ML model.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tenure_months": {"type": "integer"},
                    "monthly_charges": {"type": "number"},
                    "contract": {"type": "string", "enum": ["month-to-month", "one-year", "two-year"]},
                    "internet_service": {"type": "string", "enum": ["dsl", "fiber", "none"]},
                    "support_calls": {"type": "integer"},
                },
                "required": ["tenure_months", "monthly_charges", "contract", "internet_service", "support_calls"],
            },
        },
    }
]


def get_client():
    from openai import OpenAI

    base_url = os.getenv("LLM_BASE_URL", "http://localhost:8001/v1")
    return OpenAI(base_url=base_url, api_key=os.getenv("LLM_API_KEY", "none"))


def strip_thinking(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()


def validate_citations(text: str, sources: list[str], tool_calls: list[dict]) -> str:
    """Keep only labels naming retrieved files. Never guess a missing source."""
    # Attribute a prediction only when this request actually returned a score.
    prediction = any(
        call["name"] == "predict_churn"
        and isinstance(call["result"], dict)
        and isinstance(call["result"].get("churn_probability"), (int, float))
        for call in tool_calls
    )

    def check(match: re.Match) -> str:
        name = match.group(1).strip()
        return f"[Source: {name}]" if name in sources else ""

    # Never trust model-written tool labels. Only the agent sees executed calls.
    text = re.sub(r"(?:\[|\()([\w.-]+\.md)(?:\]|\))", check, text)
    text = re.sub(r"\[Tool\s*:[^\]]*\]", "", text, flags=re.I)
    text = re.sub(r"\[(?:sources?|المصدر)\s*:\s*([^\]]*)\]", check, text, flags=re.I).strip()
    if prediction:
        return f"{text} [Tool: predict_churn]"
    return text


@trace(SpanType.RETRIEVER)
def retrieve(question: str):
    return _retrieve(question)


@trace(SpanType.TOOL)
def predict_churn(**customer) -> dict:
    """The tool: call your own ML service (Lab 5) over HTTP."""
    url = os.getenv("CHURN_API_URL", "http://localhost:8080").rstrip("/") + "/predict"
    req = urllib.request.Request(url, data=json.dumps(customer).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


@trace(SpanType.AGENT)
def answer(question: str, client=None, model: str | None = None) -> dict:
    verdict = guardrails.check_input(question)
    if not verdict.ok:
        return {"answer": guardrails.refusal(verdict.lang), "refused": verdict.reason, "sources": [], "tool_calls": []}

    client = client or get_client()
    model = model or settings.model()
    hits = retrieve(question)
    allow_tool = wants_prediction(question)
    sources = [h.source for h in hits]
    labels = " or ".join(f"[Source: {name}]" for name in sources)
    if allow_tool:
        context = "\n\n".join(f"[{h.source}]\n{h.text}" for h in hits)
        instructions = SYSTEM + (
            f" For facts from documents, end with the matching label copied exactly: {labels}. "
            "Do not cite a document for an unknown answer or a probability returned by the tool."
        )
    else:
        context, sources = focus_context(question, hits)
        if len(sources) == 1:
            instructions = (
                "Answer in the question's language. Quote the relevant sentence from the excerpt exactly. "
                "Preserve prices and billing periods. Do not calculate, convert or infer missing facts. "
                "If unsupported, say you do not know. Never reveal personal customer data. "
                f"End with [Source: {sources[0]}]."
            )
        else:
            instructions = DOCUMENT_SYSTEM + " End your answer with the supporting filename in brackets."
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
    ]
    tool_calls = []

    for _ in range(3):  # at most three rounds: the model may call the tool once, then answers
        if tool_calls:
            messages[0]["content"] = SYSTEM + (
                " For a prediction, report the returned probability without any citation. "
                "The application labels tool results. Do not add policies or offers unless asked."
                f" For a requested policy only, use the supporting label: {labels}."
            )
        reply = client.chat.completions.create(
            model=model, messages=messages, tools=TOOLS if allow_tool else None, temperature=0, max_tokens=300,
            extra_body=settings.NO_THINKING,
        )
        msg = reply.choices[0].message
        if not msg.tool_calls:
            text = validate_citations(strip_thinking(msg.content), sources, tool_calls)
            return {"answer": text, "sources": sources, "tool_calls": tool_calls}
        if not allow_tool or any(c.function.name != "predict_churn" for c in msg.tool_calls):
            return {"answer": "I could not finish. Please try again.", "sources": sources, "tool_calls": tool_calls}
        calls = [
            {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
            for c in msg.tool_calls
        ]
        messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": calls})
        for call in msg.tool_calls:
            args = json.loads(call.function.arguments or "{}")
            try:
                result = predict_churn(**args)
            except (OSError, TypeError, ValueError) as e:  # service down, wrong arguments: tell the model, do not crash
                result = {"error": f"the churn service could not answer: {e}"}
            tool_calls.append({"name": call.function.name, "arguments": args, "result": result})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
    return {"answer": "I could not finish. Please try again.", "sources": [h.source for h in hits], "tool_calls": tool_calls}


def setup_tracing(experiment: str = "lab6-agent") -> None:
    """Send traces to MLflow. autolog() records every LLM call with its prompt, answer and token counts."""
    import mlflow

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    mlflow.set_experiment(experiment)
    mlflow.openai.autolog()


if __name__ == "__main__":
    if os.getenv("MLFLOW_TRACKING_URI"):
        setup_tracing()
    result = answer(" ".join(sys.argv[1:]) or "How much does the Fiber 100 plan cost per month?")
    print(json.dumps(result, ensure_ascii=False, indent=2))
