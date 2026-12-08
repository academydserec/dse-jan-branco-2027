# Model Card — propensão à repetição da violência autoprovocada

> **CVV — ligue 188** (24h, gratuito) · cvv.org.br

## Visão geral

| | |
|---|---|
| **Tarefa** | classificação binária: a notificação registra episódio anterior de violência autoprovocada? |
| **Modelo** | HistGradientBoostingClassifier (scikit-learn) + calibração isotônica |
| **Alternativa** | regressão logística, com desempenho quase igual e mais explicável |
| **Dados** | SINAN/VIOL 2015–2023, 702 mil notificações com o alvo informado |
| **Divisão** | treino 2015–2021 · calibração 2022 · teste 2023 (temporal) |
| **Artefatos** | `modelos/reincidencia_boosting.joblib`, `modelos/metricas.json`, `modelos/equidade.csv` |

## Uso pretendido

- **Sim:** entender quais perfis concentram repetição; dimensionar e desenhar protocolos de
  seguimento pós-notificação; estudo e portfólio de ciência de dados.
- **Não:** decidir sobre o cuidado de uma pessoa; negar, adiar ou despriorizar atendimento;
  triagem automática; qualquer uso por seguradoras, empregadores ou escolas.

**Toda pessoa com notificação de autolesão deve receber seguimento.** Um modelo com AUC 0,68
não pode, em nenhuma hipótese, ser usado para dizer que alguém "não precisa".

## Desempenho no ano de teste (2023)

| Métrica | Baseline | Regressão logística | Boosting calibrado |
|---|---|---|---|
| ROC AUC | 0,50 | 0,68 | 0,68 |
| Brier (menor = melhor) | 0,250 | 0,221 | 0,220 |
| Erro de calibração | 7,4 p.p. | 1,4 p.p. | 1,2 p.p. |
| Precisão nos 30% de maior risco | — | 76% | 76% |

Prevalência em 2023: 57,6%.

## Variáveis

Região, UF, faixa etária, sexo, raça/cor, escolaridade, local da ocorrência, meios utilizados,
registro de deficiência/transtorno, ano. Sem município, data ou idade exata (minimização).
As mais informativas: registro de deficiência/transtorno, lesão por objeto cortante, faixa etária,
UF e sexo.

## Equidade

- **Calibração** próxima (±2 pontos) para sexo, raça/cor e faixas etárias.
- **Região Norte subestimada em ~5 pontos:** o modelo prevê menos repetição do que se observa.
- **Corte único desigual:** selecionando os 30% de maior probabilidade, entram 39% das mulheres e
  22% dos homens; quase nenhum idoso (60+). Como homens e idosos têm maior mortalidade, um corte
  único ampliaria desigualdades. Use cotas por grupo ou, melhor, não use corte para excluir.

## Limitações e riscos

- **Alvo retrospectivo** (histórico registrado), não desfecho futuro.
- **Preenchimento:** ~22% das notificações não informam o alvo e foram excluídas; o preenchimento
  varia entre UFs e anos, e o modelo aprende parte dessa variação.
- **Drift:** a prevalência subiu de 41% para 58% em 8 anos; recalibrar a cada ano.
- **Associação não é causa:** "registro de transtorno" pode refletir maior contato com serviços.
- **Estigma:** não divulgar rankings de perfis de pessoas como se fossem "de risco".

## Monitoramento recomendado

A cada ano novo de SINAN: AUC, erro de calibração e calibração por grupo; retreinar se a calibração
passar de 3 pontos ou a AUC cair mais de 0,03.
