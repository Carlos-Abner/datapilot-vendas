"""Gera a base tratada e o relatório de auditoria a partir do CSV original."""

from pathlib import Path

from datapilot.preprocess import export_clean, load_and_clean

root = Path(__file__).resolve().parents[1]
cleaned, audit = load_and_clean(root / "data" / "sales.csv")
export_clean(cleaned, audit, root / "data_processed" / "sales_clean.csv", root / "data_processed" / "audit.json")
print(f"Dados preparados: {audit['rows_after_cleaning']} linhas; {audit['invalid_dates']} data(s) inválida(s).")
