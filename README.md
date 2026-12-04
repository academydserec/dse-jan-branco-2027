# Mapa da Saúde Mental no Brasil — Janeiro Branco 2027

Pipeline de engenharia de dados que integra **seis bases públicas** (SIM, SINAN, SIH, RAAS,
CNES e IBGE) para responder: *onde a rede de saúde mental do SUS não acompanha a demanda,
e o que mudou depois da pandemia?*

O repositório tem **duas trilhas de portfólio** sobre a mesma base:

| Trilha | Para quem | Onde começar |
|---|---|---|
| **Engenharia de dados** | quer mostrar ingestão, modelagem, qualidade e orquestração | este README · [docs/REPLICAR.md](docs/REPLICAR.md) |
| **Análise de dados** | quer mostrar SQL, estatística, visualização, dashboard e storytelling | [analise/README.md](analise/README.md) · [analise/PORTFOLIO.md](analise/PORTFOLIO.md) |

A trilha de análise usa um **snapshot versionado da gold** (`analise/dados`): funciona logo
após o `git clone`, sem rodar o pipeline.

## Arquitetura

```
 FTP DATASUS (.dbc)                               API SIDRA (IBGE)
 SIM · SINAN · SIH · RAAS · CNES                  população · idade · renda · Gini
          │  extract/ (registro de fontes, retry, cache, manifesto)  │
          ▼                                                          ▼
 ┌──────────────── BRONZE  Parquet, dado bruto, particionado ano/mes/uf ───────────┐
 └───────────────────────────────────────┬─────────────────────────────────────────┘
                                         ▼  transform/ (incremental)
 ┌──────────────── SILVER  Parquet tipado + tabela de cobertura ───────────────────┐
 └───────────────────────────────────────┬─────────────────────────────────────────┘
                                         ▼  contratos de schema + SQL (DuckDB)
 ┌──────────────── GOLD  14 tabelas  ─►  testes de qualidade  ─►  Parquet/CSV ─────┐
 └─────────────────────────────────────────────────────────────────────────────────┘
```

Detalhes e justificativas: [docs/ARQUITETURA.md](docs/ARQUITETURA.md) ·
Colunas: [docs/DICIONARIO_DADOS.md](docs/DICIONARIO_DADOS.md) ·
Reproduzir como portfólio: [docs/REPLICAR.md](docs/REPLICAR.md)

## Como rodar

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
| `jb silver` / `jb gold` | reprocessa sem baixar (silver é incremental; `--force` refaz tudo) |
| `jb quality` | roda os testes de dados; sai com código 1 se houver falha |
| `jb status` | resumo do que já foi ingerido (manifesto) |
| `jb docs` | regenera o dicionário de dados |
| `jb snapshot` | publica a gold em `analise/dados` (ponte engenharia → análise) |
| `jb relatorio` / `jb dashboard` | figuras do relatório / dashboard Streamlit |

Também via Docker (`docker compose run --rm pipeline run ...`) ou `make sample`.

**Orquestração (opcional):** `pip install -e ".[dagster]"` e `dagster dev` — assets particionados,
checks de qualidade bloqueantes e schedules mensais. Ver [docs/ARQUITETURA.md](docs/ARQUITETURA.md#11-orquestração-com-dagster-opcional).
Testes: `pytest` (sem rede). Dados ficam em `data/` (ou `JB_DATA_DIR`).

## Tabelas gold

| Tema | Tabelas |
|---|---|
| Mortalidade por suicídio | `gold_suicidio_uf_ano`, `gold_suicidio_padronizada_uf_ano`, `gold_suicidio_regiao_ano`, `gold_suicidio_perfil`, `gold_suicidio_municipio_ano` |
| Violência autoprovocada | `gold_autoprovocada_uf_ano`, `gold_autoprovocada_perfil` |
| Internações (CID F) | `gold_internacoes_uf_ano`, `gold_internacoes_grupo_cid` |
| Rede e capacidade | `gold_raas_uf_ano`, `gold_capacidade_uf` |
| Contexto | `gold_pandemia_uf`, `gold_socioeconomico_uf_ano`, `gold_correlacoes` |

## Decisões metodológicas

| Tema | Decisão |
|---|---|
| Suicídio | Causa básica CID-10 **X60–X84**, UF/município de **residência** |
| Violência autoprovocada | SINAN/VIOL com `LES_AUTOP = 1` (tentativas e autolesões notificadas) |
| Internações | SIH/SUS com diagnóstico principal no capítulo **F** |
| CAPS | CNES `TP_UNID = 70`; leitos de saúde mental `CODLEITO` 47, 73, 87 |
| População | Censo > estimativa; lacunas interpoladas linearmente |
| Taxa padronizada | Método direto, população-padrão Brasil 2010 |
| Pré × pós-pandemia | 2018–2019 vs. 2020–2023 |

Limitações (degrau populacional de 2022, notificação ≠ incidência, subnotificação no SIM,
correlações ecológicas) estão em [docs/ARQUITETURA.md](docs/ARQUITETURA.md#limitações-conhecidas).

## Roadmap

**Engenharia de dados**
- [x] SIM — mortalidade por suicídio (UF, município, perfil)
- [x] SINAN — violência autoprovocada
- [x] SIH/SUS — internações por transtornos mentais e custo
- [x] RAAS — produção dos CAPS
- [x] CNES — CAPS e leitos de saúde mental
- [x] IBGE — população (UF e município), estrutura etária, renda e Gini
- [x] Taxa padronizada por idade
- [x] Capacidade instalada vs. demanda
- [x] Granularidade municipal
- [x] Contratos de schema, testes de qualidade, manifesto de linhagem
- [x] CI (lint + testes), execução agendada de amostra, Docker
- [x] Orquestração com Dagster (assets, partições, checks, schedules)
- [ ] Publicar a gold na nuvem para o dashboard — ver "Como evoluir" na arquitetura

**Análise e produto** ([analise/](analise/README.md))
- [x] Snapshot versionado da gold para análise
- [x] 7 consultas SQL comentadas e 7 notebooks executados
- [x] Relatório executivo com figuras
- [x] Dashboard interativo (mapa, séries, prioridade, municípios)
- [ ] Publicar o dashboard (Streamlit Community Cloud)
- [ ] Série de conteúdo para o Janeiro Branco

## Fontes

- DATASUS — `ftp.datasus.gov.br/dissemin/publicos` (SIM, SINAN, SIHSUS, SIASUS, CNES)
- IBGE SIDRA — tabelas 6579, 1552, 4709, 7358, 7531, 7435; API de localidades

---

Se você ou alguém próximo precisa de apoio: **CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.
