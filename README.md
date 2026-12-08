# Mapa da Saúde Mental no Brasil — projeto de **engenharia de dados**

> **Se você ou alguém próximo precisa de apoio: CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.

Pipeline que baixa seis bases públicas de saúde (DATASUS e IBGE), limpa, integra e entrega
tabelas analíticas confiáveis sobre mortalidade por suicídio, autolesões notificadas,
internações por transtornos mentais e a rede de atenção psicossocial (CAPS e leitos).

**Ao reproduzir este projeto você terá:** um pipeline em camadas (bronze → silver → gold)
rodando na sua máquina, um warehouse DuckDB com 14 tabelas prontas para análise, testes de
qualidade de dados, orquestração com Dagster, CI e Docker.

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

## Pré-requisitos

| Item | Observação |
|---|---|
| Python 3.11+ e Git | — |
| Disco | ~1 GB para a amostra; 15–25 GB para o Brasil inteiro |
| Rede | acesso a `ftp.datasus.gov.br` (porta 21) e `apisidra.ibge.gov.br`; redes corporativas costumam bloquear FTP |
| Docker (opcional) | alternativa se o `pyreaddbc` não instalar no Windows |

Nenhuma conta ou chave de API: todas as fontes são públicas.

## Reproduzir passo a passo

**1. Instalar**

```powershell
git clone https://github.com/academydserec/dse-jan-branco-2027.git
cd dse-jan-branco-2027
git switch data-engineer
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

No Linux ou macOS, ative o ambiente com `source .venv/bin/activate`. Se o PowerShell bloquear a
ativação, rode antes `Set-ExecutionPolicy -Scope Process RemoteSigned`.

**2. Conferir que tudo funciona (sem rede)**

```powershell
pytest
```

**3. Rodar uma amostra (cerca de 10 minutos):** Acre e Roraima, todas as fontes

```powershell
jb run --years 2019-2023 --monthly-years 2023 --ufs AC,RR --municipal
```

**4. Ver o resultado**

```powershell
jb status
```

```powershell
python -c "import duckdb; print(duckdb.connect('data/janeiro_branco.duckdb').sql('FROM gold_suicidio_padronizada_uf_ano'))"
```

As tabelas também ficam em `data/gold/*.parquet|csv`, e o relatório de qualidade em
`data/gold/_qualidade.json`.

**5. (Opcional) Brasil inteiro:** algumas horas na primeira execução; é idempotente e pode ser retomado

```powershell
jb run --years 2015-2023 --monthly-years 2023 --municipal --workers 8
```

**6. (Opcional) Orquestrar com Dagster**

```powershell
pip install -e ".[dagster]"
$env:DAGSTER_HOME = "$PWD\dagster_home"
dagster dev
```

Abre em http://localhost:3000, com os assets, as partições por UF e mês e os checks de
qualidade.

**7. (Opcional) Docker**

```powershell
docker compose run --rm pipeline run --years 2019-2023 --monthly-years 2023 --ufs AC,RR
```

## Comandos

| Comando | O que faz |
|---|---|
| `jb run` | extract → silver → gold → quality |
| `jb extract --sources sim,ibge` | só baixa (fontes: `sim, sinan, sih, raas, cnes, ibge`) |
| `jb silver` / `jb gold` | reprocessa sem baixar (silver é incremental; `--force` refaz tudo) |
| `jb quality` | testes de dados; sai com código 1 se houver falha |
| `jb status` | resumo do que já foi ingerido |
| `jb docs` | regenera o dicionário de dados |

## O que o pipeline entrega (gold)

| Tema | Tabelas |
|---|---|
| Mortalidade por suicídio | `gold_suicidio_uf_ano`, `gold_suicidio_padronizada_uf_ano`, `gold_suicidio_regiao_ano`, `gold_suicidio_perfil`, `gold_suicidio_municipio_ano` |
| Violência autoprovocada | `gold_autoprovocada_uf_ano`, `gold_autoprovocada_perfil` |
| Internações (CID F) | `gold_internacoes_uf_ano`, `gold_internacoes_grupo_cid` |
| Rede e capacidade | `gold_raas_uf_ano`, `gold_capacidade_uf` |
| Contexto | `gold_pandemia_uf`, `gold_socioeconomico_uf_ano`, `gold_correlacoes` |

Colunas e tipos: [docs/DICIONARIO_DADOS.md](docs/DICIONARIO_DADOS.md).

## Como o projeto foi construído (uma etapa por commit)

Para estudar o projeto crescendo, siga os commits na ordem (`git log --reverse --oneline`)
e use `git switch --detach <hash>` para voltar a cada etapa.

| Etapa | O que fazer para ter algo similar | Commit | Entregável |
|---|---|---|---|
| 1. Estrutura | Pacote Python, `pyproject.toml`, configurações e dicionários de códigos | `e5cd3a2` | projeto instalável |
| 2. Extração | Baixar uma fonte, entender o `.dbc` e generalizar num extrator com retry, cache e manifesto | `56a8299` | camada bronze |
| 3. Limpeza | Regras de negócio: filtros de CID, decodificação de idade, UF de residência | `f79bc77` | camada silver |
| 4. Modelagem | Tabelas analíticas em SQL, contratos de schema e testes de qualidade | `7f94473` | camada gold |
| 5. Testes | Testes com dados pequenos montados à mão | `6501357` | `pytest` sem rede |
| 6. Orquestração | Assets particionados, checks e agendamentos no Dagster | `96e2b68` | `dagster dev` |
| 7. Infraestrutura | Docker e CI com lint e testes | `6389081` | CI verde |
| 8. Documentação | Arquitetura, decisões, limitações e dicionário gerado do código | `bd7d489` | docs |

## Para ir além

- [docs/REPLICAR.md](docs/REPLICAR.md): armadilhas comuns, como adaptar para outro tema e como apresentar no portfólio.
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md): decisões de design, limitações conhecidas e próximos passos.

## Limitações

Subnotificação de suicídio no SIM; notificação no SINAN não é incidência; degrau populacional
no ano do Censo 2022; o SIH cobre só o SUS. Detalhes em
[docs/ARQUITETURA.md](docs/ARQUITETURA.md#limitações-conhecidas).

## Fontes

- DATASUS: `ftp.datasus.gov.br/dissemin/publicos` (SIM, SINAN, SIHSUS, SIASUS, CNES)
- IBGE SIDRA: tabelas 6579, 1552, 4709, 7358, 7531, 7435; API de localidades
