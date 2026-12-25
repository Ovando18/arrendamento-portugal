"""ArrendaRadar Portugal: painel de pesquisa de imóveis para arrendamento."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from data.portugal_locations import concelhos, distritos, regioes
from providers import scraper_service as dados
from providers.url_builders import (
    CONTRATOS, EXTRAS, ORDENACOES, PORTAIS, TIPOLOGIAS, TIPOS, Filtros, construir_links,
)
from ui import components as ui
from ui.styles import aplicar_estilos

POR_PAGINA = 12
ESTADOS = ["A contactar", "Contactado", "Visita marcada", "Proposta enviada", "Descartado"]
TODOS = "Todos"

st.set_page_config(page_title="ArrendaRadar Portugal", page_icon=":material/home_work:", layout="wide")
aplicar_estilos()

ss = st.session_state
ss.setdefault("anuncios", {})    # id -> anúncio recolhido, importado ou manual
ss.setdefault("favoritos", {})   # id -> anúncio com estado e nota
ss.setdefault("versao_favoritos", 0)
ss.setdefault("demo", True)
if ss.pop("desligar_demo", False):
    ss.demo = False  # tem de ser alterado antes de o interruptor ser desenhado


# ------------------------------------------------------------------------- Ações
def juntar_anuncios(novos: list[dict]) -> None:
    """Junta anúncios reais e desliga a demonstração, para não misturar as médias."""
    ss.anuncios.update({a["id"]: a for a in novos})
    ss.desligar_demo = True


def alternar_favorito(anuncio: dict) -> None:
    if ss.favoritos.pop(anuncio["id"], None) is None:
        ss.favoritos[anuncio["id"]] = {**anuncio, "estado": ESTADOS[0], "nota": ""}
    ss.versao_favoritos += 1


def limpar_anuncios() -> None:
    ss.anuncios = {}
    ss.pop("coleta", None)


# ----------------------------------------------------------------------- Sidebar
def barra_lateral() -> Filtros:
    with st.sidebar:
        st.header("Filtros")
        # A chave inclui o nível acima: mudar de região ou distrito repõe os seguintes.
        regiao = st.selectbox("Região", [TODOS, *regioes()], format_func=lambda x: "Todo o país" if x == TODOS else x)
        regiao = None if regiao == TODOS else regiao
        distrito = st.selectbox("Distrito ou ilha", [TODOS, *distritos(regiao)], key=f"distrito_{regiao}")
        distrito = None if distrito == TODOS else distrito
        concelho = st.selectbox("Concelho", [TODOS, *concelhos(distrito or "")], key=f"concelho_{distrito}",
                                disabled=distrito is None,
                                help="Escolha primeiro o distrito.")
        concelho = None if concelho == TODOS else concelho

        st.divider()
        tipos = st.multiselect("Tipo de imóvel", TIPOS, default=["Apartamento"], placeholder="Todos os tipos")
        tipologias = st.pills("Tipologia", TIPOLOGIAS, selection_mode="multi",
                              help="T2 significa dois quartos. Não se aplica a quartos nem a espaços comerciais.")
        contrato = st.selectbox("Tipo de contrato", CONTRATOS)

        st.divider()
        c1, c2 = st.columns(2)
        preco_min = c1.number_input("Preço mínimo (€)", 0, 50000, None, 50, placeholder="Sem mínimo")
        preco_max = c2.number_input("Preço máximo (€)", 0, 50000, 2000, 50, placeholder="Sem máximo")
        area_min = c1.number_input("Área mínima (m²)", 0, 5000, None, 5, placeholder="Opcional")
        area_max = c2.number_input("Área máxima (m²)", 0, 5000, None, 5, placeholder="Opcional")
        if preco_min and preco_max and preco_min > preco_max:
            st.warning("O preço mínimo é maior que o máximo. Os valores foram trocados.")
            preco_min, preco_max = preco_max, preco_min
        if area_min and area_max and area_min > area_max:
            st.warning("A área mínima é maior que a máxima. Os valores foram trocados.")
            area_min, area_max = area_max, area_min

        extras = st.multiselect("Características", list(EXTRAS), format_func=EXTRAS.get, placeholder="Qualquer")

        st.divider()
        portais = st.multiselect("Portais", list(PORTAIS), placeholder="Todos os portais")
        ordenacao = st.selectbox("Ordenar por", ORDENACOES)

        st.divider()
        st.toggle("Mostrar dados de demonstração", key="demo",
                  help="Anúncios fictícios para conhecer o painel. São desligados ao adicionar anúncios reais.")
    return Filtros(regiao, distrito, concelho, tuple(tipos), tuple(tipologias or ()), contrato,
                   preco_min or None, preco_max or None, area_min or None, area_max or None,
                   tuple(extras), tuple(portais), ordenacao)


# ------------------------------------------------------------- Aba 1: resultados
def secao_links(filtros: Filtros, links: list) -> None:
    st.subheader("Pesquisar nos portais")
    if not links:
        st.info("Nenhum dos portais escolhidos tem este tipo de imóvel. Adicione portais ou mude o tipo.")
        return
    st.caption("Cada botão abre o site do portal com a sua pesquisa. O cartão indica o que falta ajustar no site."
               + ("" if filtros.distrito_efetivo else " Escolha um distrito para links mais precisos."))
    for inicio in range(0, len(links), 3):
        for coluna, link in zip(st.columns(3), links[inicio:inicio + 3]):
            with coluna:
                ui.cartao_link(link)


def secao_adicionar(filtros: Filtros, links: list) -> None:
    with st.expander("Adicionar anúncios ao painel", icon=":material/add_circle:"):
        coleta, importar, manual = st.tabs(["Coleta automática", "Importar CSV", "Adicionar um anúncio"])

        with coleta:
            st.write("Lê a primeira página de cada pesquisa acima. Muitos portais bloqueiam este acesso; "
                     "nesse caso, use o link direto e adicione os anúncios que lhe interessam.")
            if st.button("Tentar coleta automática", type="primary", disabled=not links):
                with st.spinner(f"A contactar {len(links)} pesquisa(s)…"):
                    resultados = dados.coletar(links, filtros)
                ss.coleta = [(r.portal, r.grupo, r.ok, r.mensagem) for r in resultados]
                novos = [a for r in resultados for a in r.anuncios]
                if novos:
                    juntar_anuncios(novos)
                    st.rerun()
            for portal, grupo, ok, mensagem in ss.get("coleta", []):
                icone = ":material/check_circle:" if ok else ":material/block:"
                st.markdown(f"{icone} **{portal}** ({grupo.lower()}): {mensagem}")

        with importar:
            st.write("A primeira linha deve ter os nomes das colunas. Só `preco` é obrigatória.")
            st.download_button("Baixar modelo CSV", dados.modelo_csv, "arrendaradar_modelo.csv", "text/csv",
                               on_click="ignore", icon=":material/download:")
            with st.form("importar", clear_on_submit=True):
                ficheiro = st.file_uploader("Arquivo CSV", type=["csv", "txt"])
                colado = st.text_area("Ou cole o conteúdo", placeholder="titulo;concelho;tipologia;preco;area;url")
                enviar = st.form_submit_button("Importar anúncios", type="primary")
            if enviar:
                novos, avisos = dados.importar_csv(ficheiro.getvalue() if ficheiro else colado)
                ss.avisos = avisos
                if novos:
                    juntar_anuncios(novos)
                    ss.mensagem = f"{len(novos)} anúncio(s) importado(s)."
                st.rerun()

        with manual:
            distrito = st.selectbox("Distrito do anúncio", distritos(),
                                    index=distritos().index(filtros.distrito_efetivo or "Lisboa"))
            with st.form("manual", clear_on_submit=True):
                titulo = st.text_input("Título")
                url = st.text_input("Link do anúncio", placeholder="https://")
                c1, c2, c3 = st.columns(3)
                concelho = c1.selectbox("Concelho do anúncio", concelhos(distrito))
                portal = c2.selectbox("Portal", [*PORTAIS, "Outro"])
                contrato = c3.selectbox("Contrato", CONTRATOS)
                tipo = c1.selectbox("Tipo", TIPOS)
                tipologia = c2.selectbox("Tipologia do anúncio", ["", *TIPOLOGIAS],
                                         format_func=lambda t: t or "Não se aplica")
                publicado = c3.date_input("Data de publicação", date.today(), format="DD/MM/YYYY")
                preco = c1.number_input("Preço (€/mês)", 0, 50000, None, 50)
                area = c2.number_input("Área útil (m²)", 0, 5000, None, 5)
                extras = st.multiselect("Características do anúncio", list(EXTRAS), format_func=EXTRAS.get)
                if st.form_submit_button("Adicionar anúncio", type="primary"):
                    anuncio = dados.normalizar({
                        "titulo": titulo or f"{tipo} {tipologia} em {concelho}", "url": url, "distrito": distrito,
                        "concelho": concelho, "portal": portal, "contrato": contrato, "tipo": tipo,
                        "tipologia": tipologia, "data_publicacao": publicado.isoformat(), "preco": preco,
                        "area": area, **{e: True for e in extras},
                    }, "Manual")
                    if anuncio is None:
                        st.error("Indique o preço mensal do anúncio.")
                    elif url.strip() and not anuncio["url"]:
                        st.error("O link deve começar por https:// ou http://.")
                    else:
                        juntar_anuncios([anuncio])
                        ss.mensagem = "Anúncio adicionado."
                        st.rerun()

        if ss.anuncios:
            st.button(f"Remover os {len(ss.anuncios)} anúncios adicionados", on_click=limpar_anuncios,
                      icon=":material/delete:", help="Os favoritos são mantidos.")


def secao_anuncios(df: pd.DataFrame, total: int, filtros: Filtros) -> None:
    topo, modo = st.columns([3, 1], vertical_alignment="bottom")
    topo.subheader(f"Anúncios no painel ({len(df)})")
    vista = modo.segmented_control("Visualização", ["Cartões", "Tabela"], default="Cartões",
                                   label_visibility="collapsed") or "Cartões"
    if ss.demo:
        st.info("Inclui anúncios fictícios de demonstração. Os preços não são reais.", icon=":material/info:")
    if df.empty:
        st.write("Nenhum dos anúncios do painel corresponde aos filtros. Alargue o preço ou a localização."
                 if total else "Ainda não há anúncios no painel. Importe um CSV ou adicione um anúncio acima.")
        return
    em_falta = dados.dados_em_falta(df, filtros)
    if em_falta:
        st.caption(f"{em_falta} anúncio(s) não informam todos os dados filtrados. Continuam visíveis para que confirme.")

    if vista == "Tabela":
        ui.tabela(df)
    else:
        paginas = -(-len(df) // POR_PAGINA)
        pagina = st.pagination(paginas, key=f"pagina_{hash(filtros)}_{len(df)}") if paginas > 1 else 1
        fatia = df.iloc[(pagina - 1) * POR_PAGINA:pagina * POR_PAGINA].to_dict("records")
        for inicio in range(0, len(fatia), 3):
            for coluna, anuncio in zip(st.columns(3), fatia[inicio:inicio + 3]):
                with coluna:
                    ui.cartao_anuncio(anuncio, anuncio["id"] in ss.favoritos, alternar_favorito)
    ui.exportacao(df, "anuncios")


# ----------------------------------------------------------- Aba 2: estatísticas
def aba_estatisticas(df: pd.DataFrame) -> None:
    if df.empty:
        st.info("Os gráficos aparecem quando houver anúncios no painel que correspondam aos filtros.")
        return
    if ss.demo:
        st.info("Os gráficos incluem dados fictícios. Não os use como referência de mercado.", icon=":material/info:")
    c1, c2 = st.columns(2)
    dimensao = c1.selectbox("Comparar por", ["concelho", "distrito", "tipologia", "tipo", "portal"],
                            format_func={"concelho": "Concelho", "distrito": "Distrito", "tipologia": "Tipologia",
                                         "tipo": "Tipo de imóvel", "portal": "Portal"}.get)
    medida = c2.selectbox("Medida", ["eur_m2", "preco"],
                          format_func={"eur_m2": "Preço médio por m²", "preco": "Preço médio mensal"}.get)
    resumo = ui.resumo_por(df, dimensao, medida)
    if resumo.empty:
        st.info("Os anúncios visíveis não têm dados suficientes para esta comparação.")
    else:
        with st.container(border=True, key="cartao_medias"):
            nome = {"eur_m2": "Preço médio por m²", "preco": "Preço médio mensal"}[medida]
            st.markdown(f"**{nome}**" + (" (12 mais altos)" if len(resumo) > 12 and dimensao != "tipologia" else ""))
            ui.mostrar_grafico(ui.grafico_medias(resumo, dimensao, medida), "medias")
        with st.expander("Ver valores em tabela"):
            formato = st.column_config.NumberColumn(format="%.2f" if medida == "eur_m2" else "%.0f")
            st.dataframe(
                resumo.rename(columns={dimensao: "Grupo", "media": "Média", "mediana": "Mediana",
                                       "minimo": "Mínimo", "maximo": "Máximo", "n": "Anúncios"}),
                hide_index=True, width="stretch",
                column_config={c: formato for c in ("Média", "Mediana", "Mínimo", "Máximo")},
            )
    c1, c2 = st.columns(2)
    with c1.container(border=True, key="cartao_area"):
        st.markdown("**Preço em função da área**")
        ui.mostrar_grafico(ui.grafico_area_preco(df), "area_preco")
    with c2.container(border=True, key="cartao_distribuicao"):
        st.markdown("**Distribuição dos preços**")
        ui.mostrar_grafico(ui.grafico_distribuicao(df), "distribuicao")

    st.subheader("Comparar anúncios lado a lado")
    por_id = {a["id"]: a for a in df.to_dict("records")}
    escolhidos = st.multiselect("Escolha até 4 anúncios", list(por_id), max_selections=4, placeholder="Escolher anúncios",
                                format_func=lambda i: f"{por_id[i]['titulo']} ({ui.euros(por_id[i]['preco'])})")
    if escolhidos:
        def coluna(a: dict) -> list[str]:
            simnao = [("Não informado" if pd.isna(a[e]) else "Sim" if a[e] else "Não") for e in EXTRAS]
            return [ui.euros(a["preco"]), ui.numero(a["area"]), ui.euros(a["eur_m2"], 2), a["tipologia"] or "–",
                    a["tipo"] or "–", a["concelho"] or "–", a["portal"], *simnao]
        st.table(pd.DataFrame(
            {f"{n}. {por_id[i]['titulo']}": coluna(por_id[i]) for n, i in enumerate(escolhidos, 1)},
            index=["Preço mensal", "Área (m²)", "Preço por m²", "Tipologia", "Tipo", "Concelho", "Portal",
                   *EXTRAS.values()],
        ))


# --------------------------------------------------------------- Aba 3: favoritos
def aba_favoritos() -> None:
    st.caption("Os favoritos ficam só nesta sessão do navegador. Baixe o CSV para os guardar e volte a carregá-lo depois.")
    if ss.favoritos:
        ids = list(ss.favoritos)
        tabela = pd.DataFrame([ss.favoritos[i] for i in ids])[
            ["titulo", "estado", "nota", "concelho", "preco", "area", "portal", "url"]]
        tabela.insert(0, "remover", False)
        editada = st.data_editor(
            tabela, hide_index=True, width="stretch", key=f"editor_{ss.versao_favoritos}",
            disabled=["titulo", "concelho", "preco", "area", "portal", "url"],
            column_config={
                "remover": st.column_config.CheckboxColumn("Remover"),
                "titulo": "Anúncio", "concelho": "Concelho", "portal": "Portal",
                "preco": st.column_config.NumberColumn("€/mês", format="%.0f"),
                "area": st.column_config.NumberColumn("Área (m²)", format="%.0f"),
                "estado": st.column_config.SelectboxColumn("Estado", options=ESTADOS, required=True),
                "nota": st.column_config.TextColumn("Notas", width=300, max_chars=1000),
                "url": st.column_config.LinkColumn("Link", display_text="Abrir"),
            },
        )
        for i, linha in zip(ids, editada.to_dict("records")):
            ss.favoritos[i]["estado"] = linha["estado"]
            ss.favoritos[i]["nota"] = linha["nota"] if isinstance(linha["nota"], str) else ""
        marcados = [i for i, r in zip(ids, editada["remover"]) if r]
        if marcados and st.button(f"Remover {len(marcados)} favorito(s)", icon=":material/delete:"):
            for i in marcados:
                del ss.favoritos[i]
            ss.versao_favoritos += 1
            st.rerun()
        completa = dados.para_tabela(list(ss.favoritos.values()))
        completa["estado"] = [ss.favoritos[i]["estado"] for i in completa["id"]]
        completa["nota"] = [ss.favoritos[i]["nota"] for i in completa["id"]]
        ui.exportacao(completa, "favoritos")
    else:
        st.info("Ainda não tem favoritos. Use o botão Salvar nos anúncios da aba Busca & Resultados.")

    with st.expander("Carregar favoritos guardados"):
        with st.form("carregar_favoritos", clear_on_submit=True):
            ficheiro = st.file_uploader("CSV de favoritos", type=["csv"])
            if st.form_submit_button("Carregar favoritos") and ficheiro:
                novos, ss.avisos = dados.importar_csv(ficheiro.getvalue())
                for a in novos:
                    estado = a.get("estado")
                    ss.favoritos[a["id"]] = {**a, "nota": a.get("nota", ""),
                                             "estado": estado if estado in ESTADOS else ESTADOS[0]}
                ss.versao_favoritos += 1
                ss.mensagem = f"{len(novos)} favorito(s) carregado(s)."
                st.rerun()


# --------------------------------------------------------------------- Aba 4: guia
def aba_guia() -> None:
    st.caption("Informação geral, revista em dezembro de 2026 a partir de guias públicos. Não é aconselhamento "
               "jurídico ou fiscal: confirme as regras em vigor antes de assinar.")
    esquerda, direita = st.columns(2)
    with esquerda:
        with st.container(border=True, key="cartao_guia_1"):
            st.markdown("""
#### Documentos habituais
- Documento de identificação ou passaporte e, se aplicável, título de residência.
- **NIF**, necessário para o contrato e para as deduções no IRS.
- Últimos três recibos de vencimento e contrato de trabalho.
- Última declaração de IRS e nota de liquidação.
- Para quem chega do estrangeiro: comprovativo de rendimentos ou de poupanças e, por vezes, uma referência do senhorio anterior.
""")
        with st.container(border=True, key="cartao_guia_2"):
            st.markdown("""
#### Fiador
- Responde pela renda se o inquilino não pagar. É prática comum, mas não é obrigatório por lei.
- Costuma pedir-se alguém com rendimentos em Portugal.
- Sem fiador, pode propor uma caução dentro do limite legal, um seguro de renda ou uma garantia bancária.
""")
        with st.container(border=True, key="cartao_guia_3"):
            st.markdown("""
#### Caução e rendas antecipadas
- A caução pode ir até ao valor de **duas rendas** (artigo 1076.º do Código Civil).
- As rendas antecipadas exigem acordo escrito e não podem passar de **dois meses**.
- Na entrada, some a primeira renda, a antecipada e a caução. Com uma renda de 1.000 €, isso pode chegar a 4.000 € ou mais.
- Peça recibo de tudo e faça um registo com fotografias do estado da casa.
""")
    with direita:
        with st.container(border=True, key="cartao_guia_4"):
            st.markdown("""
#### IRS: dedução das rendas
- Pode deduzir 15% das rendas da habitação permanente. O limite geral é de **900 €** para rendas de 2026 e de **1.000 €** para rendas de 2027.
- O contrato tem de estar comunicado às Finanças e as rendas têm de ter recibo.
- Estudantes deslocados têm regras próprias.
""")
        with st.container(border=True, key="cartao_guia_5"):
            st.markdown("""
#### IRS Jovem e Porta 65
- O **IRS Jovem** não é um apoio à renda. Reduz o imposto sobre o trabalho até aos 35 anos, durante 10 anos de rendimentos: isenção de 100% no 1.º ano, 75% do 2.º ao 4.º, 50% do 5.º ao 7.º e 25% do 8.º ao 10.º.
- Em 2026, a parte isenta tem um teto de 29.542,15 € por ano (55 vezes o IAS).
- O **Porta 65 Jovem** apoia o pagamento da renda a jovens dos 18 aos 35 anos e já permite candidatura sem contrato assinado.
""")
        with st.container(border=True, key="cartao_guia_6"):
            st.markdown("""
#### Contrato e sinais de alerta
- Confirme quem é o proprietário pela caderneta predial ou pela certidão permanente.
- O contrato deve indicar prazo, renda, despesas incluídas, caução e regras de saída.
- A atualização anual das rendas em 2027 tem o coeficiente 1,0256, ou seja, até 2,56%, salvo outra regra no contrato.
- **Não transfira dinheiro antes de visitar a casa** e de confirmar quem a arrenda.
- Desconfie de preços muito abaixo da zona, de pressa para pagar e de proprietários sempre ausentes.
""")
    st.markdown("**Confirme nas fontes oficiais:** [Portal das Finanças](https://www.portaldasfinancas.gov.pt) · "
                "[Portal da Habitação](https://www.portaldahabitacao.pt) · "
                "[Diário da República](https://diariodarepublica.pt)")


# ------------------------------------------------------------------------- Página
filtros = barra_lateral()
links = construir_links(filtros)
todos = dados.para_tabela([*ss.anuncios.values(), *(dados.carregar_amostra() if ss.demo else [])])
visiveis = dados.filtrar(todos, filtros)

ui.cabecalho()
# Intervalo dos 50% centrais: não é distorcido por um anúncio muito caro ou muito barato.
faixa = "Sem dados"
if not visiveis.empty:
    q1, q3 = visiveis["preco"].quantile([0.25, 0.75])
    faixa = f"{ui.numero(q1)} a {ui.numero(q3)} €"
ui.kpis([
    ("Anúncios / links de pesquisa", f"{len(visiveis)} / {len(links)}"),
    ("Faixa de preço média", faixa),
    ("Portais ativos", f"{len(filtros.portais or PORTAIS)} de {len(PORTAIS)}"),
    ("Tipos selecionados", filtros.tipos[0] if len(filtros.tipos) == 1 else str(len(filtros.tipos)) if filtros.tipos else "Todos"),
])
if mensagem := ss.pop("mensagem", None):
    st.success(mensagem)
for aviso in ss.pop("avisos", []):
    st.warning(aviso)

busca, estatisticas, favoritos, guia = st.tabs([
    "Busca & Resultados", "Comparativo & Estatísticas", "Favoritos & Notas", "Guia Rápido de Arrendamento",
])
with busca:
    secao_links(filtros, links)
    secao_adicionar(filtros, links)
    secao_anuncios(visiveis, len(todos), filtros)
with estatisticas:
    aba_estatisticas(visiveis)
with favoritos:
    aba_favoritos()
with guia:
    aba_guia()
