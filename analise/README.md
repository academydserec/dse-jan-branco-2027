# Mapa da Saúde Mental no Brasil — trilha de **análise de dados**

> **Se você ou alguém próximo precisa de apoio: CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.

Projeto de análise sobre mortalidade por suicídio, violência autoprovocada e rede de atenção
psicossocial no Brasil, construído sobre a camada *gold* do [pipeline de engenharia](../README.md).
É a trilha para quem quer um portfólio de **analista de dados** — veja o
[guia de portfólio](PORTFOLIO.md).

## O problema

Janeiro Branco é a campanha nacional de saúde mental. Gestores precisam saber **onde** e
**para quem** agir. Este projeto responde, com dados públicos:

| # | Pergunta de negócio | Onde |
|---|---|---|
| 1 | A mortalidade por suicídio está subindo? Em que ritmo e onde? | [01_panorama](notebooks/01_panorama.ipynb) |
| 2 | Quem são as pessoas mais afetadas (idade, sexo)? | [02_quem](notebooks/02_quem.ipynb) |
| 3 | Como evoluem as tentativas e autolesões notificadas? | [03_tentativas](notebooks/03_tentativas.ipynb) |
| 4 | A rede de CAPS e leitos acompanha o risco? Onde priorizar? | [04_rede_e_prioridade](notebooks/04_rede_e_prioridade.ipynb) |
| 5 | O que mudou depois da pandemia? | [05_pandemia](notebooks/05_pandemia.ipynb) |
| 6 | Renda e desigualdade estão associadas? Quais municípios preocupam? | [06_desigualdade_e_municipios](notebooks/06_desigualdade_e_municipios.ipynb) |

## Principais achados

| | |
|---|---|
| **+50%** | alta da taxa de suicídio entre 2015 e 2023 (5,5 → 8,2 por 100 mil; 17 mil óbitos em 2023) |
| **+72%** | alta da taxa entre 20–29 anos; adultos de 20–39 anos passaram a ter as maiores taxas |
| **×4,6** | notificações de autolesão (39,7 mil → 182,4 mil); pico entre 15–19 anos |
| **34 × 4** | notificações por óbito: mulheres × homens |
| **r ≈ 0** | correlação entre cobertura de CAPS e mortalidade entre UFs |
| **7 UFs** | com taxa acima da mediana e rede abaixo dela (DF, MS, AP, AC, RO, PR, GO) |
| **r = 0,71** | notificação × renda da UF: notificar depende da capacidade de vigilância |

![Série por região](relatorio/figuras/fig01_serie_regioes.png)

Leia o [relatório executivo](RELATORIO.md) para as recomendações e as limitações.


## Estrutura

```
analise/
├── README.md              este arquivo
├── RELATORIO.md           relatório executivo (1 página + figuras)
├── PORTFOLIO.md           como usar e apresentar este projeto
├── dados/                 snapshot versionado da gold (Parquet) + malha das UFs
├── sql/                   7 consultas comentadas (CTEs, janelas, agregação condicional)
├── notebooks/             00–06, salvos COM as saídas (leitura direta no GitHub)
├── relatorio/figuras/     figuras do relatório (geradas por `jb relatorio`)
└── dashboard/app.py       dashboard Streamlit
```

O código reutilizável fica em `src/janeiro_branco/analytics/`:

| Módulo | Papel |
|---|---|
| `data.py` | lê o snapshot e expõe as tabelas como views DuckDB (`data.sql(...)`) |
| `indicadores.py` | **fonte única dos números** usados por notebooks, relatório e dashboard |
| `metrics.py` | taxa, IC de Poisson, razão de taxas, CAGR, projeção de tendência, correlação, índice de prioridade |
| `viz.py` | identidade visual (paleta validada para daltonismo, matplotlib e Plotly) |
| `report.py` | gera as figuras e `relatorio/numeros.json` |
| `snapshot.py` | exporta a gold do pipeline para `analise/dados` |

## Como rodar

```powershell
pip install -e ".[analise]"
```

```powershell
jupyter lab analise/notebooks
```

```powershell
jb dashboard
```

Para atualizar os dados (exige o pipeline de engenharia): `jb run ...`, depois `jb snapshot`,
`jb relatorio` e `make notebooks`.

## Métodos

| Métrica | Por que usar |
|---|---|
| **Taxa por 100 mil hab.** | compara territórios de tamanhos diferentes |
| **Taxa padronizada por idade** (método direto, padrão Brasil 2010) | compara UFs com pirâmides etárias diferentes |
| **IC 95% de Poisson** (exato) | mostra quando uma diferença é ruído — crucial em UFs e municípios pequenos |
| **Média móvel de 3 anos** (municípios) | suaviza oscilações de poucos casos |
| **Projeção linear 2015–2019** com intervalo de predição | "quanto esperaríamos sem a ruptura de 2020?" |
| **Notificações por óbito** | relação entre tentativas notificadas e mortes, por sexo e idade |
| **Índice de prioridade** (média de percentis) | combina risco e capacidade de forma explicável |
| **Correlação** (Pearson e Spearman, com p-valor) | associação entre UFs — sem inferência causal |

## Limitações

- **Subnotificação no SIM:** parte dos suicídios é registrada como causa indeterminada.
- **SINAN mede notificação**, não incidência: crescimento reflete também melhora da vigilância.
- **Degrau populacional em 2022:** o Censo 2022 contou menos gente que as estimativas anteriores
  em várias UFs; o denominador cai e a taxa sobe, sem mudança nos óbitos.
- **Perfis por região**, não por UF: razões entre SIM e SINAN são nacionais/regionais.
- **Sem população por sexo e raça/cor** no snapshot: para esses recortes mostramos distribuição
  ou razão de óbitos, não taxas.
- **Correlações ecológicas** (n = 27 UFs): descrevem territórios, não pessoas.
- **Análise observacional:** "acima da tendência" não prova causa.

## Comunicação responsável

Este material segue as recomendações da OMS: meios só em categorias amplas, sem linguagem
sensacionalista, sem atribuir o suicídio a uma causa única e sempre com canais de ajuda.
