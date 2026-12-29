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
    for name in ("top_products", "top_cities_by_orders", "audience_summary"):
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
