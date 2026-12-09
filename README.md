# Mapa da Saúde Mental no Brasil — Janeiro Branco 2027

> **Se você ou alguém próximo precisa de apoio: CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.

Projeto de portfólio sobre saúde mental no Brasil com **dados públicos** do DATASUS e do IBGE:
mortalidade por suicídio, autolesões notificadas, internações por transtornos mentais e a rede
de atenção psicossocial (CAPS e leitos).

O repositório tem **quatro projetos**, um para cada carreira em dados e IA. A `main` reúne o código
dos quatro; cada projeto também tem a sua branch, com um README específico da área e o passo a passo
completo para reproduzir. Escolha o da sua carreira, ou faça todos.

## Como acessar cada projeto

```powershell
git clone https://github.com/academydserec/dse-jan-branco-2027.git
cd dse-jan-branco-2027
```

| Projeto | Comando | Ou pelo navegador |
|---|---|---|
| 🛠️ Engenharia de dados | `git switch data-engineer` | [branch `data-engineer`](https://github.com/academydserec/dse-jan-branco-2027/tree/data-engineer) |
| 📊 Análise de dados | `git switch analista-dados` | [branch `analista-dados`](https://github.com/academydserec/dse-jan-branco-2027/tree/analista-dados) |
| 🔬 Ciência de dados | `git switch data-scientist` | [branch `data-scientist`](https://github.com/academydserec/dse-jan-branco-2027/tree/data-scientist) |
| 🤖 Engenharia de IA | `git switch engenharia-ia` | [branch `engenharia-ia`](https://github.com/academydserec/dse-jan-branco-2027/tree/engenharia-ia) |

## O que você consegue realizar em cada um

### 🛠️ Engenharia de dados — branch `data-engineer`

Para quem quer trabalhar como **engenheiro(a) de dados**.

Você constrói um **pipeline que transforma seis bases públicas brutas em dados confiáveis**:

- baixa automaticamente os arquivos do DATASUS e da API do IBGE;
- organiza os dados em camadas (bronze → silver → gold) e entrega 14 tabelas analíticas num warehouse DuckDB;
- garante a qualidade com testes de dados e contratos de schema;
- orquestra tudo com Dagster, roda em Docker e é testado no CI a cada push.

**Resultado:** dados prontos e confiáveis sobre saúde mental para o Brasil inteiro, que se
atualizam com um comando.

### 📊 Análise de dados — branch `analista-dados`

Para quem quer trabalhar como **analista de dados**. Não é preciso rodar o pipeline: os dados
já vêm prontos na branch.

Você transforma os dados em **respostas e recomendações**:

- responde perguntas de negócio com SQL e notebooks (tendência, perfil, tentativas, rede, pandemia, desigualdade);
- usa os métodos certos: taxa padronizada por idade, intervalos de confiança, projeção de tendência;
- comunica com gráficos claros, um relatório executivo e um dashboard interativo.

**Resultado:** um diagnóstico de onde e para quem agir, com recomendações para gestores de
saúde e um dashboard pronto para publicar.

### 🔬 Ciência de dados — branch `data-scientist`

Para quem quer trabalhar como **cientista de dados**. Não é preciso rodar o pipeline: os dados
de modelagem já vêm na branch.

Você usa **modelos para responder o que a contagem simples não responde**:

- identifica os municípios com risco realmente alto com estimação Bayesiana empírica;
- prevê os óbitos por UF, comparando modelos ano a ano e calibrando o intervalo de incerteza;
- treina um classificador sobre repetição da autolesão, com validação no tempo, análise de equidade e Model Card.

**Resultado:** modelos validados, com incerteza e limites de uso documentados.

### 🤖 Engenharia de IA — branch `engenharia-ia`

Para quem quer trabalhar como **engenheiro(a) de IA**. Roda tudo na sua máquina, com um modelo
de linguagem pequeno pelo [Ollama](https://ollama.com): sem chave de API e sem custo por pergunta.

Você constrói um **assistente que responde perguntas sobre os indicadores e a metodologia**:

- busca na documentação do projeto (BM25) e consultas aos dados agregados da camada gold;
- o modelo escolhe a consulta e redige a resposta, enquanto o código extrai local e ano;
- confere os números da resposta contra os dados e responde com regras fixas (CVV 188) a pedidos de ajuda;
- mede a qualidade com uma avaliação e entrega uma API (FastAPI) e uma conversa no navegador (Streamlit).

**Resultado:** um assistente local, avaliado e com limites documentados. Guia em [`ia/README.md`](ia/README.md).

## Se você fizer todos

Juntos, os projetos formam um **produto de dados completo, da fonte à decisão**:

```
 dados públicos ─► engenharia ─► dados confiáveis ─┬─► análise  ─► o que aconteceu, relatório e dashboard
 (DATASUS, IBGE)    (pipeline)    (gold + testes)  └─► ciência  ─► o que esperar, onde o risco é maior
```

| Com todos você terá | |
|---|---|
| **Um sistema de inteligência em saúde mental** | pipeline agendado que busca e valida os dados, painel que mostra a situação atual e modelos que apontam risco municipal e projetam os próximos anos, e um assistente local que responde perguntas sobre tudo isso |
| **O ciclo completo de dados no portfólio** | ingestão, qualidade, orquestração, SQL, visualização, estatística, aprendizado de máquina e comunicação |
| **Um caso para contar em entrevista** | "fui do FTP do DATASUS até recomendações e modelos validados para o SUS" |

A ordem recomendada é **engenharia, depois análise, ciência de dados e, por fim, IA**: você entende de
onde vem cada número antes de interpretá-lo, e conhece o problema antes de modelá-lo. As pontes
são dois comandos: `jb snapshot` leva a camada gold para a análise, e `jb ds-dataset` monta o
dataset de modelagem a partir do pipeline.

## Fontes de dados

| Fonte | Conteúdo |
|---|---|
| SIM (DATASUS) | óbitos por suicídio (CID-10 X60–X84) |
| SINAN (DATASUS) | notificações de violência autoprovocada |
| SIH/SUS (DATASUS) | internações por transtornos mentais (CID-10 capítulo F) |
| SIA/RAAS (DATASUS) | atendimentos em CAPS |
| CNES (DATASUS) | CAPS e leitos de saúde mental |
| IBGE (SIDRA) | população, estrutura etária, renda per capita e Gini |

## Comunicação responsável

Este projeto segue as recomendações da OMS para quem publica sobre suicídio: meios apenas em
categorias amplas, sem linguagem sensacionalista, sem atribuir o suicídio a uma causa única e
sempre com canais de ajuda.

**Precisa conversar? CVV — 188**, 24 horas, gratuito · cvv.org.br
Criado por @MGabrielaAlvesZuppardo
