# Saúde mental no Brasil: mortalidade por suicídio, autolesões e a rede de atenção

**Relatório executivo · Janeiro Branco 2027**
Dados: SIM e SINAN 2015–2023, SIH e SIA/RAAS 2023, CNES jan/2024 (DATASUS) e IBGE.

> **Se você ou alguém próximo precisa de apoio: CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.

## Resumo em 5 pontos

1. **A mortalidade por suicídio subiu 50% em oito anos** (5,5 → 8,2 por 100 mil; 17 mil óbitos
   em 2023, cerca de 47 por dia), em todas as regiões.
2. **Adultos jovens e adolescentes puxaram a alta:** +72% entre 20–29 anos e +58% entre 15–19.
   As notificações de autolesão entre 15–19 anos foram multiplicadas por 6,6.
3. **Mulheres notificam, homens morrem:** 34 notificações por óbito entre mulheres e 4 entre
   homens; os homens são 78% dos óbitos.
4. **A rede de CAPS não acompanha o risco:** cobertura e mortalidade não se correlacionam entre
   UFs (r ≈ 0). Sete UFs combinam taxa acima da mediana com rede abaixo dela: DF, MS, AP, AC, RO, PR e GO.
5. **Pós-pandemia:** houve aceleração real em 2021, mas parte do "excesso" de 2022–2023 é efeito
   do Censo 2022 no denominador. Em número de óbitos, a série fica dentro da faixa esperada.

## 1. Uma alta generalizada

![Série por região](relatorio/figuras/fig01_serie_regioes.png)

O Sul tem o nível mais alto (12,4 por 100 mil), mas o Nordeste (+24,7%) e o Norte (+24,3%)
tiveram as maiores altas entre 2018–19 e 2020–23. Comparando UFs pela taxa **padronizada por
idade**, Acre, Rio Grande do Sul e Mato Grosso do Sul lideram; o Acre teve a maior alta da
série (+163% desde 2015).

![Ranking das UFs](relatorio/figuras/fig02_ranking_ufs.png)

## 2. Quem: jovens adultos, homens e mulheres jovens nas notificações

![Taxa por faixa etária](relatorio/figuras/fig03_faixa_etaria.png)

Em 2015 o risco crescia com a idade. Em 2023, os adultos de 20–39 anos passaram a ter as
maiores taxas (≈11 por 100 mil). Nas **notificações de violência autoprovocada** a concentração
é ainda mais jovem: o pico está em 15–19 anos.

![Notificações por faixa etária](relatorio/figuras/fig04_notificacoes_faixa.png)

![Notificações por óbito](relatorio/figuras/fig05_tentativas_por_obito.png)

Entre meninas de 10–14 anos há 133 notificações para cada óbito. Isso indica um grande
contingente de adolescentes em sofrimento que já chega ao sistema de saúde: é uma **janela de
cuidado**. Entre homens com 30 anos ou mais há no máximo 4 notificações por óbito (menos de 1
a partir dos 70), o que sugere que muitos chegam ao óbito sem passar antes pelo sistema.

## 3. Onde priorizar

![Capacidade × mortalidade](relatorio/figuras/fig06_capacidade.png)

O índice de prioridade combina, em percentis entre as UFs, a taxa padronizada de suicídio, a
taxa de notificação, CAPS por 100 mil e leitos SUS de saúde mental por 100 mil. O **Distrito
Federal** lidera: tem a menor cobertura de CAPS do país (0,6 por 100 mil) e a maior carga por
serviço (836 pacientes por CAPS em 2023). DF, TO, MS e RR formam o topo; o DF permanece entre
os cinco primeiros mesmo retirando qualquer um dos componentes.

Em 2023 o SUS registrou **346 mil internações** por transtornos mentais (R$ 311 milhões).
Esquizofrenia e uso de substâncias somam 65% delas.

Entre municípios com 50 mil ou mais habitantes, **São Gabriel da Cachoeira (34 por 100 mil)
e Tabatinga (29)**, no Amazonas, têm as maiores taxas. São municípios com grande população
indígena, e Tabatinga não tem CAPS. Dez municípios desse porte, com 720 mil habitantes, não
têm CAPS próprio.

## 4. Pandemia: o que dá e o que não dá para afirmar

![Observado × tendência](relatorio/figuras/fig07_pandemia.png)

A taxa de 2020 ficou dentro da tendência. A ruptura começou em 2021: os óbitos cresceram 12%,
o maior salto da série. Em 2022 a taxa subiu 11,6%, mas os óbitos subiram 6,2%: a diferença vem
do Censo 2022, que contou menos gente que as estimativas anteriores. Projetando **óbitos** em vez
de taxa, 2020–2023 ficam dentro do intervalo esperado. A alta é real e anterior à pandemia; a
série sozinha não permite atribuí-la à pandemia.

## Recomendações

1. **Focar adolescentes e adultos jovens:** são a faixa de maior crescimento tanto na
   mortalidade quanto nas notificações. Integrar escola, atenção primária e CAPSij.
2. **Usar a notificação como porta de entrada:** cada notificação de autolesão é uma
   oportunidade de seguimento. A reincidência passa de 50% em muitas UFs, e o seguimento
   pós-notificação é o elo mais concreto da prevenção.
3. **Priorizar a expansão da rede** nas UFs do quadrante "taxa alta, rede pequena", começando
   por DF e MS, e validar o diagnóstico com os gestores locais.
4. **Atenção a municípios com população indígena** no Amazonas (São Gabriel da Cachoeira e
   Tabatinga), com estratégias culturalmente adequadas.
5. **Fortalecer a vigilância nas UFs que notificam pouco:** a taxa de notificação acompanha a
   renda da UF (r = 0,71), o que sugere subnotificação onde a vigilância é mais fraca.

## Limitações

- O SIM subnotifica suicídio (parte dos casos é registrada como causa indeterminada).
- O SINAN mede notificação, não incidência; o crescimento inclui melhoria da vigilância.
- Degrau populacional do Censo 2022: as taxas de 2022–2023 ficam infladas em relação aos anos
  anteriores.
- Correlações entre 27 UFs são ecológicas (falam de territórios, não de pessoas) e a análise é
  observacional (não prova causas).
- A rede é uma foto (CNES jan/2024) e a demanda vem de um único ano (2023).

Métodos completos, código e dados: [analise/README.md](README.md) e notebooks em
[analise/notebooks](notebooks/).

---

*Este relatório segue as recomendações da OMS para comunicação responsável sobre suicídio.
Precisa conversar? **CVV — 188**, 24 horas, gratuito.*
