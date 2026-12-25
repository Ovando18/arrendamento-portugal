# ArrendaRadar Portugal

Painel em Streamlit para pesquisar imóveis para arrendamento em Portugal. Reúne os filtros num só lugar, abre a pesquisa já preparada em nove portais e permite comparar, guardar e exportar os anúncios que interessam.

**Portais:** Idealista, Imovirtual, Casa Sapo, OLX Portugal, Flatio, BQuarto, RE/MAX, Century 21 e ERA.

## Como funciona

| Camada | O que faz | Limite |
|---|---|---|
| 1. Links pré-filtrados | Cria o URL de pesquisa de cada portal | Nem todos os portais aceitam todos os filtros no URL |
| 2. Coleta e importação | Tenta ler a primeira página de cada pesquisa; aceita CSV e registo manual | Muitos portais bloqueiam a leitura automática |
| 3. Demonstração | Mostra anúncios fictícios de `data/sample_listings.json` | Os preços não são reais |

### Filtros nos links

Cada cartão indica o destino de cada filtro:

- **Já aplicados:** o filtro está no URL e o padrão foi observado em páginas indexadas do portal.
- **Confirme ao abrir:** o filtro está no URL, mas o padrão é inferido.
- **Ajuste no site:** o portal não recebe esse filtro pelo link.

Os portais não documentam estes URLs e podem mudá-los sem aviso. Se um link deixar de funcionar, faça a pesquisa no site, copie o endereço e ajuste a função do portal em `providers/url_builders.py`.

### Coleta automática

A coleta só corre quando se carrega no botão. Lê uma página por pesquisa, respeita o `robots.txt`, guarda o resultado em cache durante 15 minutos e não tenta contornar proteções anti-bot. Antes de a usar de forma regular, consulte os termos de utilização de cada portal.

## Executar no computador

Requer Python 3.11 ou superior.

```bash
git clone https://github.com/Ovando18/arrendamento-portugal.git
cd arrendamento-portugal
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Publicar no Streamlit Community Cloud

1. Entre em [share.streamlit.io](https://share.streamlit.io) com a conta do GitHub.
2. Escolha **Create app** e indique o repositório `Ovando18/arrendamento-portugal`, o ramo `main` e o ficheiro `app.py`.
3. Nas opções avançadas, selecione Python 3.13, a versão em que o projeto foi testado.
4. Escolha **Deploy**. Cada `git push` atualiza a aplicação.

Não são necessárias chaves nem segredos.

## Importar anúncios

O CSV pode usar vírgula, ponto e vírgula, tabulação ou `|`. A primeira linha tem os nomes das colunas e só `preco` é obrigatória. O painel tem um modelo para baixar.

```text
titulo;portal;concelho;tipo;tipologia;contrato;preco;area;mobilado;url
T2 com varanda;Idealista;Matosinhos;Apartamento;T2;Longo prazo;1100;82;Sim;https://...
```

Os dados que faltarem ficam como "não informado" e o anúncio continua visível nos filtros.

A **faixa de preço média** no topo é o intervalo em que ficam os 50% centrais dos anúncios visíveis.

## Favoritos

Os favoritos e as notas ficam na sessão do navegador e perdem-se ao recarregar a página ou quando a aplicação reinicia. Baixe o CSV na aba **Favoritos & Notas** e carregue-o na visita seguinte.

## Estrutura

```text
arrendamento-portugal/
├── app.py                      # Página, filtros e abas
├── requirements.txt
├── .streamlit/config.toml      # Tema
├── data/
│   ├── portugal_locations.py   # Região -> distrito ou ilha -> 308 concelhos
│   └── sample_listings.json    # Anúncios fictícios
├── providers/
│   ├── url_builders.py         # Links pré-filtrados
│   └── scraper_service.py      # Coleta, importação, filtros e exportação
└── ui/
    ├── styles.py               # Paleta e CSS
    └── components.py           # Cartões, gráficos e exportação
```

Para acrescentar um portal, escreva uma função em `url_builders.py` que devolva o URL e registe-a em `PORTAIS`.

## Aviso

Projeto independente, sem ligação aos portais. O guia de arrendamento é informativo e não substitui aconselhamento jurídico ou fiscal.
