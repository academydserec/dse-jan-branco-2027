-- Pergunta: o que mudou entre 2018–2019 e 2020–2023, por região?
-- Técnicas: agregação condicional em períodos, comparação de duas fontes.

SELECT regiao,
       ROUND(SUM(obitos) FILTER (WHERE ano IN (2018, 2019)) * 1e5
             / SUM(populacao) FILTER (WHERE ano IN (2018, 2019)), 2) AS taxa_pre,
       ROUND(SUM(obitos) FILTER (WHERE ano BETWEEN 2020 AND 2023) * 1e5
             / SUM(populacao) FILTER (WHERE ano BETWEEN 2020 AND 2023), 2) AS taxa_pos,
       ROUND(100 * (taxa_pos / taxa_pre - 1), 1) AS variacao_pct
FROM gold_suicidio_regiao_ano
GROUP BY regiao
ORDER BY variacao_pct DESC;
