# Dicionário de dados

> Gerado automaticamente por `jb docs` a partir do código. Não edite à mão.

## Fontes (bronze)

| Fonte | Descrição | Arquivo | Granularidade | Diretórios FTP |
|---|---|---|---|---|
| `sim` | Declarações de óbito (SIM) | `DO…dbc` | uf_ano | `/dissemin/publicos/SIM/CID10/DORES`<br>`/dissemin/publicos/SIM/PRELIM/DORES` |
| `sinan` | Notificações de violência interpessoal/autoprovocada (SINAN) | `VIOL…dbc` | br_ano | `/dissemin/publicos/SINAN/DADOS/FINAIS`<br>`/dissemin/publicos/SINAN/DADOS/PRELIM` |
| `sih` | AIH reduzida — internações hospitalares (SIH/SUS) | `RD…dbc` | uf_mes | `/dissemin/publicos/SIHSUS/200801_/Dados` |
| `raas` | RAAS psicossocial — atendimentos em CAPS (SIA/SUS) | `PS…dbc` | uf_mes | `/dissemin/publicos/SIASUS/200801_/Dados` |
| `cnes_st` | CNES — Estabelecimentos | `ST…dbc` | uf_mes | `/dissemin/publicos/CNES/200508_/Dados/ST` |
| `cnes_lt` | CNES — Leitos | `LT…dbc` | uf_mes | `/dissemin/publicos/CNES/200508_/Dados/LT` |
| `ibge` | SIDRA (população, estrutura etária, renda, Gini) e API de localidades | JSON | UF/município × ano | `apisidra.ibge.gov.br` |

## Silver (contratos)

Cada dataset é lido com as colunas e tipos abaixo. Mudança de schema quebra o build.

### `silver_suicidios`

| Coluna | Tipo |
|---|---|
| `ano` | BIGINT |
| `mes` | BIGINT |
| `cid10` | VARCHAR |
| `cid10_3` | VARCHAR |
| `metodo` | VARCHAR |
| `cod_mun_res` | VARCHAR |
| `cod_uf_res` | VARCHAR |
| `idade` | BIGINT |
| `faixa_etaria` | VARCHAR |
| `sexo` | VARCHAR |
| `raca_cor` | VARCHAR |
| `estado_civil` | VARCHAR |
| `escolaridade` | VARCHAR |
| `local_ocorrencia` | VARCHAR |

### `silver_autoprovocada`

| Coluna | Tipo |
|---|---|
| `ano` | BIGINT |
| `cod_uf_res` | VARCHAR |
| `cod_mun_res` | VARCHAR |
| `idade` | BIGINT |
| `faixa_etaria` | VARCHAR |
| `sexo` | VARCHAR |
| `raca_cor` | VARCHAR |
| `local_ocorrencia` | VARCHAR |
| `meio_principal` | VARCHAR |
| `reincidente` | BOOLEAN |
| `obito_por_violencia` | BOOLEAN |

### `silver_internacoes`

| Coluna | Tipo |
|---|---|
| `ano` | BIGINT |
| `mes` | BIGINT |
| `cnes` | VARCHAR |
| `cod_mun_res` | VARCHAR |
| `cod_uf_res` | VARCHAR |
| `cod_uf_atend` | VARCHAR |
| `cid10` | VARCHAR |
| `grupo_cid` | VARCHAR |
| `leito_psiquiatrico` | BOOLEAN |
| `carater` | VARCHAR |
| `idade` | BIGINT |
| `faixa_etaria` | VARCHAR |
| `sexo` | VARCHAR |
| `raca_cor` | VARCHAR |
| `dias_permanencia` | BIGINT |
| `valor_total` | DOUBLE |
| `obito` | BOOLEAN |

### `silver_raas`

| Coluna | Tipo |
|---|---|
| `ano` | BIGINT |
| `mes` | BIGINT |
| `cnes` | VARCHAR |
| `cod_mun_caps` | VARCHAR |
| `cod_uf_caps` | VARCHAR |
| `cod_mun_res` | VARCHAR |
| `cod_uf_res` | VARCHAR |
| `paciente_id` | VARCHAR |
| `faixa_etaria` | VARCHAR |
| `sexo` | VARCHAR |
| `grupo_cid` | VARCHAR |
| `atendimentos` | BIGINT |
| `situacao_rua` | BOOLEAN |

### `silver_caps`

| Coluna | Tipo |
|---|---|
| `cnes` | VARCHAR |
| `cod_mun` | VARCHAR |
| `cod_uf` | VARCHAR |
| `competencia` | VARCHAR |
| `vinculo_sus` | BOOLEAN |

### `silver_leitos`

| Coluna | Tipo |
|---|---|
| `cnes` | VARCHAR |
| `cod_mun` | VARCHAR |
| `cod_uf` | VARCHAR |
| `competencia` | VARCHAR |
| `cod_leito` | VARCHAR |
| `tipo_leito` | VARCHAR |
| `qt_existente` | BIGINT |
| `qt_sus` | BIGINT |

### `silver_populacao`

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `ano` | BIGINT |
| `populacao` | BIGINT |
| `fonte` | VARCHAR |

### `silver_populacao_municipio`

| Coluna | Tipo |
|---|---|
| `cod_mun` | VARCHAR |
| `ano` | BIGINT |
| `populacao` | BIGINT |
| `fonte` | VARCHAR |

### `silver_estrutura_etaria`

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `ano` | BIGINT |
| `faixa_etaria` | VARCHAR |
| `proporcao` | DOUBLE |

### `silver_socioeconomico`

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `ano` | BIGINT |
| `renda_domiciliar_pc` | DOUBLE |
| `gini` | DOUBLE |

### `silver_municipios`

| Coluna | Tipo |
|---|---|
| `cod_mun` | VARCHAR |
| `nome_municipio` | VARCHAR |
| `cod_uf` | VARCHAR |

### `silver_cobertura`

| Coluna | Tipo |
|---|---|
| `fonte` | VARCHAR |
| `cod_uf` | VARCHAR |
| `ano` | BIGINT |
| `mes` | BIGINT |

## Gold

### `gold_suicidio_uf_ano`

Óbitos por suicídio (X60–X84) e taxa bruta por 100 mil hab., por UF de residência e ano.

Granularidade: uma linha por (`cod_uf`, `ano`).

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `nome_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `ano` | BIGINT |
| `obitos` | BIGINT |
| `populacao` | BIGINT |
| `taxa_100k` | DOUBLE |

### `gold_suicidio_padronizada_uf_ano`

Taxa de suicídio padronizada por idade (método direto; padrão = Brasil 2010). Permite comparar UFs com pirâmides etárias diferentes.

Granularidade: uma linha por (`cod_uf`, `ano`).

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `ano` | BIGINT |
| `obitos` | BIGINT |
| `taxa_bruta_100k` | DOUBLE |
| `taxa_padronizada_100k` | DOUBLE |

### `gold_suicidio_regiao_ano`

Série de óbitos e taxa bruta por região e para o Brasil.

Granularidade: uma linha por (`regiao`, `ano`).

| Coluna | Tipo |
|---|---|
| `regiao` | VARCHAR |
| `ano` | BIGINT |
| `obitos` | HUGEINT |
| `populacao` | HUGEINT |
| `taxa_100k` | DOUBLE |
| `ufs_cobertas` | BIGINT |

### `gold_suicidio_perfil`

Contagem de óbitos por suicídio segmentada (sexo, idade, raça/cor, método, escolaridade, local).

| Coluna | Tipo |
|---|---|
| `ano` | BIGINT |
| `regiao` | VARCHAR |
| `sexo` | VARCHAR |
| `faixa_etaria` | VARCHAR |
| `raca_cor` | VARCHAR |
| `metodo` | VARCHAR |
| `escolaridade` | VARCHAR |
| `local_ocorrencia` | VARCHAR |
| `obitos` | BIGINT |

### `gold_suicidio_municipio_ano`

Óbitos e taxa por município de residência, com média móvel de 3 anos (taxas municipais são instáveis em populações pequenas) e nº de CAPS na última competência.

Granularidade: uma linha por (`cod_mun`, `ano`).

| Coluna | Tipo |
|---|---|
| `cod_mun` | VARCHAR |
| `nome_municipio` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `ano` | BIGINT |
| `obitos` | BIGINT |
| `populacao` | BIGINT |
| `taxa_100k` | DOUBLE |
| `taxa_media_movel_3a_100k` | DOUBLE |
| `populacao_pequena` | BOOLEAN |
| `n_caps` | BIGINT |

### `gold_autoprovocada_uf_ano`

Notificações de violência autoprovocada (SINAN) e taxa por 100 mil hab., por UF de residência.

Granularidade: uma linha por (`cod_uf`, `ano`).

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `ano` | BIGINT |
| `notificacoes` | BIGINT |
| `populacao` | BIGINT |
| `taxa_100k` | DOUBLE |
| `pct_reincidente` | DOUBLE |
| `pct_feminino` | DOUBLE |

### `gold_autoprovocada_perfil`

Notificações de violência autoprovocada segmentadas (sexo, idade, raça/cor, meio, reincidência).

| Coluna | Tipo |
|---|---|
| `ano` | BIGINT |
| `regiao` | VARCHAR |
| `sexo` | VARCHAR |
| `faixa_etaria` | VARCHAR |
| `raca_cor` | VARCHAR |
| `meio_principal` | VARCHAR |
| `local_ocorrencia` | VARCHAR |
| `reincidente` | BOOLEAN |
| `notificacoes` | BIGINT |

### `gold_internacoes_uf_ano`

Internações SUS com diagnóstico principal em transtornos mentais (CID F): volume, taxa, permanência, custo e óbitos, por UF de residência.

Granularidade: uma linha por (`cod_uf`, `ano`).

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `ano` | BIGINT |
| `meses_cobertos` | BIGINT |
| `internacoes` | BIGINT |
| `populacao` | BIGINT |
| `taxa_100k` | DOUBLE |
| `permanencia_media_dias` | DOUBLE |
| `valor_total` | DOUBLE |
| `valor_medio` | DOUBLE |
| `obitos` | BIGINT |
| `pct_leito_psiquiatrico` | DOUBLE |

### `gold_internacoes_grupo_cid`

Internações por grupo diagnóstico do capítulo F, sexo e faixa etária.

| Coluna | Tipo |
|---|---|
| `ano` | BIGINT |
| `regiao` | VARCHAR |
| `grupo_cid` | VARCHAR |
| `sexo` | VARCHAR |
| `faixa_etaria` | VARCHAR |
| `carater` | VARCHAR |
| `internacoes` | BIGINT |
| `dias` | HUGEINT |
| `valor_total` | DOUBLE |

### `gold_raas_uf_ano`

Produção dos CAPS (RAAS): atendimentos e pacientes distintos por UF do CAPS e ano.

Granularidade: uma linha por (`cod_uf`, `ano`).

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `ano` | BIGINT |
| `meses_cobertos` | BIGINT |
| `atendimentos` | HUGEINT |
| `pacientes` | BIGINT |
| `pacientes_situacao_rua` | BIGINT |
| `populacao` | BIGINT |
| `pacientes_100k` | DOUBLE |

### `gold_capacidade_uf`

Capacidade instalada (CAPS e leitos de saúde mental, CNES) vs. demanda do ano anterior à competência (internações, pacientes em CAPS, óbitos por suicídio).

Granularidade: uma linha por (`cod_uf`, `competencia`).

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `nome_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `competencia` | VARCHAR |
| `populacao` | BIGINT |
| `n_caps` | BIGINT |
| `caps_100k` | DOUBLE |
| `leitos_saude_mental` | HUGEINT |
| `leitos_saude_mental_sus` | HUGEINT |
| `leitos_sus_100k` | DOUBLE |
| `ano_demanda` | INTEGER |
| `internacoes_ano_demanda` | BIGINT |
| `internacoes_por_leito_sus` | DOUBLE |
| `pacientes_caps_ano_demanda` | BIGINT |
| `pacientes_por_caps` | DOUBLE |
| `obitos_suicidio_ano_demanda` | BIGINT |

### `gold_pandemia_uf`

Comparação pré-pandemia (2018, 2019) vs. pós (2020, 2021, 2022, 2023): taxa de suicídio e de notificação de violência autoprovocada (média do período).

Granularidade: uma linha por (`cod_uf`).

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `nome_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `taxa_pre` | DOUBLE |
| `taxa_pos` | DOUBLE |
| `variacao_pct` | DOUBLE |
| `taxa_notif_pre` | DOUBLE |
| `taxa_notif_pos` | DOUBLE |
| `variacao_notif_pct` | DOUBLE |

### `gold_socioeconomico_uf_ano`

Indicadores de saúde mental lado a lado com renda domiciliar per capita e Gini (PNAD Contínua).

Granularidade: uma linha por (`cod_uf`, `ano`).

| Coluna | Tipo |
|---|---|
| `cod_uf` | VARCHAR |
| `sigla_uf` | VARCHAR |
| `regiao` | VARCHAR |
| `ano` | BIGINT |
| `taxa_suicidio_100k` | DOUBLE |
| `taxa_suicidio_padronizada_100k` | DOUBLE |
| `taxa_notif_autoprovocada_100k` | DOUBLE |
| `taxa_internacoes_100k` | DOUBLE |
| `renda_domiciliar_pc` | DOUBLE |
| `gini` | DOUBLE |

### `gold_correlacoes`

Correlação de Pearson entre UFs, por ano, de indicadores de saúde mental com renda, Gini e cobertura de CAPS. Descritivo: correlação ecológica não implica causalidade.

Granularidade: uma linha por (`ano`, `indicador`, `fator`).

| Coluna | Tipo |
|---|---|
| `ano` | BIGINT |
| `indicador` | VARCHAR |
| `fator` | VARCHAR |
| `n_ufs` | BIGINT |
| `pearson_r` | DOUBLE |

## Testes de qualidade

| Check | Severidade | Regra |
|---|---|---|
| `populacao_positiva` | error | toda UF/ano tem população > 0 |
| `populacao_completa` | error | todo UF/ano com dados de saúde tem denominador populacional |
| `suicidio_cid_no_intervalo` | error | silver de suicídios só contém X60–X84 |
| `suicidio_uf_residencia_preenchida` | warn | no máximo 2% dos óbitos sem UF de residência válida |
| `suicidio_idade_preenchida` | warn | no máximo 2% dos óbitos com idade ignorada (são excluídos da taxa padronizada) |
| `taxa_suicidio_plausivel` | warn | taxa bruta estadual entre 0,5 e 30 por 100 mil (fora disso, investigar) |
| `taxa_padronizada_presente` | error | toda UF/ano da taxa bruta tem taxa padronizada (quando há estrutura etária) |
| `estrutura_etaria_soma_1` | error | proporções por faixa etária somam 1 |
| `sih_ano_completo` | warn | internações: UF/ano com 12 competências (ano parcial subestima a taxa) |
| `raas_ano_completo` | warn | RAAS: UF/ano com 12 competências |
| `internacao_valor_nao_negativo` | error | valores e permanência não negativos |
| `correlacao_no_intervalo` | error | coeficiente de correlação em [-1, 1] |
| `unico__gold_suicidio_uf_ano` | error | granularidade única em gold_suicidio_uf_ano: (cod_uf, ano) |
| `unico__gold_suicidio_padronizada_uf_ano` | error | granularidade única em gold_suicidio_padronizada_uf_ano: (cod_uf, ano) |
| `unico__gold_suicidio_regiao_ano` | error | granularidade única em gold_suicidio_regiao_ano: (regiao, ano) |
| `unico__gold_suicidio_municipio_ano` | error | granularidade única em gold_suicidio_municipio_ano: (cod_mun, ano) |
| `unico__gold_autoprovocada_uf_ano` | error | granularidade única em gold_autoprovocada_uf_ano: (cod_uf, ano) |
| `unico__gold_internacoes_uf_ano` | error | granularidade única em gold_internacoes_uf_ano: (cod_uf, ano) |
| `unico__gold_raas_uf_ano` | error | granularidade única em gold_raas_uf_ano: (cod_uf, ano) |
| `unico__gold_capacidade_uf` | error | granularidade única em gold_capacidade_uf: (cod_uf, competencia) |
| `unico__gold_pandemia_uf` | error | granularidade única em gold_pandemia_uf: (cod_uf) |
| `unico__gold_socioeconomico_uf_ano` | error | granularidade única em gold_socioeconomico_uf_ano: (cod_uf, ano) |
| `unico__gold_correlacoes` | error | granularidade única em gold_correlacoes: (ano, indicador, fator) |
