"""Camada 2: coleta HTTP leve, importação e tratamento de anúncios.

A coleta é feita só a pedido do utilizador: uma página por link, com timeout curto,
respeito pelo robots.txt e sem qualquer tentativa de contornar proteções anti-bot.
Se o portal recusar, o painel continua a funcionar com os links e a importação.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup

from data.portugal_locations import LOCALIZACOES, concelhos, distrito_do_concelho
from providers.url_builders import (
    EXTRAS, FERIAS, LONGO, MAIOR_PRECO, MAIS_RECENTE, MENOR_M2, MENOR_PRECO, PORTAIS,
    TEMPORARIO, Filtros, Link,
)

USER_AGENT = "Mozilla/5.0 (compatible; ArrendaRadar/1.0; pesquisa pessoal de arrendamento)"
TIMEOUT = (4, 8)  # ligação, leitura (segundos)
MAX_BYTES = 6_000_000
MAX_LINHAS_IMPORTACAO = 2000
AMOSTRA = Path(__file__).resolve().parent.parent / "data" / "sample_listings.json"

COLUNAS = [
    "id", "titulo", "portal", "distrito", "concelho", "tipo", "tipologia", "contrato",
    "preco", "area", *EXTRAS, "data_publicacao", "url", "origem",
]


# ------------------------------------------------------------------ Normalização
def _chave(texto: object) -> str:
    base = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", base).strip("_")


def ler_numero(valor: object) -> float | None:
    """Lê '1.200 €', '1 200,50', '75.5 m²' ou 1200. Devolve None se não for número positivo."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor) if math.isfinite(valor) and valor > 0 else None
    encontrado = re.search(r"\d[\d.,]*", re.sub(r"(?<=\d)\s(?=\d{3}(?!\d))", "", str(valor)))
    if not encontrado:
        return None
    n = encontrado.group().rstrip(".,")
    if "," in n and "." in n:
        decimal = max(n.rfind(","), n.rfind("."))
        n = re.sub(r"[.,]", "", n[:decimal]) + "." + n[decimal + 1:]
    elif re.fullmatch(r"\d{1,3}([.,]\d{3})+", n):
        n = re.sub(r"[.,]", "", n)
    else:
        n = n.replace(",", ".")
    try:
        numero = float(n)
    except ValueError:
        return None
    return numero if numero > 0 else None


def ler_booleano(valor: object) -> bool | None:
    if isinstance(valor, bool):
        return valor
    chave = _chave(valor)
    if chave in {"sim", "s", "true", "1", "1_0", "x", "yes", "verdadeiro"}:
        return True
    if chave in {"nao", "n", "false", "0", "0_0", "no", "falso"}:
        return False
    return None


def ler_tipologia(valor: object) -> str:
    encontrado = re.search(r"\b[TV]\s?(\d+)", str(valor or ""), re.IGNORECASE)
    if not encontrado:
        return ""
    n = int(encontrado.group(1))
    return f"T{n}" if n < 4 else "T4+"


def ler_tipo(valor: object) -> str:
    chave = _chave(valor)
    regras = (
        ("moradia", "Moradia (Casa)"), ("vivenda", "Moradia (Casa)"), ("penthouse", "Penthouse"),
        ("duplex", "Duplex"), ("estudio", "Estúdio/Loft"), ("loft", "Estúdio/Loft"),
        ("apartamento", "Apartamento"), ("comercial", "Comercial"), ("loja", "Comercial"),
        ("escritorio", "Comercial"), ("quarto", "Quarto"), ("casa", "Moradia (Casa)"),
    )
    return next((tipo for termo, tipo in regras if re.search(rf"(^|_){termo}(_|s|$)", chave)), "")


def ler_contrato(valor: object) -> str:
    chave = _chave(valor)
    if re.search(r"ferias|curta", chave):
        return FERIAS
    if re.search(r"tempor|media|meses", chave):
        return TEMPORARIO
    if re.search(r"longo|longa|anual|tradicional", chave):
        return LONGO
    return ""


def url_segura(valor: object) -> str:
    """Só aceita http(s): evita links 'javascript:' vindos de CSV ou de páginas."""
    texto = _texto(valor)
    try:
        partes = urlparse(texto)
    except ValueError:
        return ""
    return texto if partes.scheme in ("http", "https") and partes.netloc else ""


def _texto(valor: object) -> str:
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return ""
    return re.sub(r"\s+", " ", str(valor)).strip()


def _data(valor: object) -> str:
    texto = _texto(valor)
    if not texto:
        return ""
    iso = bool(re.match(r"\d{4}-", texto))
    lida = pd.to_datetime(texto, errors="coerce", dayfirst=not iso)
    return "" if pd.isna(lida) else lida.date().isoformat()


_CONCELHOS = {_chave(c): c for g in LOCALIZACOES.values() for lista in g.values() for c in lista}
_DISTRITOS = {_chave(d): d for g in LOCALIZACOES.values() for d in g}


def normalizar(bruto: dict, origem: str) -> dict | None:
    """Converte um registo para o esquema comum; None se não tiver preço válido."""
    preco = ler_numero(bruto.get("preco"))
    if preco is None:
        return None
    titulo = _texto(bruto.get("titulo"))[:200]
    concelho = _texto(bruto.get("concelho"))
    concelho = _CONCELHOS.get(_chave(concelho), concelho)
    distrito = _texto(bruto.get("distrito"))
    distrito = _DISTRITOS.get(_chave(distrito), distrito) or distrito_do_concelho(concelho) or ""
    anuncio = {
        "titulo": titulo or "Anúncio sem título",
        "portal": _texto(bruto.get("portal")) or "Outro",
        "distrito": distrito,
        "concelho": concelho,
        "tipo": ler_tipo(bruto.get("tipo")) or ler_tipo(titulo),
        "tipologia": ler_tipologia(bruto.get("tipologia")) or ler_tipologia(titulo),
        "contrato": ler_contrato(bruto.get("contrato")),
        "preco": preco,
        "area": ler_numero(bruto.get("area")),
        **{e: ler_booleano(bruto.get(e)) for e in EXTRAS},
        "data_publicacao": _data(bruto.get("data_publicacao")),
        "url": url_segura(bruto.get("url")),
        "origem": origem,
    }
    # Com URL, o anúncio é o mesmo ainda que o preço mude; sem URL, usa-se o conteúdo.
    base = anuncio["url"] or "|".join(str(anuncio[c]) for c in ("titulo", "portal", "concelho", "preco", "area"))
    anuncio["id"] = hashlib.sha256(base.encode()).hexdigest()[:12]
    return anuncio


# ------------------------------------------------------------------- Coleta leve
class ColetaFalhou(Exception):
    """Falha esperada, com mensagem pronta a mostrar ao utilizador."""


@dataclass
class ResultadoColeta:
    portal: str
    grupo: str
    ok: bool
    mensagem: str
    anuncios: list[dict] = field(default_factory=list)


def _get(url: str) -> tuple[int, str, str]:
    with requests.get(
        url, timeout=TIMEOUT, stream=True,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "pt-PT,pt;q=0.9"},
    ) as resposta:
        corpo = b""
        for bloco in resposta.iter_content(65536):
            corpo += bloco
            if len(corpo) > MAX_BYTES:
                raise ColetaFalhou("Página demasiado grande.")
        codificacao = resposta.encoding if "charset" in resposta.headers.get("Content-Type", "").lower() else "utf-8"
        return resposta.status_code, corpo.decode(codificacao or "utf-8", "replace"), resposta.url


@st.cache_data(ttl=3600, max_entries=50, show_spinner=False)
def _robots(origem: str) -> tuple[int, str]:
    estado, texto, _ = _get(f"{origem}/robots.txt")
    return estado, texto


def _permitido(url: str) -> bool:
    partes = urlparse(url)
    estado, texto = _robots(f"{partes.scheme}://{partes.netloc}")
    if estado in (401, 403, 429) or estado >= 500:
        raise ColetaFalhou(f"O portal recusou o acesso automático (HTTP {estado}).")
    if estado >= 400:
        return True  # sem robots.txt
    regras = RobotFileParser()
    regras.parse(texto.splitlines())
    return regras.can_fetch(USER_AGENT, url)


# As exceções não ficam em cache: uma falha momentânea pode ser repetida de imediato.
@st.cache_data(ttl=900, max_entries=100, show_spinner=False)
def _pagina(url: str) -> tuple[str, str]:
    if not _permitido(url):
        raise ColetaFalhou("O robots.txt do portal não permite a leitura automática desta página.")
    estado, html, final = _get(url)
    if estado in (401, 403, 405, 429, 503):
        raise ColetaFalhou(f"O portal bloqueou a leitura automática (HTTP {estado}).")
    if estado >= 400:
        raise ColetaFalhou(f"O portal respondeu com HTTP {estado}.")
    inicio = html[:20000].lower()
    if "captcha-delivery" in inicio or "<title>just a moment" in inicio:
        raise ColetaFalhou("O portal pediu verificação anti-bot.")
    return html, final


def _json(texto: str | None) -> object:
    try:
        return json.loads(texto or "")
    except ValueError:
        return None


def _caminho(objeto: object, *chaves: str) -> object:
    for chave in chaves:
        objeto = objeto.get(chave) if isinstance(objeto, dict) else None
    return objeto


def _ler_imovirtual(sopa: BeautifulSoup, _base: str) -> list[dict]:
    script = sopa.find("script", id="__NEXT_DATA__")
    dados = _json(script.string if script else None)
    itens = _caminho(dados, "props", "pageProps", "data", "searchAds", "items")
    divisoes = {"ONE": "T0", "TWO": "T1", "THREE": "T2", "FOUR": "T3"}
    saida = []
    for item in itens if isinstance(itens, list) else []:
        if not isinstance(item, dict):
            continue
        n = item.get("roomsNumber")
        slug = item.get("slug")
        saida.append({
            "titulo": item.get("title"),
            "preco": _caminho(item, "totalPrice", "value"),
            "area": item.get("areaInSquareMeters"),
            "tipologia": divisoes.get(n, "T4" if n else ""),
            "concelho": _caminho(item, "location", "address", "city", "name"),
            "data_publicacao": item.get("dateCreatedFirst") or item.get("dateCreated"),
            "url": f"https://www.imovirtual.com/pt/anuncio/{slug}" if slug else "",
        })
    return saida


def _ler_olx(sopa: BeautifulSoup, base: str) -> list[dict]:
    saida = []
    for cartao in sopa.select('[data-cy="l-card"]'):
        ligacao = cartao.select_one("a[href]")
        titulo = cartao.select_one("h4, h6")
        preco = cartao.select_one('[data-testid="ad-price"]')
        if not (ligacao and titulo and preco):
            continue
        area = re.search(r"(\d+(?:[.,]\d+)?)\s*m²", cartao.get_text(" "))
        saida.append({"titulo": titulo.get_text(" "), "preco": preco.get_text(" "),
                      "area": area.group(1) if area else None, "url": urljoin(base, ligacao["href"])})
    return saida


def _ler_json_ld(sopa: BeautifulSoup, base: str) -> list[dict]:
    """Leitor genérico de dados estruturados schema.org."""
    saida: list[dict] = []

    def visitar(no: object) -> None:
        if isinstance(no, list):
            for filho in no:
                visitar(filho)
        elif isinstance(no, dict):
            oferta = no.get("offers")
            oferta = oferta[0] if isinstance(oferta, list) and oferta else oferta
            preco = _caminho(oferta, "price") or no.get("price")
            nome = no.get("name") or _caminho(no, "itemOffered", "name")
            ligacao = no.get("url") or _caminho(oferta, "url")
            if nome and preco and ligacao:
                saida.append({
                    "titulo": nome, "preco": preco, "url": urljoin(base, str(ligacao)),
                    "area": _caminho(no, "floorSize", "value"),
                    "concelho": _caminho(no, "address", "addressLocality"),
                })
            else:
                for filho in no.values():
                    visitar(filho)

    for script in sopa.find_all("script", type="application/ld+json"):
        visitar(_json(script.string))
    return saida


_LEITORES = {"Imovirtual": _ler_imovirtual, "OLX Portugal": _ler_olx}


def extrair(portal: str, html: str, base: str) -> list[dict]:
    sopa = BeautifulSoup(html, "html.parser")
    leitor = _LEITORES.get(portal)
    return (leitor(sopa, base) if leitor else []) or _ler_json_ld(sopa, base)


def _coletar(link: Link, f: Filtros) -> ResultadoColeta:
    def falha(mensagem: str) -> ResultadoColeta:
        return ResultadoColeta(link.portal, link.grupo, False, mensagem)

    if not urlparse(link.url).path.strip("/"):
        return falha("Escolha um distrito para pesquisar neste portal.")
    try:
        html, final = _pagina(link.url)
        brutos = extrair(link.portal, html, final)
    except ColetaFalhou as erro:
        return falha(str(erro))
    except requests.Timeout:
        return falha("O portal demorou demasiado a responder.")
    except requests.RequestException:
        return falha("Não foi possível ligar ao portal.")
    except Exception:  # HTML inesperado de um portal não pode derrubar o painel
        return falha("A página do portal mudou de formato.")

    anuncios = {}
    tipo = {"Apartamentos": "Apartamento", "Moradias": "Moradia (Casa)", "Quartos": "Quarto", "Comercial": "Comercial"}
    for bruto in brutos:
        bruto["portal"] = link.portal
        bruto["tipo"] = tipo.get(link.grupo) or ler_tipo(bruto.get("titulo")) or None
        # Só se herda o local pesquisado quando o URL o levou de forma confirmada.
        if "Localização" in link.aplicados:
            conhecido = _CONCELHOS.get(_chave(bruto.get("concelho") or ""))
            if f.distrito_efetivo and (not conhecido or conhecido in concelhos(f.distrito_efetivo)):
                bruto["distrito"] = f.distrito_efetivo
            bruto["concelho"] = bruto.get("concelho") or f.concelho
        anuncio = normalizar(bruto, "Recolhido")
        if anuncio:
            anuncios[anuncio["id"]] = anuncio
    if not anuncios:
        return falha("Página aberta, mas sem anúncios legíveis.")
    return ResultadoColeta(link.portal, link.grupo, True, f"{len(anuncios)} anúncios lidos.", list(anuncios.values()))


def coletar(links: list[Link], f: Filtros) -> list[ResultadoColeta]:
    if not links:
        return []
    with ThreadPoolExecutor(max_workers=6) as executor:
        return list(executor.map(lambda link: _coletar(link, f), links))


# -------------------------------------------------------------------- Importação
_SINONIMOS = {
    "titulo": ("title", "anuncio", "descricao", "nome"),
    "preco": ("price", "renda", "valor", "aluguel", "preco_eur", "preco_mes"),
    "area": ("area_util", "area_m2", "m2", "metros", "area_util_m2"),
    "url": ("link", "endereco_web", "site"),
    "concelho": ("cidade", "municipio", "localidade"),
    "tipo": ("tipo_de_imovel", "tipo_imovel", "imovel"),
    "tipologia": ("quartos", "t"),
    "contrato": ("modalidade", "tipo_de_contrato"),
    "mobilado": ("mobiliado",),
    "animais": ("aceita_animais", "pets"),
    "varanda": ("terraco", "varanda_terraco"),
    "despesas_incluidas": ("despesas",),
    "certificado": ("certificacao_energetica", "certificado_energetico"),
    "data_publicacao": ("data", "publicado"),
    "portal": ("fonte",),
}
_PARA_COLUNA = {s: c for c, lista in _SINONIMOS.items() for s in lista}


def importar_csv(conteudo: str | bytes) -> tuple[list[dict], list[str]]:
    """Lê CSV (vírgula, ponto e vírgula, tab ou |). Devolve (anúncios, avisos)."""
    if isinstance(conteudo, bytes):
        try:
            conteudo = conteudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            conteudo = conteudo.decode("cp1252", "replace")
    conteudo = conteudo.lstrip("\ufeff").strip()
    if not conteudo:
        return [], ["O conteúdo está vazio."]
    cabecalho = conteudo.splitlines()[0]
    separador = max(";\t|,", key=cabecalho.count)
    try:
        linhas = list(csv.reader(io.StringIO(conteudo), delimiter=separador))
    except csv.Error as erro:
        return [], [f"Não foi possível ler o CSV: {erro}."]
    colunas = [_PARA_COLUNA.get(_chave(c), _chave(c)) for c in linhas[0]]
    if "preco" not in colunas:
        return [], ["Falta a coluna 'preco'. A primeira linha deve ter os nomes das colunas."]

    avisos, anuncios, rejeitadas = [], [], 0
    linhas = [linha for linha in linhas[1:] if any(c.strip() for c in linha)]
    if len(linhas) > MAX_LINHAS_IMPORTACAO:
        avisos.append(f"Só foram lidas as primeiras {MAX_LINHAS_IMPORTACAO} linhas.")
        linhas = linhas[:MAX_LINHAS_IMPORTACAO]
    for linha in linhas:
        registo = {c: _sem_protecao(v) for c, v in zip(colunas, linha)}
        anuncio = normalizar(registo, "Importado")
        if anuncio is None:
            rejeitadas += 1
            continue
        for campo in ("nota", "estado"):  # presentes quando se reimportam favoritos
            if registo.get(campo):
                anuncio[campo] = registo[campo]
        anuncios.append(anuncio)
    if rejeitadas:
        avisos.append(f"{rejeitadas} linha(s) sem preço válido foram ignoradas.")
    return anuncios, avisos


@st.cache_data(show_spinner=False)
def carregar_amostra() -> list[dict]:
    dados = json.loads(AMOSTRA.read_text(encoding="utf-8"))
    return [a for a in (normalizar(b, "Demonstração") for b in dados["anuncios"]) if a]


# ------------------------------------------------------------- Tabela e filtragem
def para_tabela(anuncios: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(anuncios, columns=COLUNAS)
    df["preco"] = pd.to_numeric(df["preco"])
    df["area"] = pd.to_numeric(df["area"])
    for extra in EXTRAS:
        df[extra] = df[extra].astype("boolean")
    df["eur_m2"] = (df["preco"] / df["area"]).round(2)
    return df.drop_duplicates("id").reset_index(drop=True)


def filtrar(df: pd.DataFrame, f: Filtros) -> pd.DataFrame:
    """Aplica os filtros. Um anúncio só sai se o dado existir e não corresponder."""
    def aceita(coluna: str, valores) -> pd.Series:
        return df[coluna].isin(list(valores)) | df[coluna].eq("")

    mascara = pd.Series(True, index=df.index)
    if f.concelho:
        mascara &= aceita("concelho", [f.concelho])
    if f.distrito_efetivo:
        mascara &= aceita("distrito", [f.distrito_efetivo])
    elif f.regiao:
        mascara &= aceita("distrito", LOCALIZACOES[f.regiao])
    if f.tipos:
        mascara &= aceita("tipo", f.tipos)
    if f.tipologias:
        sem_tipologia = df["tipo"].isin(["Quarto", "Comercial"])
        mascara &= aceita("tipologia", f.tipologias) | sem_tipologia
    mascara &= aceita("contrato", [f.contrato])
    if f.portais:
        # Portais fora da lista (ex.: "Outro", importados) não são escondidos.
        mascara &= df["portal"].isin(f.portais) | ~df["portal"].isin(list(PORTAIS))
    if f.preco_min:
        mascara &= df["preco"] >= f.preco_min
    if f.preco_max:
        mascara &= df["preco"] <= f.preco_max
    if f.area_min:
        mascara &= df["area"].isna() | (df["area"] >= f.area_min)
    if f.area_max:
        mascara &= df["area"].isna() | (df["area"] <= f.area_max)
    for extra in f.extras:
        mascara &= df[extra].fillna(True).astype(bool)

    coluna, crescente = {
        MENOR_PRECO: ("preco", True), MAIOR_PRECO: ("preco", False),
        MAIS_RECENTE: ("data_publicacao", False), MENOR_M2: ("eur_m2", True),
    }[f.ordenacao]
    return df[mascara].sort_values(coluna, ascending=crescente, na_position="last", kind="stable").reset_index(drop=True)


def dados_em_falta(df: pd.DataFrame, f: Filtros) -> int:
    """Quantos anúncios visíveis não informam algum dos filtros pedidos."""
    falta = pd.Series(False, index=df.index)
    if f.area_min or f.area_max:
        falta |= df["area"].isna()
    for extra in f.extras:
        falta |= df[extra].isna()
    falta |= df["contrato"].eq("")
    if f.distrito_efetivo or f.regiao:
        falta |= df["distrito"].eq("")
    if f.concelho:
        falta |= df["concelho"].eq("")
    return int(falta.sum())


# -------------------------------------------------------------------- Exportação
def _com_protecao(valor: object) -> object:
    """Impede que texto de um anúncio seja executado como fórmula no Excel."""
    if isinstance(valor, str) and valor[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + valor
    return valor


def _sem_protecao(valor: str) -> str:
    return valor[1:] if re.match(r"'[=+\-@\t\r]", valor) else valor


def _exportavel(df: pd.DataFrame) -> pd.DataFrame:
    saida = df.copy()
    for extra in EXTRAS:
        if extra in saida:
            saida[extra] = [("" if pd.isna(v) else "Sim" if v else "Não") for v in saida[extra]]
    for coluna in saida.columns:
        if not pd.api.types.is_numeric_dtype(saida[coluna]):
            saida[coluna] = saida[coluna].map(_com_protecao)
    return saida


def para_csv(df: pd.DataFrame) -> bytes:
    # BOM: sem ele o Excel mostra mal os acentos.
    return _exportavel(df).to_csv(index=False, sep=";").encode("utf-8-sig")


def para_excel(df: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as escritor:
        _exportavel(df).to_excel(escritor, index=False, sheet_name="Anúncios")
        folha = escritor.sheets["Anúncios"]
        folha.freeze_panes = "A2"
        folha.auto_filter.ref = folha.dimensions
    return buffer.getvalue()


def modelo_csv() -> bytes:
    exemplo = {
        "titulo": "T2 com varanda", "portal": "Idealista", "distrito": "Porto", "concelho": "Matosinhos",
        "tipo": "Apartamento", "tipologia": "T2", "contrato": "Longo prazo", "preco": 1100, "area": 82,
        "mobilado": "Sim", "animais": "Não", "garagem": "Sim", "elevador": "Sim", "varanda": "Sim",
        "despesas_incluidas": "Não", "certificado": "Sim",
        "data_publicacao": date.today().isoformat(), "url": "",
    }
    return pd.DataFrame([exemplo]).to_csv(index=False, sep=";").encode("utf-8-sig")
