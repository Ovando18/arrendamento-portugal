"""Camada 1: links de pesquisa pré-filtrados para cada portal.

Os portais não documentam estes URLs e podem mudá-los. Por isso cada link diz o que
aconteceu a cada filtro ativo:

- aplicados:   está no URL e o padrão foi observado em páginas indexadas do portal;
- a_confirmar: está no URL, mas o padrão é inferido e convém conferir ao abrir;
- manuais:     o URL não o transporta e tem de ser ajustado no site.

Para corrigir um portal, basta editar a respetiva função `_nome_do_portal`.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import quote, urlencode

from data.portugal_locations import HOMONIMOS, LOCALIZACOES, capital, e_ilha

TIPOS = ["Apartamento", "Moradia (Casa)", "Estúdio/Loft", "Quarto", "Duplex", "Penthouse", "Comercial"]
TIPOLOGIAS = ["T0", "T1", "T2", "T3", "T4+"]

LONGO = "Longo prazo (tradicional / anual)"
TEMPORARIO = "Temporário / média duração (1 a 11 meses)"
FERIAS = "Férias / curta duração"
CONTRATOS = [LONGO, TEMPORARIO, FERIAS]

EXTRAS = {
    "mobilado": "Mobiliado",
    "animais": "Aceita animais",
    "garagem": "Garagem",
    "elevador": "Elevador",
    "varanda": "Varanda/Terraço",
    "despesas_incluidas": "Despesas incluídas",
    "certificado": "Certificação energética",
}

MENOR_PRECO, MAIOR_PRECO = "Menor preço", "Maior preço"
MAIS_RECENTE, MENOR_M2 = "Mais recente", "Menor €/m²"
ORDENACOES = [MENOR_PRECO, MAIOR_PRECO, MAIS_RECENTE, MENOR_M2]

# Os portais separam a pesquisa por categoria, logo há um link por grupo de tipos.
GRUPO_DO_TIPO = {
    "Apartamento": "Apartamentos", "Estúdio/Loft": "Apartamentos",
    "Duplex": "Apartamentos", "Penthouse": "Apartamentos",
    "Moradia (Casa)": "Moradias", "Quarto": "Quartos", "Comercial": "Comercial",
}


@dataclass(frozen=True)
class Filtros:
    regiao: str | None = None
    distrito: str | None = None
    concelho: str | None = None
    tipos: tuple[str, ...] = ("Apartamento",)
    tipologias: tuple[str, ...] = ()
    contrato: str = LONGO
    preco_min: int | None = None
    preco_max: int | None = None
    area_min: int | None = None
    area_max: int | None = None
    extras: tuple[str, ...] = ()
    portais: tuple[str, ...] = ()
    ordenacao: str = MENOR_PRECO

    @property
    def distrito_efetivo(self) -> str | None:
        """Uma região com um só distrito (Algarve) já determina o distrito."""
        if self.distrito:
            return self.distrito
        opcoes = list(LOCALIZACOES.get(self.regiao or "", {}))
        return opcoes[0] if len(opcoes) == 1 else None

    @property
    def local_texto(self) -> str:
        return self.concelho or self.distrito_efetivo or self.regiao or "Portugal"


@dataclass
class Link:
    portal: str
    grupo: str
    url: str
    aplicados: list[str] = field(default_factory=list)
    a_confirmar: list[str] = field(default_factory=list)
    manuais: list[str] = field(default_factory=list)
    nota: str = ""


@dataclass(frozen=True)
class Portal:
    nome: str
    dominio: str
    foco: str
    grupos: tuple[str, ...]
    construir: Callable[["_Pedido"], str]


class _Pedido:
    """Filtros de um grupo, com o registo do destino de cada filtro."""

    def __init__(self, f: Filtros, grupo: str):
        self.f, self.grupo = f, grupo
        self.distrito, self.concelho = f.distrito_efetivo, f.concelho
        self.nota = ""
        self._estado: dict[str, bool] = {}
        tipos = {t for t in f.tipos if GRUPO_DO_TIPO[t] == grupo}
        self.tipologias = f.tipologias if grupo in ("Apartamentos", "Moradias") else ()
        if tipos == {"Estúdio/Loft"} and not self.tipologias:
            self.tipologias = ("T0",)
        self.subtipos = [t for t in ("Duplex", "Penthouse") if t in tipos and "Apartamento" not in tipos]

    def usar(self, filtro: str, confirmado: bool = True) -> None:
        self._estado[filtro] = self._estado.get(filtro, True) and confirmado

    def ativos(self) -> list[str]:
        f = self.f
        nomes = []
        if f.regiao or self.distrito or self.concelho:
            nomes.append("Localização")
        if self.tipologias:
            nomes.append("Tipologia")
        nomes += self.subtipos
        if f.preco_min:
            nomes.append("Preço mínimo")
        if f.preco_max:
            nomes.append("Preço máximo")
        if f.area_min:
            nomes.append("Área mínima")
        if f.area_max:
            nomes.append("Área máxima")
        nomes.append("Contrato")
        nomes += [EXTRAS[e] for e in f.extras]
        nomes.append("Ordenação")
        return nomes

    def link(self, portal: str, url: str) -> Link:
        ativos = self.ativos()
        if self.concelho in HOMONIMOS and "Localização" in self._estado:
            self.usar("Localização", False)
            self.nota = self.nota or f"Existe mais de um concelho chamado {self.concelho}: confirme o local."
        return Link(
            portal, self.grupo, url,
            aplicados=[a for a in ativos if self._estado.get(a) is True],
            a_confirmar=[a for a in ativos if self._estado.get(a) is False],
            manuais=[a for a in ativos if a not in self._estado],
            nota=self.nota,
        )

    def cidade(self) -> str | None:
        """Para portais organizados por cidade: o concelho ou a capital do distrito."""
        if self.concelho:
            return self.concelho
        if self.distrito:
            cidade = capital(self.distrito)
            self.nota = f"Este portal pesquisa por cidade: o link abre em {cidade}."
            return cidade
        return None


def slug(texto: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")


def _query(params: dict) -> str:
    limpos = {k: v for k, v in params.items() if v not in (None, "", 0)}
    return f"?{urlencode(limpos)}" if limpos else ""


# --------------------------------------------------------------------- Idealista
def _idealista(p: _Pedido) -> str:
    f = p.f
    if p.concelho:
        local = slug(p.concelho)
        p.usar("Localização")
    elif p.distrito in ("Ilha da Madeira", "Ilha de São Miguel"):
        local = {"Ilha da Madeira": "madeira-ilha", "Ilha de São Miguel": "sao-miguel-ilha-dos-acores"}[p.distrito]
        p.usar("Localização")
    elif e_ilha(p.distrito):
        local = slug(capital(p.distrito))
        p.usar("Localização", False)
        p.nota = f"O link abre em {capital(p.distrito)}."
    elif p.distrito:
        local = f"{slug(p.distrito)}-distrito"
        p.usar("Localização")
    else:
        p.nota = "O Idealista exige um local: escolha um distrito para obter o link filtrado."
        return "https://www.idealista.pt/"

    base = {"Quartos": "arrendar-quarto", "Comercial": "arrendar-lojas_ou_armazens"}.get(p.grupo, "arrendar-casas")
    partes: list[str] = []
    if f.preco_max:
        partes.append(f"preco-max_{f.preco_max}")
        p.usar("Preço máximo", False)
    if f.preco_min:
        partes.append(f"preco-min_{f.preco_min}")
        p.usar("Preço mínimo", False)
    if p.grupo != "Quartos":
        if f.area_min:
            partes.append(f"tamanho-min_{f.area_min}")
            p.usar("Área mínima")
        if f.area_max:
            partes.append(f"tamanho-max_{f.area_max}")
            p.usar("Área máxima")
    if p.grupo in ("Apartamentos", "Moradias"):
        partes.append(p.grupo.lower())
        for t in p.tipologias:
            partes.append("t4-t5" if t == "T4+" else t.lower())
            p.usar("Tipologia", t != "T4+")
        for extra, termo, ok in (("mobilado", "equipamento_mobilado", True), ("garagem", "garagem", True),
                                 ("varanda", "varanda", True), ("elevador", "elevador", False)):
            if extra in f.extras:
                partes.append(termo)
                p.usar(EXTRAS[extra], ok)
        if f.contrato == LONGO:
            partes.append("arrendamento-longa-duracao")
            p.usar("Contrato")
    ordem = {MENOR_PRECO: "precos-asc", MAIOR_PRECO: "precos-desc",
             MAIS_RECENTE: "atualizado-desc", MENOR_M2: "preco_medio-asc"}[f.ordenacao]
    p.usar("Ordenação", f.ordenacao != MAIOR_PRECO)
    caminho = f"com-{','.join(partes)}/" if partes else ""
    return f"https://www.idealista.pt/{base}/{local}/{caminho}?ordem={ordem}"


# -------------------------------------------------------------------- Imovirtual
# O Imovirtual conta divisões (sala incluída), não quartos: T0 = ONE, T2 = THREE.
IMOVIRTUAL_DIVISOES = {
    "T0": ["ONE"], "T1": ["TWO"], "T2": ["THREE"], "T3": ["FOUR"],
    "T4+": ["FIVE", "SIX", "SIX_OR_MORE"],
}


def _imovirtual(p: _Pedido) -> str:
    f = p.f
    tipo = {"Apartamentos": "apartamento", "Moradias": "moradia", "Quartos": "quarto", "Comercial": "loja"}[p.grupo]
    params: dict = {"priceMin": f.preco_min, "priceMax": f.preco_max, "areaMin": f.area_min, "areaMax": f.area_max}
    if len(p.tipologias) == 1 and p.tipologias[0] != "T4+":
        tipo += f",{p.tipologias[0].lower()}"
        p.usar("Tipologia")
    elif p.tipologias:
        valores = [v for t in p.tipologias for v in IMOVIRTUAL_DIVISOES[t]]
        params["roomsNumber"] = f"[{','.join(valores)}]"
        p.usar("Tipologia", False)
    local = "todo-o-pais"
    if p.distrito:
        local = slug(p.distrito)
        p.usar("Localização", not e_ilha(p.distrito) or p.distrito in ("Ilha da Madeira", "Ilha de São Miguel"))
        if p.concelho:
            local += f"/{slug(p.concelho)}"
    if f.preco_min:
        p.usar("Preço mínimo", False)
    if f.preco_max:
        p.usar("Preço máximo")
    if f.area_min:
        p.usar("Área mínima", False)
    if f.area_max:
        p.usar("Área máxima", False)
    ordem = {MENOR_PRECO: ("PRICE", "ASC"), MAIOR_PRECO: ("PRICE", "DESC"), MAIS_RECENTE: ("LATEST", "DESC")}
    if f.ordenacao in ordem:
        params["by"], params["direction"] = ordem[f.ordenacao]
        p.usar("Ordenação", False)
    return f"https://www.imovirtual.com/pt/resultados/arrendar/{tipo}/{local}{_query(params)}"


# -------------------------------------------------------------------- Casa Sapo
def _casa_sapo(p: _Pedido) -> str:
    f = p.f
    partes: list[str] = []
    ferias = f.contrato == FERIAS and p.grupo in ("Apartamentos", "Moradias")
    if ferias:
        partes += ["alugar-casa-ferias", p.grupo.lower()]
        p.usar("Contrato")
    else:
        partes.append({"Apartamentos": "alugar-apartamentos", "Moradias": "alugar-moradias",
                       "Quartos": "alugar-quartos", "Comercial": "alugar-lojas"}[p.grupo])
    if p.tipologias:
        partes.append(",".join("t4,t5" if t == "T4+" else t.lower() for t in p.tipologias))
        p.usar("Tipologia", "T4+" not in p.tipologias)
    elif f.ordenacao == MENOR_PRECO and not ferias:
        partes.append("mais-baratos")  # só foi observado sem tipologia no caminho
        p.usar("Ordenação")
    if p.concelho:
        partes.append(slug(p.concelho))
        p.usar("Localização")
    elif p.distrito:
        nome = re.sub(r"^Ilha (da |de |do |das )?", "", p.distrito)
        partes.append("turismo.algarve" if ferias and p.distrito == "Faro" else f"distrito.{slug(nome)}")
        p.usar("Localização", not e_ilha(p.distrito) or p.distrito == "Ilha da Madeira")
    # Só foi observada uma característica por URL; as restantes ficam manuais.
    for extra, termo, ok in (("mobilado", "com-mobilia", True), ("varanda", "com-varanda", True),
                             ("garagem", "com-garagem", False)):
        if extra in f.extras and p.grupo in ("Apartamentos", "Moradias"):
            partes.append(termo)
            p.usar(EXTRAS[extra], ok)
            break
    if f.preco_min:
        p.usar("Preço mínimo")
    if f.preco_max:
        p.usar("Preço máximo")
    return f"https://casa.sapo.pt/{'/'.join(partes)}/{_query({'lp': f.preco_min, 'gp': f.preco_max})}"


# --------------------------------------------------------------------------- OLX
def _olx(p: _Pedido) -> str:
    f = p.f
    termos: list[str] = []
    if f.contrato == FERIAS and p.grupo in ("Apartamentos", "Moradias"):
        categoria = "imoveis"
        termos.append("ferias")
        p.usar("Contrato", False)
    else:
        categoria = {
            "Apartamentos": "imoveis/apartamento-casa-a-venda/apartamentos-arrenda",
            "Moradias": "imoveis/casas-moradias-para-arrendar-vender/moradias-arrenda",
            "Quartos": "imoveis/quartos-para-aluguer",
            "Comercial": "imoveis",
        }[p.grupo]
        if p.grupo == "Comercial":
            termos += ["arrendar", "loja"]
    if len(p.tipologias) == 1:
        termos.append(p.tipologias[0].lower().rstrip("+"))
        p.usar("Tipologia", p.tipologias[0] != "T4+")

    local = ""
    if e_ilha(p.distrito):
        # Madeira tem slug próprio; nos Açores a pesquisa é feita por palavra-chave.
        if p.distrito == "Ilha da Madeira":
            local = "madeira-madeira/"
        if p.concelho or not local:
            termos.append(slug(p.concelho or capital(p.distrito)))
        p.usar("Localização", p.distrito == "Ilha da Madeira")
    elif p.distrito:
        local = f"{slug(p.concelho or p.distrito)}/"
        p.usar("Localização", local in ("lisboa/", "porto/"))
    params: dict = {}
    if f.preco_min:
        params["search[filter_float_price:from]"] = f.preco_min
        p.usar("Preço mínimo")
    if f.preco_max:
        params["search[filter_float_price:to]"] = f.preco_max
        p.usar("Preço máximo")
    ordem = {MENOR_PRECO: "filter_float_price:asc", MAIOR_PRECO: "filter_float_price:desc",
             MAIS_RECENTE: "created_at:desc"}.get(f.ordenacao)
    if ordem:
        params["search[order]"] = ordem
        p.usar("Ordenação", False)
    pesquisa = f"q-{'-'.join(termos)}/" if termos else ""
    return f"https://www.olx.pt/{categoria}/{local}{pesquisa}{_query(params)}"


# ------------------------------------------------------------------------ Flatio
def _flatio(p: _Pedido) -> str:
    if p.f.contrato == TEMPORARIO:
        p.usar("Contrato")  # é o próprio foco do portal
    else:
        p.nota = "O Flatio é dedicado a estadias temporárias, mobiladas."
    if "mobilado" in p.f.extras:
        p.usar(EXTRAS["mobilado"])
    nota_foco = p.nota
    cidade = p.cidade()
    p.nota = " ".join(n for n in (nota_foco, p.nota if p.nota != nota_foco else "") if n)
    if not cidade:
        return "https://www.flatio.com/s/Portugal"
    p.usar("Localização", cidade == "Porto")
    if cidade in ("Porto", "Lisboa"):
        return f"https://www.flatio.com/housing/portugal/{'lisbon' if cidade == 'Lisboa' else 'porto'}/rentals"
    return f"https://www.flatio.com/s/{quote(cidade)}"


# ----------------------------------------------------------------------- BQuarto
def _bquarto(p: _Pedido) -> str:
    cidade = p.cidade()
    if not cidade:
        return "https://www.bquarto.pt/"
    p.usar("Localização", cidade in ("Lisboa", "Porto", "Braga", "Coimbra", "Setúbal"))
    return f"https://www.bquarto.pt/{slug(cidade)}/"


# ------------------------------------------------------------ Redes imobiliárias
def _remax(p: _Pedido) -> str:
    cidade = p.cidade()
    if not cidade:
        p.nota = "Escolha um distrito para obter o link filtrado."
        return "https://remax.pt/"
    tipo = {"Apartamentos": "apartamento", "Moradias": "moradia", "Comercial": "loja"}[p.grupo]
    p.usar("Localização")
    partes = [tipo]
    if len(p.tipologias) == 1:
        partes.append(p.tipologias[0].lower().rstrip("+"))
        p.usar("Tipologia", p.tipologias[0] != "T4+")
    partes.append(slug(cidade))
    return f"https://remax.pt/pt/arrendar/{'/'.join(partes)}"


def _century21(p: _Pedido) -> str:
    if not p.distrito or e_ilha(p.distrito):
        return "https://century21.pt/arrendar"
    tipo = {"Apartamentos": "apartamento", "Moradias": "moradia", "Comercial": "loja"}[p.grupo]
    url = f"https://century21.pt/arrendar/{tipo}/distrito-{slug(p.distrito)}"
    p.usar("Localização", bool(p.concelho) and p.grupo == "Moradias")
    return f"{url}/concelho-{slug(p.concelho)}" if p.concelho else url


def _era(p: _Pedido) -> str:
    cidade = p.cidade()
    if not cidade:
        return "https://www.era.pt/arrendar"
    tipo = {"Apartamentos": "apartamentos", "Moradias": "moradias", "Comercial": "lojas"}[p.grupo]
    p.usar("Localização", p.grupo != "Comercial")
    return f"https://www.era.pt/arrendar/{tipo}/{slug(cidade)}"


_TODOS = ("Apartamentos", "Moradias", "Quartos", "Comercial")
_REDES = ("Apartamentos", "Moradias", "Comercial")

PORTAIS: dict[str, Portal] = {
    p.nome: p for p in (
        Portal("Idealista", "idealista.pt", "Maior oferta geral", _TODOS, _idealista),
        Portal("Imovirtual", "imovirtual.com", "Portal generalista", _TODOS, _imovirtual),
        Portal("Casa Sapo", "casa.sapo.pt", "Portal generalista", _TODOS, _casa_sapo),
        Portal("OLX Portugal", "olx.pt", "Particulares e agências", _TODOS, _olx),
        Portal("Flatio", "flatio.com", "Média duração, mobiliado", ("Apartamentos", "Moradias", "Quartos"), _flatio),
        Portal("BQuarto", "bquarto.pt", "Quartos e estudantes", ("Apartamentos", "Quartos"), _bquarto),
        Portal("RE/MAX", "remax.pt", "Rede imobiliária", _REDES, _remax),
        Portal("Century 21", "century21.pt", "Rede imobiliária", _REDES, _century21),
        Portal("ERA", "era.pt", "Rede imobiliária", _REDES, _era),
    )
}


def construir_links(f: Filtros) -> list[Link]:
    """Um link por portal e grupo de tipos; URLs repetidos são fundidos."""
    tipos = f.tipos or tuple(TIPOS)
    f = Filtros(**{**f.__dict__, "tipos": tipos})
    grupos = list(dict.fromkeys(GRUPO_DO_TIPO[t] for t in tipos))
    links: dict[str, Link] = {}
    for nome in f.portais or tuple(PORTAIS):
        portal = PORTAIS[nome]
        for grupo in grupos:
            if grupo not in portal.grupos:
                continue
            pedido = _Pedido(f, grupo)
            link = pedido.link(nome, portal.construir(pedido))
            if link.url in links:
                existente = links[link.url]
                existente.grupo += f" e {grupo.lower()}"
                existente.manuais = list(dict.fromkeys(existente.manuais + link.manuais))
            else:
                links[link.url] = link
    return list(links.values())
