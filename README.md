# Mapa da Saúde Mental no Brasil — Janeiro Branco 2027

> **Se você ou alguém próximo precisa de apoio: CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.

Projeto de portfólio sobre saúde mental no Brasil construído com **dados públicos** do DATASUS
e do IBGE: mortalidade por suicídio, tentativas e autolesões notificadas, internações por
transtornos mentais e a rede de atenção psicossocial (CAPS e leitos).

A mesma base de dados sustenta **dois projetos**, um para cada carreira. Cada um vive na sua
branch, e você pode seguir só o que faz sentido para você.

## Os dois projetos

| | 🛠️ Engenharia de dados | 📊 Análise de dados |
|---|---|---|
| **Branch** | [`data-engineer`](https://github.com/academydserec/dse-jan-branco-2027/tree/data-engineer) (já incorporada à `main`) | [`analista-dados`](https://github.com/academydserec/dse-jan-branco-2027/tree/analista-dados) |
| **Para quem** | quer trabalhar como engenheiro(a) de dados | quer trabalhar como analista de dados |
| **Pergunta central** | Como levar 6 bases públicas brutas até tabelas confiáveis e prontas para uso? | O que esses dados dizem e onde a política pública deve agir? |
| **O que você constrói** | pipeline em camadas (bronze → silver → gold), testes de qualidade, orquestração, CI e Docker | consultas SQL, notebooks, estatística aplicada, relatório executivo e dashboard |
| **Ferramentas** | Python, DuckDB, Parquet, Dagster, pytest, Docker, GitHub Actions | SQL (DuckDB), pandas, scipy, matplotlib, Plotly, Streamlit, Jupyter |
| **Precisa rodar o pipeline?** | sim: é o próprio projeto | não: os dados já vêm prontos num snapshot |
| **Comece por** | [docs/REPLICAR.md](docs/REPLICAR.md) | [analise/README.md](https://github.com/academydserec/dse-jan-branco-2027/blob/analista-dados/analise/README.md) e [analise/PORTFOLIO.md](https://github.com/academydserec/dse-jan-branco-2027/blob/analista-dados/analise/PORTFOLIO.md) |

Os projetos se conectam: a engenharia produz a camada *gold*, e a análise consome uma cópia
versionada dela.

```
  FTP DATASUS · API IBGE
           │
           ▼
 ┌─────────────────── ENGENHARIA (branch data-engineer) ───────────────────┐
 │  extract ─► BRONZE ─► transform ─► SILVER ─► SQL/DuckDB ─► GOLD          │
 │  qualidade · contratos de schema · Dagster · CI · Docker                 │
 └───────────────────────────────────┬─────────────────────────────────────┘
                                     │  jb snapshot
                                     ▼
 ┌─────────────────── ANÁLISE (branch analista-dados) ─────────────────────┐
 │  snapshot (analise/dados) ─► SQL ─► notebooks ─► relatório ─► dashboard  │
 └──────────────────────────────────────────────────────────────────────────┘
```

## Como navegar pelas branches

```powershell
git clone https://github.com/academydserec/dse-jan-branco-2027.git
cd dse-jan-branco-2027
```

```powershell
git switch data-engineer     # projeto de engenharia
```

```powershell
git switch analista-dados    # projeto de análise (inclui a engenharia)
```

Os commits da engenharia foram feitos **um por etapa**, para você poder estudar o projeto
crescendo. Para ver cada etapa na ordem:

```powershell
git log --reverse --oneline origin/data-engineer
```

```powershell
git switch --detach <hash-do-commit>   # volta o repositório para aquela etapa
```

## Trilha 1 — Engenharia de dados

Objetivo: um pipeline que qualquer pessoa clona e roda, com dados confiáveis no fim.
Guia completo, com tempo, disco e armadilhas: [docs/REPLICAR.md](docs/REPLICAR.md).
Decisões de arquitetura: [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

| Etapa | O que fazer para ter algo similar | Onde está no projeto (commit) | Entregável |
|---|---|---|---|
| 1. Estrutura | Crie o pacote Python, o `pyproject.toml` e centralize configurações e dicionários de códigos | `e5cd3a2` · `config.py`, `reference.py` | projeto instalável com `pip install -e .` |
| 2. Extração | Baixe uma fonte (ex.: SIM de 1 UF e 1 ano), entenda o formato `.dbc` e generalize num extrator com retry, cache e manifesto | `56a8299` · `extract/` | camada **bronze** em Parquet |
| 3. Limpeza | Aplique as regras de negócio: filtros de CID, decodificação de idade, UF de residência | `f79bc77` · `transform/` | camada **silver** tipada |
| 4. Modelagem | Escreva as tabelas analíticas em SQL, com contratos de schema e testes de qualidade | `7f94473` · `load/warehouse.py`, `quality.py` | camada **gold** + relatório de qualidade |
| 5. Testes | Teste decodificações, filtros e a gold com dados pequenos montados à mão | `6501357` · `tests/` | suíte `pytest` sem rede |
| 6. Orquestração | Modele o pipeline como assets particionados, com checks e agendamentos | `96e2b68` · `orchestration/` | `dagster dev` com linhagem |
| 7. Infraestrutura | Empacote com Docker e automatize lint e testes no CI | `6389081` · `Dockerfile`, `.github/workflows/` | CI verde a cada push |
| 8. Documentação | Explique arquitetura, decisões e limitações; gere o dicionário de dados do código | `bd7d489` · `docs/` | README + docs que um recrutador entende |

Rodar uma amostra (cerca de 10 minutos):

```powershell
pip install -e ".[dev]"
```

```powershell
jb run --years 2019-2023 --monthly-years 2023 --ufs AC,RR --municipal
```

| Comando | O que faz |
|---|---|
| `jb run` | extract → silver → gold → quality |
| `jb extract --sources sim,ibge` | só baixa (fontes: `sim, sinan, sih, raas, cnes, ibge`) |
| `jb silver` / `jb gold` | reprocessa sem baixar (`--force` refaz tudo) |
| `jb quality` | testes de dados; sai com código 1 se houver falha |
| `jb status` / `jb docs` | resumo da ingestão / dicionário de dados |

## Trilha 2 — Análise de dados

Objetivo: transformar dados em respostas e recomendações, com métodos corretos e
comunicação responsável. Tudo está na branch
[`analista-dados`](https://github.com/academydserec/dse-jan-branco-2027/tree/analista-dados/analise),
na pasta `analise/`. Os dados já vêm prontos (SIM e SINAN 2015–2023 nas 27 UFs, SIH e RAAS
2023, CNES 2024), então **você não precisa rodar o pipeline**.

| Etapa | O que fazer para ter algo similar | Onde está no projeto (pasta `analise/`) | Entregável |
|---|---|---|---|
| 1. Pergunta de negócio | Transforme o tema em 5–6 perguntas que um gestor faria | `README.md` (tabela de perguntas) | lista de perguntas |
| 2. Conhecer os dados | Descubra o que cada tabela cobre e o que uma linha representa; leia o relatório de qualidade | `notebooks/00_guia_dos_dados.ipynb` | anotações de granularidade |
| 3. SQL | Responda às perguntas com SQL: CTEs, funções de janela, agregação condicional | `sql/01…07` | consultas comentadas |
| 4. Exploração | Explore tendência, regiões e perfil das vítimas em notebooks | `notebooks/01_panorama`, `02_quem`, `03_tentativas` | notebooks com conclusões |
| 5. Métodos | Use a métrica certa: taxa por 100 mil, taxa padronizada por idade, IC de Poisson | `src/janeiro_branco/analytics/metrics.py` | comparações justas entre UFs |
| 6. Análises de decisão | Cruze risco e capacidade (índice de prioridade), teste a ruptura da pandemia e a desigualdade | `notebooks/04_rede_e_prioridade`, `05_pandemia`, `06_desigualdade_e_municipios` | quadrantes, projeção e correlações |
| 7. Visualização | Faça gráficos cujo título é a conclusão, com paleta acessível e um eixo por gráfico | `relatorio/figuras/`, `analytics/viz.py` | 7 figuras |
| 8. Dashboard | Monte uma visão interativa com filtros e uma tabela para cada gráfico | `dashboard/app.py` | dashboard Streamlit |
| 9. Storytelling | Escreva 1 página para um gestor: achados, recomendações e limitações | `RELATORIO.md` | relatório executivo |
| 10. Publicar | Publique o dashboard e escreva um post com 1 gráfico e as limitações | `PORTFOLIO.md` | link público + post |

Rodar:

```powershell
git switch analista-dados
```

```powershell
pip install -e ".[analise]"
```

```powershell
jb dashboard
```

Os notebooks estão salvos com as saídas, então dá para lê-los direto no GitHub.

## Para fazer um projeto parecido (em qualquer das trilhas)

1. **Escolha um tema com dados públicos e relevância social.** O mesmo DATASUS cobre
   violência contra a mulher, saúde materna, acidentes de trânsito, dengue e outros
   (ideias em [docs/REPLICAR.md](docs/REPLICAR.md)).
2. **Comece pequeno:** uma fonte, uma UF, um ano. Só generalize quando funcionar.
3. **Escreva as perguntas antes do código.** Elas decidem quais tabelas você precisa.
4. **Documente as limitações.** Saber o que os dados *não* permitem concluir conta muitos
   pontos em entrevista.
5. **Mostre o resultado:** README com o problema, 3 achados, um gráfico e "como rodar" em
   3 linhas.

## Estrutura do repositório

```
src/janeiro_branco/            código do pipeline (extract, transform, load, quality, orchestration)
tests/                         testes automatizados
docs/                          arquitetura, guia de replicação e dicionário de dados
dagster_home/                  configuração do Dagster
analise/                       (branch analista-dados) snapshot, SQL, notebooks, relatório e dashboard
src/janeiro_branco/analytics/  (branch analista-dados) métricas, indicadores e visualização
```

## Fontes de dados

| Fonte | Conteúdo |
|---|---|
| SIM (DATASUS) | óbitos por suicídio (CID-10 X60–X84) |
| SINAN (DATASUS) | notificações de violência autoprovocada |
| SIH/SUS (DATASUS) | internações por transtornos mentais (CID-10 capítulo F) |
| SIA/RAAS (DATASUS) | atendimentos em CAPS |
| CNES (DATASUS) | CAPS e leitos de saúde mental |
| IBGE (SIDRA) | população, estrutura etária, renda per capita e Gini |

## Status

- [x] Engenharia de dados: pipeline completo, testes, Dagster, CI e documentação (na `main`)
- [x] Análise de dados: snapshot, SQL, notebooks, relatório e dashboard (branch `analista-dados`, em revisão)
- [ ] Dashboard publicado no Streamlit Community Cloud
- [ ] Série de conteúdo para o Janeiro Branco

## Comunicação responsável

Este projeto segue as recomendações da OMS para quem publica sobre suicídio: meios apenas em
categorias amplas, sem linguagem sensacionalista, sem atribuir o suicídio a uma causa única e
sempre com canais de ajuda.

**Precisa conversar? CVV — 188**, 24 horas, gratuito · cvv.org.br
