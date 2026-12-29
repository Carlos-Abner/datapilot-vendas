"""Indicadores determinísticos, reutilizados pelo painel e pelas ferramentas."""

from __future__ import annotations

import pandas as pd


def completed(df: pd.DataFrame) -> pd.DataFrame:
    # Etapa 1: receitas e volumes usam apenas pedidos concluídos.
    return df.loc[df["status"].eq("concluido")]


def total_revenue(df: pd.DataFrame) -> float:
    return round(float(completed(df)["receita"].sum()), 2)


def total_orders(df: pd.DataFrame) -> int:
    return int(completed(df)["pedido_id"].nunique())


def products_sold(df: pd.DataFrame) -> int:
    return int(completed(df)["quantidade"].sum())


def unique_clients(df: pd.DataFrame) -> int:
    return int(completed(df)["cliente_id"].nunique())


def average_ticket(df: pd.DataFrame) -> float:
    return round(total_revenue(df) / total_orders(df), 2) if total_orders(df) else 0.0


def revenue_per_client(df: pd.DataFrame) -> float:
    return round(total_revenue(df) / unique_clients(df), 2) if unique_clients(df) else 0.0


def cancellation_rate(df: pd.DataFrame) -> float:
    """Pedidos cancelados / todos os pedidos, incluindo os sem data válida."""
    # Etapa 2: cancelamentos precisam considerar todos os pedidos no denominador.
    count = int(df["pedido_id"].nunique())
    cancelled = int(df.loc[df["status"].eq("cancelado"), "pedido_id"].nunique())
    return round(cancelled / count * 100, 2) if count else 0.0


def monthly_revenue(df: pd.DataFrame) -> pd.DataFrame:
    valid = completed(df).dropna(subset=["data"])
    return (valid.groupby("mes", as_index=False, observed=True)["receita"]
            .sum().sort_values("mes").reset_index(drop=True))


def top_cities(df: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    return (completed(df).groupby("cidade", as_index=False, observed=True)["receita"]
            .sum().sort_values("receita", ascending=False).head(limit).reset_index(drop=True))


def sales_summary(df: pd.DataFrame) -> dict:
    return {
        "receita_total": total_revenue(df), "pedidos_concluidos": total_orders(df),
        "ticket_medio": average_ticket(df), "clientes_unicos": unique_clients(df),
        "produtos_vendidos": products_sold(df), "receita_media_por_cliente": revenue_per_client(df),
        "taxa_cancelamento_percentual": cancellation_rate(df),
    }


def period_summary(df: pd.DataFrame, start: str, end: str) -> dict:
    """Período inclusivo; data inválida não pertence a nenhum período."""
    # Etapa 3: validar limites antes de recortar as datas.
    try:
        initial = pd.Timestamp(start)
        final = pd.Timestamp(end)
    except (ValueError, TypeError) as exc:
        raise ValueError("Datas devem estar no formato AAAA-MM-DD.") from exc
    if initial > final:
        raise ValueError("A data inicial deve ser anterior ou igual à final.")
    selected = df.loc[df["data"].between(initial, final)]
    return {"inicio": start, "fim": end, **sales_summary(selected)}
