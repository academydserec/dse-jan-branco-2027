# Arquitetura

Este documento explica **como** o pipeline funciona e **por que** cada decisão foi tomada.
Para o passo a passo de quem quer reproduzir o projeto, veja [REPLICAR.md](REPLICAR.md).
Para colunas e tipos, veja [DICIONARIO_DADOS.md](DICIONARIO_DADOS.md) (gerado por `jb docs`).

## Visão geral

```mermaid
flowchart LR
    subgraph Fontes
        FTP[(FTP DATASUS<br/>.dbc)]
        SIDRA[(API SIDRA / IBGE<br/>JSON)]
    end

    subgraph Bronze["Bronze — dado bruto (Parquet)"]
        B1[sim]:::b
        B2[sinan]:::b
        B3[sih]:::b
        B4[raas]:::b
        B5[cnes_st / cnes_lt]:::b
        B6[ibge]:::b
        MAN[_manifest.jsonl]:::m
    end

    subgraph Silver["Silver — limpo e tipado (Parquet)"]
        S1[suicidios]
        S2[autoprovocada]
        S3[internacoes]
        S4[raas]
        S5[caps / leitos]
        S6[populacao / estrutura_etaria<br/>socioeconomico / municipios]
        COB[cobertura]
    end

    subgraph Gold["Gold — DuckDB + Parquet/CSV"]
        G[14 tabelas analíticas]
        Q{{testes de qualidade}}
    end

    FTP -->|extract/datasus.py| B1 & B2 & B3 & B4 & B5
    SIDRA -->|extract/ibge.py| B6
    B1 & B2 & B3 & B4 & B5 & B6 -->|transform/*.py| S1 & S2 & S3 & S4 & S5 & S6
    B1 & B2 & B3 & B4 & B5 -.->|partições| COB
    S1 & S2 & S3 & S4 & S5 & S6 & COB -->|contratos + SQL| G
    G --> Q
    G --> D[Dashboard / notebooks]

    classDef b fill:#cd7f32,color:#fff
    classDef m fill:#999,color:#fff
```

| Camada | Formato | Conteúdo | Quem escreve |
|---|---|---|---|
| `bronze/_raw` | `.dbc` | cache dos arquivos originais do FTP | `extract/datasus.py` |
| `bronze/<fonte>` | Parquet, tudo texto | dado bruto + `_arquivo`, `_ingerido_em` | `extract/` |
| `silver/<dataset>` | Parquet tipado | filtros de negócio, decodificação, enriquecimento | `transform/` |
| `janeiro_branco.duckdb` + `gold/` | DuckDB, Parquet, CSV | indicadores prontos para consumo | `load/warehouse.py` |

## Fontes

| Base | O que responde | Arquivo | Volume (Brasil, 1 ano) |
|---|---|---|---|
| **SIM** | Quantos morrem por suicídio, quem, como | `DO{UF}{AAAA}.dbc` | 27 arquivos, ~1,5 milhão de óbitos (todas as causas) |
| **SINAN/VIOL** | Tentativas e autolesões notificadas | `VIOLBR{AA}.dbc` (nacional) | 1 arquivo, ~20 MB comprimido |
| **SIH/SUS** | Internações por transtorno mental e custo | `RD{UF}{AAMM}.dbc` | 324 arquivos/ano |
| **SIA/RAAS** | Pacientes e atendimentos em CAPS | `PS{UF}{AAMM}.dbc` | 324 arquivos/ano |
| **CNES** | Rede: CAPS (`ST`, `TP_UNID=70`) e leitos (`LT`) | `ST/LT{UF}{AAMM}.dbc` | 54 arquivos por competência |
| **IBGE** | Denominadores e contexto socioeconômico | API SIDRA | ~10 chamadas |

Tabelas SIDRA usadas: 6579 (estimativas), 1552 (Censo 2010), 4709 (Censo 2022),
7358 (projeção por idade), 7531 (renda per capita PNADC), 7435 (Gini PNADC).

## Decisões de design

### 1. Arquitetura medalhão em arquivos + DuckDB (sem servidor)
O volume total (dezenas de GB brutos no máximo, alguns GB em Parquet) cabe numa
máquina. DuckDB lê Parquet direto, roda SQL analítico em memória e não exige
infraestrutura — qualquer pessoa clona e roda. A troca por BigQuery/Snowflake/Databricks
é mecânica: a silver já está em Parquet particionado e a gold é SQL padrão.

### 2. Registro declarativo de fontes
`extract/sources.py` descreve cada base (diretórios, prefixo, granularidade, colunas).
O extrator é um só. Adicionar uma base nova (ex.: SINAN de intoxicação exógena) é
uma entrada no registro + um transform + um contrato.

### 3. Particionamento estilo Hive, um arquivo por partição de origem
`bronze/sih/ano=2023/mes=01/uf=AC.parquet`. Isso dá:
- **idempotência**: reexecutar não duplica; o arquivo da partição é reescrito;
- **incrementalidade**: a silver só reprocessa partições cuja bronze é mais nova (mtime);
- **paralelismo**: arquivos independentes são baixados em threads (I/O bound).

### 4. Bronze recortada, não transformada
Bases largas (SIH: 113 colunas, SINAN: 159) guardam só as colunas usadas. Isso reduz
disco e evita carregar campos pessoais sem necessidade (minimização, LGPD). Nenhuma
regra de negócio é aplicada na bronze — tudo fica como texto, como veio.

### 5. Contratos na fronteira silver → gold
`SILVER_CONTRACTS` declara colunas e tipos. As views do DuckDB fazem `CAST` explícito:
se um transform renomear uma coluna, o build falha imediatamente (teste
`test_contract_violation_breaks_build`). Dataset ausente vira tabela vazia com o schema,
então rodar só `--sources sim` também funciona.

### 6. Tabela de cobertura
Sem ela, um recorte parcial (`--ufs AC`) produziria zeros falsos para as outras 26 UFs
e diluiria a taxa nacional. `silver_cobertura` é derivada das partições processadas, e
toda gold de taxa parte dela. Para bases mensais, `meses_cobertos` mostra anos incompletos.

### 7. Denominadores consistentes
- Série populacional anual: censo > estimativa; lacunas interpoladas linearmente.
- Taxa padronizada por idade: a **proporção** por faixa etária vem da projeção IBGE e é
  multiplicada pela população total da série oficial — bruta e padronizada usam o mesmo
  total. Padrão: estrutura etária do Brasil em 2010 (método direto).

### 8. Qualidade como código
`quality.py` roda checks SQL no padrão "consulta que retorna violações" (como `dbt test`):
unicidade de granularidade em toda gold, completude de denominadores, intervalos
plausíveis, proporções que somam 1. `error` → exit code 1 (bloqueia CI); `warn` → relatório
em `gold/_qualidade.json`.

### 9. Linhagem e observabilidade
Cada arquivo ingerido gera uma linha em `bronze/_manifest.jsonl` (fonte, arquivo, linhas,
bytes, md5, horário). `jb status` resume. Toda linha da bronze carrega `_arquivo` e
`_ingerido_em`.

### 10. Privacidade
Os microdados do DATASUS são públicos e já anonimizados. Mesmo assim:
- o identificador de paciente do RAAS (já criptografado na origem) vira um hash truncado na silver;
- a gold só tem agregados;
- municípios pequenos têm taxa instável → a gold traz média móvel de 3 anos e a flag
  `populacao_pequena` para o dashboard não destacar números com poucos casos.

### 11. Orquestração com Dagster (opcional)
O CLI `jb` continua sendo o caminho principal; `orchestration/definitions.py` é uma
camada fina que expõe **as mesmas funções** como assets do Dagster. Nada de lógica
duplicada: se o CLI funciona, o Dagster funciona.

```mermaid
flowchart LR
    subgraph bronze["bronze (particionado)"]
        sim["sim<br/>UF × ano"]
        sinan["sinan<br/>ano"]
        mensal["sih · raas · cnes_st · cnes_lt<br/>UF × mês"]
        ibge["ibge_*"]
    end
    subgraph silver["silver (eager)"]
        s["suicidios · autoprovocada · internacoes<br/>raas · caps · leitos · cobertura · populacao…"]
    end
    subgraph gold["gold (eager)"]
        g["14 tabelas"]
        c{{23 asset checks}}
    end
    sim & sinan & mensal & ibge --> s --> g --> c
```

| Conceito Dagster | Como foi usado |
|---|---|
| **Assets** | um por dataset bronze/silver/gold; a linhagem da gold é **extraída do SQL** (regex sobre `silver_*`/`gold_*`), então nunca desatualiza |
| **Partições** | `UF × ano` (SIM), `ano` (SINAN), `UF × mês` (SIH, RAAS, CNES): reprocessar um único arquivo do DATASUS é um clique |
| **Asset checks** | gerados de `quality.CHECKS`; severidade `error` vira check **bloqueante** |
| **Pool de concorrência** | `datasus_ftp` com limite 4 (`dagster_home/dagster.yaml`): o FTP derruba conexões em excesso |
| **Retry policy** | 2 tentativas com backoff exponencial; arquivo ainda não publicado falha **sem** retry |
| **Automação declarativa** | silver e gold com `AutomationCondition.eager()`: atualizam sozinhas quando a bronze muda |
| **Schedules** | alinhados ao calendário de publicação (tabela abaixo) |
| **Resource** | `DataLake(data_dir=...)`: trocar o diretório (ou, no futuro, um bucket) num só lugar |

| Schedule | Quando | O que busca |
|---|---|---|
| `schedule_mensal` | dia 5, 06h | SIH, RAAS e CNES da competência de 3 meses atrás, 27 UFs |
| `schedule_sim` / `schedule_sinan` | 15/mar e 15/set | os 2 últimos anos, com `redownload` (preliminar → final) |
| `schedule_ibge` | 1º/set | estimativas populacionais e PNAD Contínua |

Por que Dagster e não Airflow: o modelo de *assets* espelha a arquitetura medalhão e as
partições nativas casam com o particionamento Hive. Airflow exigiria scheduler, banco e
webserver para dados que mudam uma vez por mês, e trataria tarefas em vez de dados.

## Tabelas gold

| Tabela | Pergunta que responde |
|---|---|
| `gold_suicidio_uf_ano` | Qual a taxa de suicídio de cada UF ao longo do tempo? |
| `gold_suicidio_padronizada_uf_ano` | E descontando diferenças de pirâmide etária? |
| `gold_suicidio_regiao_ano` | Como evoluem regiões e Brasil? |
| `gold_suicidio_perfil` | Quem são as vítimas e quais os métodos? |
| `gold_suicidio_municipio_ano` | Onde (município) estão as maiores taxas? Há CAPS lá? |
| `gold_autoprovocada_uf_ano` | Quantas tentativas/autolesões são notificadas? Quanta reincidência? |
| `gold_autoprovocada_perfil` | Perfil e meio das notificações |
| `gold_internacoes_uf_ano` | Quanto o SUS interna e gasta com transtornos mentais? |
| `gold_internacoes_grupo_cid` | Quais diagnósticos mais internam? |
| `gold_raas_uf_ano` | Quantos pacientes os CAPS acompanham? |
| `gold_capacidade_uf` | A rede instalada (CAPS, leitos) acompanha a demanda? |
| `gold_pandemia_uf` | O que mudou entre 2018–19 e 2020–23? |
| `gold_socioeconomico_uf_ano` | Indicadores lado a lado com renda e desigualdade |
| `gold_correlacoes` | Qual a associação (Pearson, entre UFs) com renda, Gini e CAPS? |

## Limitações conhecidas

- **Degrau populacional em 2022**: estimativas pré-2022 vinham do Censo 2010; o Censo 2022
  ficou abaixo delas em várias UFs, o que eleva a taxa de 2022 sem mudança nos óbitos.
- **Estrutura etária** vem da projeção IBGE revisão 2018 (pré-Censo 2022).
- **SINAN mede notificação**, não incidência: crescimento pode refletir melhora da vigilância
  (a notificação de violência autoprovocada se tornou compulsória e imediata em 2014).
- **Subnotificação de suicídio no SIM** (óbitos registrados como causa indeterminada,
  Y10–Y34) não é corrigida.
- **SIH cobre só o SUS**; internações privadas não aparecem.
- **Correlações são ecológicas** (nível UF, n = 27): descrevem associação, não causalidade.
- **Desempenho da conversão `.dbc`**: `dbfread` é Python puro. Os arquivos nacionais do SINAN
  (~400 mil linhas, 159 colunas) levam alguns minutos cada; as bases por UF são rápidas.
- **Códigos de leito de saúde mental** (47, 73, 87) seguem a tabela do CNES vigente;
  revise `CNES_LEITOS_SAUDE_MENTAL` se o DATASUS alterar a classificação.

## Como evoluir (próximos passos de engenharia)

| Evolução | Por quê | Onde mexer |
|---|---|---|
| dbt-duckdb na gold | lineage visual, docs e testes nativos | mover os SQL de `GOLD` para `models/` |
| Publicar a gold na nuvem (R2/S3/MotherDuck) | servir o dashboard | `DataLake` + `COPY ... TO 's3://...'` no asset `gold` (DuckDB `httpfs`) |
| Deploy do Dagster (Dagster+ ou container) | schedules rodando sem máquina ligada | `dagster_home/dagster.yaml` + Dockerfile |
| Conversão DBF mais rápida | SINAN nacional leva minutos por ano em `dbfread` | ler o DBF com Polars/`simpledbf` ou processos em paralelo |
| Delta Lake/Iceberg | time travel e upserts | trocar `to_parquet` por escrita Delta na silver |
| Great Expectations / Soda | checks com perfilamento automático | complementar `quality.py` |
| Correção de subnotificação | redistribuir causas mal definidas | novo transform em `silver_suicidios` |
