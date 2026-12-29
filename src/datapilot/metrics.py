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


def monthly_orders(df: pd.DataFrame) -> pd.DataFrame:
    # Etapa 3: contar pedidos concluídos distintos por mês, sem datas inválidas.
    valid = completed(df).dropna(subset=["data"])
    return (valid.groupby("mes", as_index=False, observed=True)["pedido_id"]
            .nunique().rename(columns={"pedido_id": "pedidos_concluidos"})
            .sort_values("mes").reset_index(drop=True))


def top_cities(df: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    return (completed(df).groupby("cidade", as_index=False, observed=True)["receita"]
            .sum().sort_values("receita", ascending=False).head(limit).reset_index(drop=True))


def top_cities_by_orders(df: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    # Etapa 4: contar pedidos distintos por cidade, sem confundir volume com receita.
    return (completed(df).groupby("cidade", as_index=False, observed=True)["pedido_id"]
            .nunique().rename(columns={"pedido_id": "pedidos_concluidos"})
            .sort_values(["pedidos_concluidos", "cidade"], ascending=[False, True])
            .head(limit).reset_index(drop=True))


def top_products(df: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    # Etapa 5: ranquear produtos pelas unidades vendidas, com desempate estável.
    return (completed(df).groupby("produto", as_index=False, observed=True)
            .agg(unidades_vendidas=("quantidade", "sum"),
                 pedidos_concluidos=("pedido_id", "nunique"), receita=("receita", "sum"))
            .sort_values(["unidades_vendidas", "produto"], ascending=[False, True])
            .head(limit).reset_index(drop=True))


def products_by_city(df: pd.DataFrame) -> pd.DataFrame:
    # Etapa 6: comparar produtos dentro de cada cidade por unidades, com pedidos e receita.
    return (completed(df).groupby(["cidade", "produto"], as_index=False, observed=True)
            .agg(unidades_vendidas=("quantidade", "sum"),
                 pedidos_concluidos=("pedido_id", "nunique"), receita=("receita", "sum"))
            .sort_values(["cidade", "unidades_vendidas", "produto"],
                         ascending=[True, False, True]).reset_index(drop=True))


def products_by_month(df: pd.DataFrame) -> pd.DataFrame:
    # Etapa 7: preservar o cruzamento mensal por produto para responder sobre volume.
    valid = completed(df).dropna(subset=["data"])
    return (valid.groupby(["mes", "produto"], as_index=False, observed=True)
            .agg(unidades_vendidas=("quantidade", "sum"),
                 pedidos_concluidos=("pedido_id", "nunique"), receita=("receita", "sum"))
            .sort_values(["mes", "unidades_vendidas", "produto"],
                         ascending=[True, False, True]).reset_index(drop=True))


def audience_summary(df: pd.DataFrame) -> dict:
    # Etapa 6: perfis observáveis são clientes, canais e categorias; não há demografia.
    valid = completed(df)
    def breakdown(column: str) -> list[dict]:
        return (valid.groupby(column, as_index=False, observed=True)
                .agg(clientes_unicos=("cliente_id", "nunique"),
                     pedidos_concluidos=("pedido_id", "nunique"), receita=("receita", "sum"))
                .sort_values(["pedidos_concluidos", column], ascending=[False, True])
                .to_dict(orient="records"))
    return {"clientes_unicos": unique_clients(df), "por_cidade": breakdown("cidade"),
            "por_categoria": breakdown("categoria"), "por_canal": breakdown("canal"),
            "observacao": "Sem idade, gênero ou comportamento individual na base."}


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
