"""Contrato do CSV, limpeza e relatório de qualidade."""

from __future__ import annotations

import csv
import io
import json
import logging
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pandas as pd

LOGGER = logging.getLogger(__name__)
COLUMNS = (
    "pedido_id", "data", "produto", "categoria", "cliente_id", "cidade",
    "canal", "quantidade", "preco_unitario", "status",
)
TEXT_COLUMNS = ("pedido_id", "produto", "categoria", "cliente_id", "cidade", "canal")
STATUSES = {"concluido", "cancelado"}
GITHUB_BASE = "https://raw.githubusercontent.com/Carlos-Abner/datapilot-vendas/main"
RAW_URL = f"{GITHUB_BASE}/data/vendas.csv"
CLEAN_URL = f"{GITHUB_BASE}/data_processed/vendas_clean.csv"
MAX_CSV_BYTES = 5_000_000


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


def fetch_public_csv(url: str) -> bytes:
    """Busca somente os dois CSVs públicos do projeto, com limite de tamanho."""
    if url not in {RAW_URL, CLEAN_URL}:
        raise DataQualityError("Origem de dados não permitida.")
    try:
        with urlopen(Request(url, headers={"User-Agent": "DataPilot/0.1"}), timeout=15) as response:
            data = response.read(MAX_CSV_BYTES + 1)
    except (OSError, HTTPError, URLError) as exc:
        raise DataQualityError("Não foi possível acessar os CSVs públicos no GitHub.") from exc
    if len(data) > MAX_CSV_BYTES:
        raise DataQualityError("O CSV do GitHub excede o limite de 5 MB.")
    return data


def load_github_dataset(fetch=fetch_public_csv) -> tuple[pd.DataFrame, dict]:
    """Confere o CSV acrescido de mês e receita contra as linhas originais."""
    try:
        raw_bytes = fetch(RAW_URL)
        clean_bytes = fetch(CLEAN_URL)
        original = list(csv.reader(io.StringIO(raw_bytes.decode("utf-8-sig"))))
        enriched = list(csv.reader(io.StringIO(clean_bytes.decode("utf-8-sig"))))
        if not original or not enriched or enriched[0] != original[0] + ["mes", "receita"]:
            raise DataQualityError("Cabeçalho de vendas_clean.csv diverge do arquivo original.")
        if len(original) != len(enriched):
            raise DataQualityError("Quantidade de linhas dos CSVs do GitHub não coincide.")
        for raw_row, enriched_row in zip(original[1:], enriched[1:]):
            if raw_row != enriched_row[:len(raw_row)]:
                raise DataQualityError("O CSV com colunas adicionais alterou dados originais.")
            try:
                month = date.fromisoformat(raw_row[1].strip()).strftime("%Y-%m")
            except (ValueError, TypeError):
                month = ""
            expected = Decimal(raw_row[7].strip()) * Decimal(raw_row[8].strip())
            if enriched_row[-2] != month or Decimal(enriched_row[-1]) != expected:
                raise DataQualityError("Mês ou receita não confere com o CSV original.")
        raw = pd.read_csv(io.BytesIO(raw_bytes), dtype="string", encoding="utf-8-sig")
    except (UnicodeError, csv.Error, IndexError, InvalidOperation, pd.errors.ParserError) as exc:
        raise DataQualityError("Formato de CSV inválido no GitHub.") from exc
    df, audit = clean_sales(raw)
    audit["github_clean_verified"] = True
    return df, audit


def export_enriched(source: Path, target: Path, audit: dict, audit_path: Path) -> None:
    """Acrescenta somente mês e receita, preservando os 10 campos originais."""
    with source.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(rows[0] + ["mes", "receita"])
        for row in rows[1:]:
            try:
                month = date.fromisoformat(row[1].strip()).strftime("%Y-%m")
            except (ValueError, TypeError):
                month = ""
            revenue = Decimal(row[7].strip()) * Decimal(row[8].strip())
            writer.writerow(row + [month, f"{revenue:.2f}"])
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
