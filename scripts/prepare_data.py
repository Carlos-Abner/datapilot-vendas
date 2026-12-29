"""Gera a base tratada e o relatório de auditoria a partir do CSV original."""

from pathlib import Path

from datapilot.preprocess import export_enriched, load_and_clean

root = Path(__file__).resolve().parents[1]
_, audit = load_and_clean(root / "data" / "vendas.csv")
export_enriched(root / "data" / "vendas.csv", root / "data_processed" / "vendas_clean.csv", audit, root / "data_processed" / "audit.json")
print(f"Dados preparados: {audit['rows_after_cleaning']} linhas; {audit['invalid_dates']} data(s) inválida(s).")
