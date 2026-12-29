"""Contrato do CSV, limpeza e relatório de qualidade."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

LOGGER = logging.getLogger(__name__)
COLUMNS = (
    "pedido_id", "data", "produto", "categoria", "cliente_id", "cidade",
    "canal", "quantidade", "preco_unitario", "status",
)
TEXT_COLUMNS = ("pedido_id", "produto", "categoria", "cliente_id", "cidade", "canal")
STATUSES = {"concluido", "cancelado"}


class DataQualityError(ValueError):
    """O arquivo não atende ao contrato mínimo de dados."""


def clean_sales(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Limpa sem fabricar datas ou valores; devolve dados e auditoria."""
    # Etapa 1: conferir colunas e remover somente linhas exatamente iguais.
    df = raw.copy()
    df.columns = df.columns.astype(str).str.strip()
    missing = sorted(set(COLUMNS) - set(df.columns))
    if missing:
        raise DataQualityError(f"Colunas obrigatórias ausentes: {', '.join(missing)}")
    df = df.loc[:, list(COLUMNS)]
    input_rows = len(df)
    duplicate_rows = int(df.duplicated().sum())
    df = df.drop_duplicates().copy()
    for column in TEXT_COLUMNS:
        df[column] = df[column].astype("string").str.strip()
    # Etapa 2: padronizar datas, números e status sem inventar valores ausentes.
    df["status"] = df["status"].astype("string").str.strip().str.lower()
    # Apenas ID duplicado não basta para descartar: um pedido pode ter vários itens.
    df["data"] = pd.to_datetime(df["data"].astype("string").str.strip(), format="%Y-%m-%d", errors="coerce")
    df["quantidade"] = pd.to_numeric(df["quantidade"].astype("string").str.strip(), errors="coerce")
    df["preco_unitario"] = pd.to_numeric(df["preco_unitario"].astype("string").str.strip(), errors="coerce")
    bad_id = df["pedido_id"].isna() | df["pedido_id"].eq("")
    bad_status = ~df["status"].isin(STATUSES)
    bad_quantity = df["quantidade"].isna() | df["quantidade"].le(0)
    bad_price = df["preco_unitario"].isna() | df["preco_unitario"].lt(0)
    invalid_date = df["data"].isna()
    # Uma venda sem valor/ID/status não pode alimentar indicadores financeiros.
    rejected = bad_id | bad_status | bad_quantity | bad_price
    audit = {
        # Etapa 3: contar problemas para explicar qualquer exclusão no relatório.
        "input_rows": input_rows,
        "exact_duplicates_removed": duplicate_rows,
        "invalid_dates": int(invalid_date.sum()),
        "invalid_dates_on_completed": int((invalid_date & df["status"].eq("concluido")).sum()),
        "missing_order_ids": int(bad_id.sum()),
        "unknown_statuses": int(bad_status.sum()),
        "invalid_quantities": int(bad_quantity.sum()),
        "invalid_prices": int(bad_price.sum()),
        "rejected_rows": int(rejected.sum()),
        "rows_after_cleaning": int((~rejected).sum()),
        "rules": [
            "Remover somente linhas integralmente duplicadas.",
            "Aparar espaços e padronizar status para minúsculas.",
            "Rejeitar linhas sem pedido, status conhecido, quantidade positiva ou preço não negativo.",
            "Preservar pedidos com data inválida; mês vazio e exclusão apenas de séries temporais.",
            "Receita = quantidade × preço unitário, inclusive para cancelados; receita de vendas soma somente concluídos.",
        ],
    }
    df = df.loc[~rejected].copy()
    df["mes"] = df["data"].dt.strftime("%Y-%m")
    df["receita"] = (df["quantidade"] * df["preco_unitario"]).round(2)
    LOGGER.info("Auditoria de dados: %s", audit)
    return df.reset_index(drop=True), audit


def load_and_clean(source: Path) -> tuple[pd.DataFrame, dict]:
    try:
        raw = pd.read_csv(source, dtype="string", encoding="utf-8-sig")
    except (OSError, UnicodeError, pd.errors.ParserError) as exc:
        raise DataQualityError(f"Não foi possível ler o CSV: {source.name}") from exc
    return clean_sales(raw)


def export_clean(df: pd.DataFrame, audit: dict, target: Path, audit_path: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    output = df.copy()
    output["data"] = output["data"].dt.strftime("%Y-%m-%d")
    output.to_csv(target, index=False, sep=";", decimal=",", encoding="utf-8")
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
