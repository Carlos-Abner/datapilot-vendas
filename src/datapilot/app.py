"""Duas páginas Streamlit que compartilham os mesmos dados e filtros."""

from __future__ import annotations

import logging
from pathlib import Path

import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

from datapilot.llm import answer
from datapilot.metrics import monthly_revenue, sales_summary, top_cities
from datapilot.preprocess import DataQualityError, load_github_dataset

ROOT = Path(__file__).resolve().parents[2]
LOGGER = logging.getLogger(__name__)


def brl(value: float) -> str:
    return f"R$ {value:,.2f}".replace(",", "@").replace(".", ",").replace("@", ".")


@st.cache_data(show_spinner=False, ttl=300)
def data_from_github():
    """Recarrega os dois CSVs públicos em até cinco minutos."""
    return load_github_dataset()


def dashboard(df, audit):
    # Etapa 1: mostrar indicadores calculados sobre a seleção atual.
    st.title("DataPilot · Painel de vendas")
    st.caption("Indicadores auditáveis de vendas em 2025 · receita considera apenas pedidos concluídos")
    summary = sales_summary(df)
    a, b, c, d = st.columns(4)
    a.metric("Receita total", brl(summary["receita_total"]), border=True)
    b.metric("Pedidos concluídos", summary["pedidos_concluidos"], border=True)
    c.metric("Ticket médio", brl(summary["ticket_medio"]), border=True)
    d.metric("Receita por cliente", brl(summary["receita_media_por_cliente"]), border=True)

    # Etapa 2: gráficos do mesmo conjunto de pedidos filtrados.
    monthly = monthly_revenue(df)
    cities = top_cities(df)
    left, right = st.columns([1.5, 1])
    with left:
        st.subheader("Receita por mês")
        if monthly.empty:
            st.info("Sem pedidos concluídos com data válida para esta seleção.")
        else:
            figure = px.line(monthly, x="mes", y="receita", markers=True, color_discrete_sequence=["#a855f7"])
            figure.update_traces(line_width=3, marker_size=9, fill="tozeroy", fillcolor="rgba(168,85,247,0.12)")
            figure.update_layout(xaxis_title=None, yaxis_title="Receita (R$)", hovermode="x unified", height=375,
                                 margin={"l": 5, "r": 5, "t": 10, "b": 5}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(figure, width="stretch")
    with right:
        st.subheader("Top 5 cidades")
        if cities.empty:
            st.info("Sem receita para esta seleção.")
        else:
            figure = px.bar(cities.sort_values("receita"), x="receita", y="cidade", orientation="h",
                            color="receita", color_continuous_scale=["#1d4ed8", "#06b6d4", "#a855f7"])
            figure.update_layout(xaxis_title="Receita (R$)", yaxis_title=None, showlegend=False, coloraxis_showscale=False,
                                 height=375, margin={"l": 5, "r": 5, "t": 10, "b": 5}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(figure, width="stretch")
    with st.expander("Qualidade dos dados e regras dos indicadores"):
        st.write(f"Linhas originais: {audit['input_rows']} · datas inválidas: {audit['invalid_dates']} · duplicatas exatas removidas: {audit['exact_duplicates_removed']} · linhas rejeitadas: {audit['rejected_rows']}")
        st.write(f"Pedidos únicos nesta seleção: {df['pedido_id'].nunique()} · cancelamento: {summary['taxa_cancelamento_percentual']:.2f}%")
        st.caption("A taxa usa pedidos cancelados ÷ todos os pedidos da seleção. Datas inválidas permanecem na contagem geral, mas não entram no gráfico mensal.")


def chat(df):
    # Etapa 3: apresentar perguntas e respostas da sessão atual.
    st.title("Converse com os dados")
    st.caption("O modelo escolhe uma ferramenta; os números são calculados pelo Python sobre os filtros ativos.")
    messages = st.session_state.setdefault("messages", [])
    for item in messages:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
    question = st.chat_input("Pergunte sobre produtos, público, cidades ou períodos")
    if question:
        messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Consultando indicadores..."):
                response = answer(question, df)
            st.markdown(response)
        messages.append({"role": "assistant", "content": response})


def run():
    # Etapa 0: configurar a página, carregar CSV e aplicar filtros comuns.
    st.set_page_config(page_title="DataPilot", page_icon="📊", layout="wide")
    # Etapa 0: o .env da pasta atual prevalece sobre variáveis antigas do terminal.
    load_dotenv(ROOT / ".env", override=True)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    try:
        df, audit = data_from_github()
    except DataQualityError as exc:
        LOGGER.exception("Erro ao preparar os dados")
        st.error(f"Dados indisponíveis: {exc}")
        st.stop()
    with st.sidebar:
        st.header("Controle")
        st.caption("Filtre painel e conversa")
        categories = st.multiselect("Categorias", sorted(df["categoria"].dropna().unique().tolist()))
        st.caption("Sem seleção: todas as categorias.")
    filtered = df.loc[df["categoria"].isin(categories)] if categories else df
    page = st.navigation([
        st.Page(lambda: dashboard(filtered, audit), title="Painel", icon="📊", url_path="painel"),
        st.Page(lambda: chat(filtered), title="Converse com os dados", icon="💬", url_path="converse"),
    ])
    page.run()
