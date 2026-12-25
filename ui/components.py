"""Componentes visuais: cabeçalho, KPIs, cartões, gráficos e exportação."""

from __future__ import annotations

from html import escape
from typing import Callable

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from providers.scraper_service import para_csv, para_excel
from providers.url_builders import EXTRAS, PORTAIS, Link
from ui.styles import BORDA, CARTAO, TEXTO, TEXTO_SUAVE, VERDE

COLUNAS_TABELA = {
    "titulo": "Anúncio", "portal": "Portal", "concelho": "Concelho", "tipo": "Tipo",
    "tipologia": "Tipologia", "preco": "€/mês", "area": "Área (m²)", "eur_m2": "€/m²",
    "data_publicacao": "Publicado", "url": "Link", "origem": "Origem",
}


def numero(valor: float | None, casas: int = 0) -> str:
    """Formato português: 1.234,5"""
    if valor is None or pd.isna(valor):
        return "–"
    return f"{valor:,.{casas}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def euros(valor: float | None, casas: int = 0) -> str:
    return "–" if valor is None or pd.isna(valor) else f"{numero(valor, casas)} €"


def cabecalho() -> None:
    st.markdown(
        '<div class="ar-topo"><h1>ArrendaRadar Portugal</h1>'
        "<p>Pesquise casas para arrendar nos principais portais portugueses a partir de um só lugar.</p></div>",
        unsafe_allow_html=True,
    )


def kpis(itens: list[tuple[str, str]]) -> None:
    blocos = "".join(f'<div class="ar-kpi"><span>{escape(r)}</span><strong>{escape(v)}</strong></div>' for r, v in itens)
    st.markdown(f'<div class="ar-kpis">{blocos}</div>', unsafe_allow_html=True)


# ----------------------------------------------------------------------- Cartões
def cartao_link(link: Link) -> None:
    portal = PORTAIS[link.portal]
    linhas = [
        f'<div class="{classe}"><b>{rotulo}:</b> {escape(", ".join(lista))}</div>'
        for classe, rotulo, lista in (
            ("ok", "Já aplicados", link.aplicados),
            ("confirmar", "Confirme ao abrir", link.a_confirmar),
            ("manual", "Ajuste no site", link.manuais),
        ) if lista
    ]
    with st.container(border=True, height="stretch", key=f"cartao_{link.portal}_{link.grupo}"):
        st.markdown(
            f'<div class="ar-titulo">{escape(link.portal)} · {escape(link.grupo)}</div>'
            f'<div class="ar-meta">{escape(portal.foco)}</div>'
            f'<div class="ar-filtros">{"".join(linhas)}</div>'
            + (f'<div class="ar-meta">{escape(link.nota)}</div>' if link.nota else ""),
            unsafe_allow_html=True,
        )
        st.link_button(f"Abrir no {link.portal}", link.url, type="primary", width="stretch")


def cartao_anuncio(a: dict, favorito: bool, alternar: Callable[[dict], None]) -> None:
    local = ", ".join(dict.fromkeys(x for x in (a["concelho"], a["distrito"]) if x)) or "Local não informado"
    badges = [f'<span class="ar-badge portal">{escape(a["portal"])}</span>']
    if a["origem"] == "Demonstração":
        badges.append('<span class="ar-badge demo">Exemplo fictício</span>')
    badges += [f'<span class="ar-badge">{escape(x)}</span>' for x in (a["tipologia"], a["tipo"]) if x]
    badges += [f'<span class="ar-badge">{r}</span>' for e, r in EXTRAS.items() if pd.notna(a[e]) and a[e]]
    medidas = " · ".join(x for x in (
        f"{numero(a['area'])} m²" if pd.notna(a["area"]) else "Área não informada",
        f"{euros(a['eur_m2'], 2)}/m²" if pd.notna(a["eur_m2"]) else "",
        f"Publicado em {pd.Timestamp(a['data_publicacao']):%d/%m/%Y}" if a["data_publicacao"] else "",
    ) if x)
    with st.container(border=True, height="stretch", key=f"cartao_{a['id']}"):
        st.markdown(
            f'<div class="ar-titulo">{escape(a["titulo"])}</div><div class="ar-local">{escape(local)}</div>'
            f'<div class="ar-preco">{euros(a["preco"])} <small>/mês</small></div>'
            f'<div class="ar-meta">{medidas}</div><div class="ar-badges">{"".join(badges)}</div>',
            unsafe_allow_html=True,
        )
        with st.container(horizontal=True):
            st.button("Remover dos favoritos" if favorito else "Salvar", key=f"fav_{a['id']}",
                      icon=":material/star:" if favorito else ":material/star_outline:",
                      on_click=alternar, args=(a,))
            if a["url"]:
                st.link_button("Ver anúncio", a["url"])


def tabela(df: pd.DataFrame) -> None:
    st.dataframe(
        df[list(COLUNAS_TABELA)], hide_index=True, width="stretch",
        column_config={
            **{c: r for c, r in COLUNAS_TABELA.items()},
            "preco": st.column_config.NumberColumn("€/mês", format="%.0f"),
            "area": st.column_config.NumberColumn("Área (m²)", format="%.0f"),
            "eur_m2": st.column_config.NumberColumn("€/m²", format="%.2f"),
            "url": st.column_config.LinkColumn("Link", display_text="Abrir"),
        },
    )


def exportacao(df: pd.DataFrame, nome: str) -> None:
    with st.container(horizontal=True):
        st.download_button("Baixar CSV", lambda: para_csv(df), f"arrendaradar_{nome}.csv", "text/csv",
                           key=f"csv_{nome}", icon=":material/download:", on_click="ignore")
        st.download_button("Baixar Excel", lambda: para_excel(df), f"arrendaradar_{nome}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           key=f"xlsx_{nome}", icon=":material/table_view:", on_click="ignore")


# ---------------------------------------------------------------------- Gráficos
# Um só tom de verde: os gráficos comparam magnitudes, não identidades.
def _base(fig: go.Figure, altura: int, x: str = "", y: str = "") -> go.Figure:
    fig.update_layout(
        height=altura, margin=dict(l=8, r=24, t=8, b=8), showlegend=False, bargap=0.4,
        paper_bgcolor=CARTAO, plot_bgcolor=CARTAO, separators=",.",
        font=dict(color=TEXTO, size=13), hoverlabel=dict(bgcolor=CARTAO, bordercolor=BORDA, font_color=TEXTO),
    )
    eixo = dict(gridcolor=BORDA, zeroline=False, tickfont_color=TEXTO_SUAVE, title_font_color=TEXTO_SUAVE,
                automargin=True)
    fig.update_xaxes(title_text=x, **eixo)
    fig.update_yaxes(title_text=y, **eixo)
    return fig


def resumo_por(df: pd.DataFrame, dimensao: str, medida: str) -> pd.DataFrame:
    validos = df[df[dimensao].ne("") & df[medida].notna()]
    return (validos.groupby(dimensao)[medida].agg(media="mean", mediana="median", minimo="min", maximo="max", n="count")
            .reset_index())


def grafico_medias(resumo: pd.DataFrame, dimensao: str, medida: str, limite: int = 12) -> go.Figure:
    dados = resumo.nlargest(limite, "media").sort_values("media")
    if dimensao == "tipologia":
        dados = resumo.sort_values(dimensao, ascending=False)
    casas, unidade = (2, "€/m²") if medida == "eur_m2" else (0, "€/mês")
    fig = go.Figure(go.Bar(
        x=dados["media"], y=dados[dimensao], orientation="h",
        marker=dict(color=VERDE, cornerradius=4), width=0.6,
        text=[numero(v, casas) for v in dados["media"]], textposition="outside", cliponaxis=False,
        customdata=dados[["mediana", "n"]],
        hovertemplate=f"<b>%{{y}}</b><br>Média: %{{x:,.{casas}f}} {unidade}<br>"
                      f"Mediana: %{{customdata[0]:,.{casas}f}} {unidade}<br>%{{customdata[1]}} anúncio(s)<extra></extra>",
    ))
    _base(fig, max(200, 34 * len(dados) + 60), unidade)
    fig.update_xaxes(range=[0, dados["media"].max() * 1.12])
    fig.update_yaxes(showgrid=False, type="category")
    return fig


def grafico_area_preco(df: pd.DataFrame) -> go.Figure:
    d = df[df["area"].notna()]
    fig = go.Figure(go.Scatter(
        x=d["area"], y=d["preco"], mode="markers",
        marker=dict(color=VERDE, size=10, opacity=0.8, line=dict(color=CARTAO, width=2)),
        customdata=[[escape(t), escape(c or "Local não informado"), m]
                    for t, c, m in zip(d["titulo"], d["concelho"], d["eur_m2"])],
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<br>%{x:,.0f} m² · %{y:,.0f} €/mês"
                      "<br>%{customdata[2]:,.2f} €/m²<extra></extra>",
    ))
    _base(fig, 360, "Área útil (m²)", "€/mês")
    fig.update_yaxes(rangemode="tozero")
    return fig


def grafico_distribuicao(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure(go.Histogram(
        x=df["preco"], nbinsx=15, marker=dict(color=VERDE, cornerradius=4),
        hovertemplate="%{x} €/mês<br>%{y} anúncio(s)<extra></extra>",
    ))
    _base(fig, 360, "€/mês", "Anúncios")
    fig.update_layout(bargap=0.06)
    fig.update_yaxes(tickformat="d", rangemode="tozero")
    return fig


def mostrar_grafico(fig: go.Figure, chave: str) -> None:
    st.plotly_chart(fig, theme=None, key=chave, width="stretch", config={"displayModeBar": False})
