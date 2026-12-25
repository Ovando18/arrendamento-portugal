"""Hierarquia Região -> Distrito (ou ilha) -> Concelhos: os 308 concelhos de Portugal.

Os distritos não coincidem com as regiões estatísticas (NUTS II). Para manter a
cascata simples, cada distrito aparece numa única região. Nas regiões autónomas,
que não têm distritos, o segundo nível é a ilha.
"""

from __future__ import annotations

LOCALIZACOES: dict[str, dict[str, list[str]]] = {
    "Norte": {
        "Braga": ["Amares", "Barcelos", "Braga", "Cabeceiras de Basto", "Celorico de Basto", "Esposende", "Fafe", "Guimarães", "Póvoa de Lanhoso", "Terras de Bouro", "Vieira do Minho", "Vila Nova de Famalicão", "Vila Verde", "Vizela"],
        "Bragança": ["Alfândega da Fé", "Bragança", "Carrazeda de Ansiães", "Freixo de Espada à Cinta", "Macedo de Cavaleiros", "Miranda do Douro", "Mirandela", "Mogadouro", "Torre de Moncorvo", "Vila Flor", "Vimioso", "Vinhais"],
        "Porto": ["Amarante", "Baião", "Felgueiras", "Gondomar", "Lousada", "Maia", "Marco de Canaveses", "Matosinhos", "Paços de Ferreira", "Paredes", "Penafiel", "Porto", "Póvoa de Varzim", "Santo Tirso", "Trofa", "Valongo", "Vila do Conde", "Vila Nova de Gaia"],
        "Viana do Castelo": ["Arcos de Valdevez", "Caminha", "Melgaço", "Monção", "Paredes de Coura", "Ponte da Barca", "Ponte de Lima", "Valença", "Viana do Castelo", "Vila Nova de Cerveira"],
        "Vila Real": ["Alijó", "Boticas", "Chaves", "Mesão Frio", "Mondim de Basto", "Montalegre", "Murça", "Peso da Régua", "Ribeira de Pena", "Sabrosa", "Santa Marta de Penaguião", "Valpaços", "Vila Pouca de Aguiar", "Vila Real"],
    },
    "Centro": {
        "Aveiro": ["Águeda", "Albergaria-a-Velha", "Anadia", "Arouca", "Aveiro", "Castelo de Paiva", "Espinho", "Estarreja", "Ílhavo", "Mealhada", "Murtosa", "Oliveira de Azeméis", "Oliveira do Bairro", "Ovar", "Santa Maria da Feira", "São João da Madeira", "Sever do Vouga", "Vagos", "Vale de Cambra"],
        "Castelo Branco": ["Belmonte", "Castelo Branco", "Covilhã", "Fundão", "Idanha-a-Nova", "Oleiros", "Penamacor", "Proença-a-Nova", "Sertã", "Vila de Rei", "Vila Velha de Ródão"],
        "Coimbra": ["Arganil", "Cantanhede", "Coimbra", "Condeixa-a-Nova", "Figueira da Foz", "Góis", "Lousã", "Mira", "Miranda do Corvo", "Montemor-o-Velho", "Oliveira do Hospital", "Pampilhosa da Serra", "Penacova", "Penela", "Soure", "Tábua", "Vila Nova de Poiares"],
        "Guarda": ["Aguiar da Beira", "Almeida", "Celorico da Beira", "Figueira de Castelo Rodrigo", "Fornos de Algodres", "Gouveia", "Guarda", "Manteigas", "Mêda", "Pinhel", "Sabugal", "Seia", "Trancoso", "Vila Nova de Foz Côa"],
        "Leiria": ["Alcobaça", "Alvaiázere", "Ansião", "Batalha", "Bombarral", "Caldas da Rainha", "Castanheira de Pera", "Figueiró dos Vinhos", "Leiria", "Marinha Grande", "Nazaré", "Óbidos", "Pedrógão Grande", "Peniche", "Pombal", "Porto de Mós"],
        "Santarém": ["Abrantes", "Alcanena", "Almeirim", "Alpiarça", "Benavente", "Cartaxo", "Chamusca", "Constância", "Coruche", "Entroncamento", "Ferreira do Zêzere", "Golegã", "Mação", "Ourém", "Rio Maior", "Salvaterra de Magos", "Santarém", "Sardoal", "Tomar", "Torres Novas", "Vila Nova da Barquinha"],
        "Viseu": ["Armamar", "Carregal do Sal", "Castro Daire", "Cinfães", "Lamego", "Mangualde", "Moimenta da Beira", "Mortágua", "Nelas", "Oliveira de Frades", "Penalva do Castelo", "Penedono", "Resende", "Santa Comba Dão", "São João da Pesqueira", "São Pedro do Sul", "Sátão", "Sernancelhe", "Tabuaço", "Tarouca", "Tondela", "Vila Nova de Paiva", "Viseu", "Vouzela"],
    },
    "Área Metropolitana de Lisboa": {
        "Lisboa": ["Alenquer", "Amadora", "Arruda dos Vinhos", "Azambuja", "Cadaval", "Cascais", "Lisboa", "Loures", "Lourinhã", "Mafra", "Odivelas", "Oeiras", "Sintra", "Sobral de Monte Agraço", "Torres Vedras", "Vila Franca de Xira"],
        "Setúbal": ["Alcácer do Sal", "Alcochete", "Almada", "Barreiro", "Grândola", "Moita", "Montijo", "Palmela", "Santiago do Cacém", "Seixal", "Sesimbra", "Setúbal", "Sines"],
    },
    "Alentejo": {
        "Beja": ["Aljustrel", "Almodôvar", "Alvito", "Barrancos", "Beja", "Castro Verde", "Cuba", "Ferreira do Alentejo", "Mértola", "Moura", "Odemira", "Ourique", "Serpa", "Vidigueira"],
        "Évora": ["Alandroal", "Arraiolos", "Borba", "Estremoz", "Évora", "Montemor-o-Novo", "Mora", "Mourão", "Portel", "Redondo", "Reguengos de Monsaraz", "Vendas Novas", "Viana do Alentejo", "Vila Viçosa"],
        "Portalegre": ["Alter do Chão", "Arronches", "Avis", "Campo Maior", "Castelo de Vide", "Crato", "Elvas", "Fronteira", "Gavião", "Marvão", "Monforte", "Nisa", "Ponte de Sor", "Portalegre", "Sousel"],
    },
    "Algarve": {
        "Faro": ["Albufeira", "Alcoutim", "Aljezur", "Castro Marim", "Faro", "Lagoa", "Lagos", "Loulé", "Monchique", "Olhão", "Portimão", "São Brás de Alportel", "Silves", "Tavira", "Vila do Bispo", "Vila Real de Santo António"],
    },
    "Região Autónoma da Madeira": {
        "Ilha da Madeira": ["Calheta", "Câmara de Lobos", "Funchal", "Machico", "Ponta do Sol", "Porto Moniz", "Ribeira Brava", "Santa Cruz", "Santana", "São Vicente"],
        "Ilha de Porto Santo": ["Porto Santo"],
    },
    "Região Autónoma dos Açores": {
        "Ilha de São Miguel": ["Lagoa", "Nordeste", "Ponta Delgada", "Povoação", "Ribeira Grande", "Vila Franca do Campo"],
        "Ilha Terceira": ["Angra do Heroísmo", "Praia da Vitória"],
        "Ilha do Faial": ["Horta"],
        "Ilha do Pico": ["Lajes do Pico", "Madalena", "São Roque do Pico"],
        "Ilha de São Jorge": ["Calheta", "Velas"],
        "Ilha de Santa Maria": ["Vila do Porto"],
        "Ilha Graciosa": ["Santa Cruz da Graciosa"],
        "Ilha das Flores": ["Lajes das Flores", "Santa Cruz das Flores"],
        "Ilha do Corvo": ["Corvo"],
    },
}

# Nos distritos do continente a capital tem o nome do distrito; nas ilhas, não.
_CAPITAIS_ILHAS = {
    "Ilha da Madeira": "Funchal", "Ilha de Porto Santo": "Porto Santo",
    "Ilha de São Miguel": "Ponta Delgada", "Ilha Terceira": "Angra do Heroísmo",
    "Ilha do Faial": "Horta", "Ilha do Pico": "Madalena", "Ilha de São Jorge": "Velas",
    "Ilha de Santa Maria": "Vila do Porto", "Ilha Graciosa": "Santa Cruz da Graciosa",
    "Ilha das Flores": "Santa Cruz das Flores", "Ilha do Corvo": "Corvo",
}

# Concelhos com o mesmo nome em distritos diferentes: um slug simples é ambíguo.
HOMONIMOS = {"Lagoa", "Calheta"}


def regioes() -> list[str]:
    return list(LOCALIZACOES)


def distritos(regiao: str | None = None) -> list[str]:
    if regiao:
        return list(LOCALIZACOES.get(regiao, {}))
    return [d for grupo in LOCALIZACOES.values() for d in grupo]


def concelhos(distrito: str) -> list[str]:
    for grupo in LOCALIZACOES.values():
        if distrito in grupo:
            return grupo[distrito]
    return []


def capital(distrito: str) -> str:
    return _CAPITAIS_ILHAS.get(distrito, distrito)


def e_ilha(distrito: str | None) -> bool:
    return bool(distrito) and distrito in _CAPITAIS_ILHAS


def distrito_do_concelho(concelho: str) -> str | None:
    """Distrito de um concelho; None se não existir ou se o nome for ambíguo."""
    if concelho in HOMONIMOS:
        return None
    for grupo in LOCALIZACOES.values():
        for distrito, lista in grupo.items():
            if concelho in lista:
                return distrito
    return None
