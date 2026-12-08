# Como usar este projeto no seu portfólio de **análise de dados**

Guia para quem está entrando (ou migrando) para análise de dados e quer um projeto que
mostre o ciclo completo: **pergunta de negócio → dados → SQL → análise → visualização →
recomendação**. Os dados já estão prontos em `analise/dados` — você não precisa saber
engenharia de dados para começar.

## 1. O que um recrutador procura (e onde está aqui)

| Competência de analista | Onde está neste projeto |
|---|---|
| Transformar um tema em **perguntas de negócio** | cada notebook abre com as perguntas que responde |
| **SQL** além do `SELECT *`: CTEs, janelas, agregação condicional | `analise/sql/01…07` (comentados linha a linha) |
| **Python/pandas** para explorar e cruzar fontes | `analise/notebooks/` |
| Escolher **a métrica certa** | taxa por 100 mil, taxa **padronizada por idade**, razão de taxas, média móvel |
| **Estatística aplicada** sem exagero | IC de Poisson, projeção de tendência com intervalo de predição, correlação com p-valor |
| **Visualização** que comunica | título = conclusão; paleta validada para daltonismo; um eixo por gráfico |
| **Dashboard** interativo | `analise/dashboard/app.py` (Streamlit) |
| **Storytelling** e recomendação | `analise/RELATORIO.md` |
| Saber **os limites** dos dados | seção "Limitações" em cada notebook e no relatório |
| **Ética** com tema sensível | diretrizes da OMS para comunicação sobre suicídio; CVV em todo material |

## 2. Rodar em 5 minutos

```powershell
git clone <url-do-seu-fork>
cd dse-jan-branco-2027
python -m venv .venv
.venv\Scripts\Activate.ps1                # Linux/macOS: source .venv/bin/activate
pip install -e ".[analise]"
jupyter lab analise/notebooks              # notebooks
jb dashboard                               # dashboard em http://localhost:8501
```

Os notebooks já estão salvos **com as saídas**, então você (e quem visita seu GitHub) pode
lê-los direto no navegador sem executar nada.

## 3. Roteiro de estudo sugerido (2–3 semanas)

| Etapa | O que fazer | Entregável |
|---|---|---|
| 1. Entender os dados | ler `00_guia_dos_dados` e o dicionário (`docs/DICIONARIO_DADOS.md`) | anotações: granularidade de cada tabela |
| 2. SQL | reescrever as consultas de `analise/sql` **sem olhar** e comparar | 7 consultas suas |
| 3. Exploração | refazer `01_panorama` e `02_quem` com suas próprias perguntas | 2 notebooks |
| 4. Métodos | entender taxa padronizada e IC de Poisson (refaça à mão para 1 UF) | uma célula explicando com suas palavras |
| 5. Visualização | refazer 3 gráficos do relatório com outra forma e comparar | antes/depois |
| 6. Dashboard | adicionar uma aba nova (ex.: internações por grupo de CID) | PR no seu fork |
| 7. Narrativa | escrever o seu relatório de 1 página para um gestor de saúde | `RELATORIO.md` seu |

## 4. Ideias para deixar o projeto **seu**

- Recorte por **uma UF ou capital** e compare com a média nacional.
- **Juventude**: foque em 10–29 anos (notificações cresceram muito nessa faixa).
- **Sazonalidade**: o SIM tem o mês do óbito — há meses com mais casos? (o mês está na silver do pipeline; crie um mart novo em `analytics/snapshot.py`).
- **Custo** das internações psiquiátricas por grupo de diagnóstico e UF.
- **Política pública**: a expansão de CAPS acompanha onde a taxa mais cresceu?
- **Comparação internacional**: taxas padronizadas da OMS (Global Health Observatory).

## 5. Como apresentar

**README do repositório** (o recrutador lê em 1 minuto): a pergunta, 3 achados com um gráfico
cada, o link do dashboard e "como rodar" em 3 linhas.

**Publicar o dashboard de graça:** Streamlit Community Cloud → "New app" → aponte para
`analise/dashboard/app.py` no seu fork. Os dados já estão no repositório.

**Na entrevista**, prepare respostas curtas para:

| Pergunta provável | Resposta que mostra maturidade |
|---|---|
| "Por que taxa padronizada?" | Porque UFs têm pirâmides etárias diferentes; sem ajustar, eu compararia estrutura etária, não risco. |
| "Esse ranking de municípios é confiável?" | Só para municípios maiores; mostrei IC de Poisson e usei média de 3 anos porque com poucos casos a taxa oscila muito. |
| "A pandemia aumentou os suicídios?" | A taxa de 2020–2023 ficou acima da tendência anterior, mas há um degrau no denominador em 2022 (Censo) e é uma análise observacional, não causal. |
| "Renda explica a mortalidade?" | A correlação entre 27 UFs é ecológica e fraca/moderada; não permite concluir nada sobre indivíduos. |
| "O que você recomendaria?" | Priorizar as UFs no quadrante "taxa alta, rede pequena", com o índice como ponto de partida e validação com os gestores locais. |

**Post para o Janeiro Branco (LinkedIn)** — estrutura que funciona:
1. Um dado que surpreende (com fonte).
2. O gráfico principal.
3. O que você fez em uma frase ("cruzei 6 bases públicas do DATASUS e do IBGE…").
4. Uma limitação honesta.
5. Link do repositório e do dashboard.
6. **CVV 188** no final.

## 6. Comunicação responsável (obrigatório neste tema)

Seguindo as recomendações da OMS para quem publica sobre suicídio:
- não detalhe meios além de categorias amplas; não use imagens de métodos ou locais;
- evite "epidemia", "explosão" e linguagem sensacionalista;
- não apresente suicídio como solução nem como resultado de uma única causa;
- inclua sempre onde buscar ajuda: **CVV — 188 (24h, gratuito) · cvv.org.br**;
- trate os números como pessoas: são vidas, famílias e comunidades.

## 7. Checklist antes de publicar

- [ ] Todo gráfico tem título com a conclusão, fonte e unidade.
- [ ] Toda comparação entre UFs usa taxa padronizada (ou explica por que não).
- [ ] Rankings de municípios pequenos têm IC ou foram filtrados.
- [ ] Limitações explícitas em cada análise.
- [ ] Notebooks executam do início ao fim (`make notebooks`).
- [ ] Dashboard publicado e link no README.
- [ ] CVV em todo material público.
