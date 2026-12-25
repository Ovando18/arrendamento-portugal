"""Paleta e CSS do painel. As cores base também estão em .streamlit/config.toml."""

import streamlit as st

VERDE, VERDE_ESCURO = "#006600", "#004D00"
BORDO, DOURADO = "#A31621", "#C5A059"
TEXTO, TEXTO_SUAVE = "#1E293B", "#64748B"
BORDA, FUNDO, CARTAO = "#E2E8F0", "#F8F9FA", "#FFFFFF"

_CSS = f"""
<style>
.block-container {{ padding-top: 3.5rem; padding-bottom: 3rem; max-width: 1320px; }}

.ar-topo {{ border-bottom: 2px solid {DOURADO}; padding-bottom: .9rem; margin-bottom: .4rem; }}
.ar-topo h1 {{ color: {VERDE}; font-size: 1.9rem; font-weight: 700; margin: 0; padding: 0; letter-spacing: -.01em; }}
.ar-topo p {{ color: {TEXTO_SUAVE}; margin: .25rem 0 0; }}

.ar-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: .8rem; margin: .6rem 0 1rem; }}
.ar-kpi {{ background: {CARTAO}; border: 1px solid {BORDA}; border-radius: 10px; padding: .9rem 1.1rem; }}
.ar-kpi span {{ display: block; color: {TEXTO_SUAVE}; font-size: .84rem; }}
.ar-kpi strong {{ display: block; color: {TEXTO}; font-size: 1.45rem; line-height: 1.35; }}

[class*="st-key-cartao_"] {{ background: {CARTAO}; }}
.ar-titulo {{ font-weight: 600; color: {TEXTO}; line-height: 1.35; overflow-wrap: anywhere; }}
.ar-local, .ar-meta {{ color: {TEXTO_SUAVE}; font-size: .86rem; }}
.ar-filtros + .ar-meta {{ margin-bottom: .6rem; }}
.ar-preco {{ font-size: 1.35rem; font-weight: 700; color: {TEXTO}; margin: .3rem 0 .1rem; }}
.ar-preco small {{ font-size: .85rem; font-weight: 400; color: {TEXTO_SUAVE}; }}
.ar-badges {{ display: flex; flex-wrap: wrap; gap: .3rem; margin: .5rem 0 .2rem; }}
.ar-badge {{ font-size: .75rem; padding: .12rem .5rem; border-radius: 6px; border: 1px solid {BORDA};
  color: {TEXTO}; background: {FUNDO}; }}
.ar-badge.portal {{ color: {VERDE}; border-color: {VERDE}; background: {CARTAO}; font-weight: 600; }}
.ar-badge.demo {{ color: {BORDO}; border-color: {BORDO}; background: {CARTAO}; font-weight: 600; }}

.ar-filtros {{ font-size: .84rem; color: {TEXTO}; margin: .35rem 0 .5rem; line-height: 1.5; }}
.ar-filtros b {{ font-weight: 600; }}
.ar-filtros .confirmar b {{ color: #7A5C1E; }}
.ar-filtros .manual b {{ color: {BORDO}; }}

[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseLinkButton-primary"]:hover,
[data-testid="stBaseButton-primaryFormSubmit"]:hover {{ background: {VERDE_ESCURO}; border-color: {VERDE_ESCURO}; }}
[data-testid="stSidebar"] {{ border-right: 1px solid {BORDA}; }}
</style>
"""


def aplicar_estilos() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
