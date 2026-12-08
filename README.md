# Mapa da Saúde Mental no Brasil — projeto de **análise de dados**

> **Se você ou alguém próximo precisa de apoio: CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.

Análise da mortalidade por suicídio, das autolesões notificadas e da rede de atenção
psicossocial no Brasil, com dados públicos do DATASUS e do IBGE (SIM e SINAN 2015–2023 nas
27 UFs, SIH e RAAS 2023, CNES jan/2024).

**Ao reproduzir este projeto você terá:** consultas SQL, 7 notebooks com análises e
conclusões, um relatório executivo com recomendações e um dashboard interativo. **Não é
preciso rodar nenhum pipeline:** os dados já estão no repositório, em `analise/dados`.

![Taxa de suicídio por região](analise/relatorio/figuras/fig01_serie_regioes.png)

## Pré-requisitos

- Python 3.11+ e Git
- Nenhuma conta, chave ou download extra: os dados (~1 MB) vêm junto com o repositório.

## Reproduzir passo a passo

**1. Instalar**

```powershell
git clone https://github.com/academydserec/dse-jan-branco-2027.git
cd dse-jan-branco-2027
git switch analista-dados
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[analise,dev]"
```

No Linux ou macOS, ative o ambiente com `source .venv/bin/activate`. Se o PowerShell bloquear a
ativação, rode antes `Set-ExecutionPolicy -Scope Process RemoteSigned`.

**2. Ler as análises.** Os notebooks já estão salvos com as saídas; dá para lê-los direto no
GitHub ou abrir localmente:

```powershell
jupyter lab analise/notebooks
```

**3. Rodar as consultas SQL** sobre os dados

```powershell
python -c "from janeiro_branco.analytics import data; print(data.sql_arquivo('02_ranking_ufs.sql'))"
```

**4. Abrir o dashboard** (http://localhost:8501)

```powershell
jb dashboard
```

**5. Regerar as figuras do relatório**

```powershell
jb relatorio
```

**6. Conferir que tudo funciona**

```powershell
pytest tests/test_analytics.py tests/test_analise_snapshot.py
```

## O que está em cada lugar

| Caminho | Conteúdo |
|---|---|
| `analise/dados/` | dados prontos (17 tabelas Parquet) + malha das UFs |
| `analise/sql/` | 7 consultas comentadas: CTEs, funções de janela, agregação condicional |
| `analise/notebooks/` | `00` guia dos dados · `01` panorama · `02` quem · `03` tentativas · `04` rede e prioridade · `05` pandemia · `06` desigualdade e municípios |
| `analise/RELATORIO.md` | relatório executivo: achados, recomendações e limitações |
| `analise/dashboard/app.py` | dashboard Streamlit |
| `src/janeiro_branco/analytics/` | métricas, indicadores e estilo dos gráficos usados por tudo acima |

## Etapas para fazer uma análise similar

| Etapa | O que fazer | Onde ver neste projeto |
|---|---|---|
| 1. Perguntas | Transforme o tema em 5–6 perguntas que um gestor faria | `analise/README.md` |
| 2. Conhecer os dados | Descubra o que cada tabela cobre e o que uma linha representa | notebook `00_guia_dos_dados` |
| 3. SQL | Responda às perguntas com SQL | `analise/sql/` |
| 4. Exploração | Tendência, regiões e perfil, com uma conclusão por notebook | notebooks `01`, `02`, `03` |
| 5. Métodos | Taxa por 100 mil, taxa padronizada por idade, IC de Poisson | `analytics/metrics.py` |
| 6. Análises de decisão | Prioridade (risco × rede), ruptura da pandemia, desigualdade | notebooks `04`, `05`, `06` |
| 7. Visualização | Título = conclusão, paleta acessível, um eixo por gráfico | `analise/relatorio/figuras/` |
| 8. Dashboard | Filtros, mapa e uma tabela para cada gráfico | `analise/dashboard/app.py` |
| 9. Storytelling | Uma página para o gestor: achados, recomendações, limitações | `analise/RELATORIO.md` |
| 10. Publicar | Dashboard no Streamlit Community Cloud e um post com 1 gráfico | `analise/PORTFOLIO.md` |

## Principais achados

- A taxa de suicídio subiu **50%** entre 2015 e 2023 (5,5 → 8,2 por 100 mil; 17 mil óbitos em 2023).
- Entre 20 e 29 anos a alta foi de **72%**; as notificações de autolesão foram multiplicadas por **4,6**, com pico entre 15 e 19 anos.
- **34 notificações por óbito** entre mulheres e 4 entre homens.
- A cobertura de CAPS **não acompanha** a mortalidade entre UFs (r ≈ 0); DF, MS, AP, AC, RO, PR e GO têm taxa acima da mediana e rede abaixo dela.

Detalhes, recomendações e limitações: [analise/RELATORIO.md](analise/RELATORIO.md).

## Para ir além

- [analise/README.md](analise/README.md): perguntas, métodos e limitações em detalhe.
- [analise/PORTFOLIO.md](analise/PORTFOLIO.md): roteiro de estudo, ideias para deixar o projeto seu, perguntas de entrevista e como publicar.
- Atualizar os dados exige o pipeline de engenharia (branch `data-engineer`) e depois `jb snapshot`.

## Comunicação responsável

Este projeto segue as recomendações da OMS para quem publica sobre suicídio: meios apenas em
categorias amplas, sem linguagem sensacionalista e sempre com canais de ajuda.
**CVV — 188**, 24 horas, gratuito.
