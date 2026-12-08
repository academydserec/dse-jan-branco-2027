# Mapa da Saúde Mental no Brasil — projeto de **ciência de dados**

> **Se você ou alguém próximo precisa de apoio: CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.

Três problemas reais de saúde pública resolvidos com modelagem estatística e aprendizado de máquina
sobre dados públicos do DATASUS e do IBGE.

**Ao reproduzir este projeto você terá:** um modelo Bayesiano de risco municipal validado fora da
amostra, uma previsão por UF com intervalos calibrados e um classificador com 700 mil registros,
validação temporal, análise de equidade e Model Card. **Não é preciso rodar o pipeline:** os dados já
estão no repositório.

## Os três problemas

| # | Pergunta | Técnica | Resultado |
|---|---|---|---|
| 1 | Quais municípios têm risco **realmente** alto? | Bayes empírico (Poisson–Gama) para pequenas áreas | erro fora da amostra 7× menor que o da taxa bruta; 271 municípios de risco ≥ 50% acima da média, 137 sem CAPS |
| 2 | Quantos óbitos esperar em 2024–2025? | GLM Binomial Negativa, backtesting de origem móvel, intervalo calibrado | ~18,6 mil em 2024 (80%: 17,3–19,9 mil) |
| 3 | Que perfis concentram a **repetição** da autolesão? | Gradient boosting × regressão logística, calibração, equidade | AUC 0,68; calibração de ~1 p.p.; corte único prejudica homens e idosos |

## Pré-requisitos

- Python 3.11+ e Git
- ~2 GB de memória livre para treinar o classificador (cerca de 3 minutos)

## Reproduzir passo a passo

**1. Instalar** (Windows/PowerShell)

```powershell
git clone https://github.com/academydserec/dse-jan-branco-2027.git
cd dse-jan-branco-2027
git switch data-scientist
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[ciencia,dev]"
```

No Linux ou macOS, ative o ambiente com `source .venv/bin/activate`. Se o PowerShell bloquear a
ativação, rode antes `Set-ExecutionPolicy -Scope Process RemoteSigned`.

**2. Conferir a instalação** (cerca de 1 minuto)

```powershell
pytest tests/test_ds.py
```

Esperado: todos os testes passam.

**3. Problema 1, risco municipal:** abra e execute `01_risco_municipal_bayes.ipynb`

```powershell
jupyter lab ciencia/notebooks
```

Esperado: 271 municípios com risco ao menos 50% acima da média.

**4. Problema 2, previsão:** execute `02_previsao_ufs.ipynb`

Esperado: cerca de 18,6 mil óbitos projetados para 2024.

**5. Problema 3, classificação:** treine pelo terminal (cerca de 3 minutos) e depois leia
`03_modelo_reincidencia.ipynb`

```powershell
jb ds-treinar
```

Esperado: AUC próxima de 0,68 no ano de teste.

Os três notebooks já estão salvos com as saídas, então também dá para lê-los direto no GitHub.

## O que está em cada lugar

| Caminho | Conteúdo |
|---|---|
| `ciencia/notebooks/` | `01` risco municipal · `02` previsão · `03` classificação e equidade |
| `ciencia/MODEL_CARD.md` | uso pretendido, desempenho, equidade, limitações e monitoramento |
| `ciencia/dados/` | dataset de modelagem (702 mil linhas, 2 MB) |
| `ciencia/modelos/` | modelo treinado, métricas e tabela de equidade |
| `ciencia/figuras/` | figuras geradas pelos notebooks |
| `analise/dados/` | tabelas agregadas usadas nos problemas 1 e 2 |
| `src/janeiro_branco/ds/` | `small_area.py`, `forecast.py`, `classifier.py`, `dataset.py`, `plots.py` |

## Etapas para fazer um projeto similar

| Etapa | O que fazer | Onde ver |
|---|---|---|
| 1. Enquadrar o problema | Defina a decisão que o modelo apoia — e o que ele **não** deve decidir | `MODEL_CARD.md` |
| 2. Construir o dataset | Alvo claro, features disponíveis no momento do uso, minimização de dados pessoais | `ds/dataset.py` |
| 3. Baseline | Antes de qualquer modelo: média, último valor, prevalência | notebooks `01`–`03` |
| 4. Escolher o modelo pela estrutura dos dados | Contagens → Poisson/Binomial Negativa; poucas observações → Bayes; muitas linhas → boosting | `ds/small_area.py`, `ds/forecast.py` |
| 5. Validar como será usado | Fora da amostra e **no tempo**; nunca validação aleatória com drift | `forecast.backtest`, `classifier.dividir` |
| 6. Quantificar incerteza | Intervalos e calibração, conferidos na prática | cobertura calibrada, isotônica |
| 7. Interpretar | Importância por permutação, comparação com modelo simples | notebook `03` |
| 8. Avaliar equidade | Desempenho e calibração por grupo; efeito do ponto de corte | notebook `03` |
| 9. Documentar | Model Card com usos proibidos e plano de monitoramento | `MODEL_CARD.md` |
| 10. Testar o código | Testes que checam propriedades (ex.: suavização erra menos; sem vazamento temporal) | `tests/test_ds.py` |

## Para ir além

- Prior espacial (modelo BYM) para o risco municipal, usando a vizinhança entre municípios.
- Comparar a previsão de 2024 com o SIM consolidado quando for publicado.
- Servir o classificador numa API com monitoramento de drift.
- Atualizar os dados (exige o pipeline da branch `data-engineer`): `jb run`, `jb snapshot`, `jb ds-dataset`.

## Perguntas de entrevista que este projeto prepara

| Pergunta | Resposta que mostra maturidade |
|---|---|
| "Por que não usar um modelo mais complexo na previsão?" | Com 9 anos por UF, o backtest mostrou que a complexidade não compensa; o ganho veio de calibrar a incerteza. |
| "AUC 0,68 é bom?" | É um sinal moderado, útil para desenhar protocolos de seguimento e inútil para decidir sobre indivíduos. |
| "Seu modelo é justo?" | Calibrado na maioria dos grupos, mas subestima o Norte; e um corte único selecionaria menos homens, que morrem mais. |
| "Como saberia que o modelo envelheceu?" | Monitorando calibração e AUC a cada ano; há drift claro na prevalência do alvo. |
