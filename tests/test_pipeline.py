"""Verifica regras de negócio e qualidade com o CSV da entrega."""

from pathlib import Path

import pandas as pd
import pytest

from datapilot.metrics import (
    audience_summary,
    monthly_orders,
    monthly_revenue,
    period_summary,
    products_by_city,
    products_by_month,
    sales_summary,
    top_cities,
    top_cities_by_orders,
    top_products,
)
from datapilot.preprocess import (
    CLEAN_URL,
    RAW_URL,
    DataQualityError,
    clean_sales,
    load_and_clean,
    load_github_dataset,
)

SOURCE = Path(__file__).resolve().parents[1] / "data" / "vendas.csv"


def test_real_data_audit_and_revenue():
    df, audit = load_and_clean(SOURCE)
    assert len(df) == 30
    assert audit["invalid_dates"] == 1
    assert audit["rejected_rows"] == 0
    assert pd.isna(df.loc[df["pedido_id"].eq("PED-0017"), "data"].iloc[0])
    summary = sales_summary(df)
    assert summary["pedidos_concluidos"] == 27
    assert summary["taxa_cancelamento_percentual"] == 10.0
    assert monthly_revenue(df)["receita"].sum() == pytest.approx(summary["receita_total"])
    assert len(top_cities(df)) == 5


def test_filter_keeps_dashboard_and_chat_calculations_aligned():
    df, _ = load_and_clean(SOURCE)
    selected = df.loc[df["categoria"].eq("Acessórios")]
    assert sales_summary(selected)["receita_total"] == pytest.approx(
        monthly_revenue(selected)["receita"].sum()
    )


def test_product_order_and_audience_rankings_use_distinct_definitions():
    df, _ = load_and_clean(SOURCE)
    products = top_products(df)
    cities = top_cities_by_orders(df)
    audience = audience_summary(df)
    assert products.iloc[0]["unidades_vendidas"] == df.loc[
        df["status"].eq("concluido") & df["produto"].eq(products.iloc[0]["produto"]), "quantidade"
    ].sum()
    assert cities.iloc[0]["pedidos_concluidos"] == df.loc[
        df["status"].eq("concluido") & df["cidade"].eq(cities.iloc[0]["cidade"]), "pedido_id"
    ].nunique()
    assert audience["clientes_unicos"] == sales_summary(df)["clientes_unicos"]
    assert sum(row["pedidos_concluidos"] for row in audience["por_canal"]) == 27
    assert top_products(df.loc[df["status"].eq("cancelado")]).empty


def test_monthly_orders_and_products_by_city_are_auditable():
    df, _ = load_and_clean(SOURCE)
    months = monthly_orders(df)
    assert months["pedidos_concluidos"].sum() == 27
    assert months.loc[months["mes"].eq("2025-02"), "pedidos_concluidos"].iloc[0] == 4
    city_products = products_by_city(df)
    assert city_products["unidades_vendidas"].sum() == 77
    assert city_products.loc[
        city_products["cidade"].eq("São Paulo") & city_products["produto"].eq("Mochila Urban"),
        "unidades_vendidas",
    ].iloc[0] == 8


def test_products_by_month_reconciles_with_monthly_totals():
    df, _ = load_and_clean(SOURCE)
    by_month = products_by_month(df)
    assert by_month.groupby("mes")["unidades_vendidas"].sum().sum() == 77
    assert by_month.groupby("mes")["receita"].sum().to_dict() == monthly_revenue(df).set_index("mes")["receita"].to_dict()
    assert by_month.loc[
        by_month["mes"].eq("2025-12") & by_month["produto"].eq("Mochila Urban"),
        "unidades_vendidas",
    ].iloc[0] == 3


def test_duplicates_are_exact_and_invalid_schema_is_rejected():
    raw = pd.read_csv(SOURCE, dtype="string")
    duplicated = pd.concat([raw, raw.iloc[[0]]], ignore_index=True)
    _, audit = clean_sales(duplicated)
    assert audit["exact_duplicates_removed"] == 1
    with pytest.raises(DataQualityError, match="Colunas obrigatórias"):
        clean_sales(raw.drop(columns=["pedido_id"]))


def test_period_validates_dates_and_includes_both_bounds():
    df, _ = load_and_clean(SOURCE)
    one_day = period_summary(df, "2025-02-25", "2025-02-25")
    assert one_day["pedidos_concluidos"] == 1
    with pytest.raises(ValueError, match="anterior"):
        period_summary(df, "2025-12-31", "2025-01-01")


def test_github_files_are_read_and_cross_checked():
    files = {
        RAW_URL: SOURCE.read_bytes(),
        CLEAN_URL: (SOURCE.parents[1] / "data_processed" / "vendas_clean.csv").read_bytes(),
    }
    df, audit = load_github_dataset(fetch=files.__getitem__)
    assert len(df) == 30
    assert audit["github_clean_verified"] is True
    files[CLEAN_URL] = files[CLEAN_URL].replace(b"759.60", b"999.99", 1)
    with pytest.raises(DataQualityError, match="Mês ou receita"):
        load_github_dataset(fetch=files.__getitem__)
