"""Simula chamadas do modelo sem usar chave, internet ou cota gratuita."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from datapilot.llm import TOOLS, _run_chat, configured_model, execute_tool
from datapilot.preprocess import load_and_clean

SOURCE = Path(__file__).resolve().parents[1] / "data" / "vendas.csv"


def test_only_free_models(monkeypatch):
    monkeypatch.setenv("OPENROUTER_MODEL", "provider/paid-model")
    with pytest.raises(ValueError, match="apenas"):
        configured_model()
    monkeypatch.setenv("OPENROUTER_MODEL", "openrouter/free")
    assert configured_model() == "openrouter/free"


def test_tool_dispatch_and_period_arguments():
    df, _ = load_and_clean(SOURCE)
    assert execute_tool("period_summary", {"start": "2025-02-25", "end": "2025-02-25"}, df)["pedidos_concluidos"] == 1
    assert "erro" in execute_tool("unknown", {}, df)
    assert "erro" in execute_tool("sales_summary", {"unexpected": 1}, df)
    for name in ("top_products", "top_cities_by_orders", "audience_summary", "monthly_orders", "products_by_city", "products_by_month"):
        assert name in {tool["function"]["name"] for tool in TOOLS}
        assert execute_tool(name, {}, df)
    assert "erro" in execute_tool("top_products", {"limit": 100000}, df)


def test_model_receives_python_result():
    df, _ = load_and_clean(SOURCE)
    call = SimpleNamespace(id="tool-1", function=SimpleNamespace(name="cancellation_rate", arguments="{}"))
    replies = [
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=[call]))]),
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="A taxa de cancelamento é 10%.", tool_calls=[]))]),
    ]

    class FakeChat:
        def __init__(self):
            self.messages = []

        def send(self, **kwargs):
            self.messages.append(kwargs["messages"].copy())
            return replies.pop(0)

    fake = FakeChat()
    result = _run_chat(SimpleNamespace(chat=fake), "openrouter/free", [
        {"role": "system", "content": "dados"}, {"role": "user", "content": "cancelamento?"}
    ], df)
    assert "10%" in result
    assert json.loads(fake.messages[1][-1]["content"])["taxa_cancelamento_percentual"] == 10.0


def test_repeated_tool_call_is_calculated_once_and_gets_final_answer(monkeypatch):
    df, _ = load_and_clean(SOURCE)
    calls = []

    class FakeChat:
        def send(self, **kwargs):
            calls.append(kwargs)
            if kwargs.get("tool_choice") == "none":
                return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Use 27 pedidos concluídos."))])
            call = SimpleNamespace(id=f"t{len(calls)}", function=SimpleNamespace(name="monthly_orders", arguments="{}"))
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=[call]))])

    from datapilot import llm
    executions = []
    original = llm.execute_tool

    def spy(name, arguments, frame):
        executions.append(name)
        return original(name, arguments, frame)

    monkeypatch.setattr(llm, "execute_tool", spy)
    result = _run_chat(SimpleNamespace(chat=FakeChat()), "openrouter/free", [
        {"role": "system", "content": "dados"}, {"role": "user", "content": "mês?"}
    ], df)
    assert "27" in result
    assert executions == ["monthly_orders"]
    assert len(calls) == 3
    assert calls[-1]["tool_choice"] == "none"
