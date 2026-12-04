-- Pergunta: como a mortalidade por suicídio evoluiu no Brasil?
-- Técnicas: agregação, função de janela LAG (variação ano a ano), FIRST_VALUE (base fixa).
-- Fonte: gold_suicidio_regiao_ano (taxa bruta por 100 mil hab.)

WITH brasil AS (
    SELECT ano, obitos, populacao, taxa_100k
    FROM gold_suicidio_regiao_ano
    WHERE regiao = 'Brasil'
)
SELECT
    ano,
    obitos,
    taxa_100k,
    -- variação em relação ao ano anterior
    ROUND(100 * (taxa_100k / LAG(taxa_100k) OVER (ORDER BY ano) - 1), 1) AS var_anual_pct,
    -- índice: primeiro ano da série = 100
    ROUND(100 * taxa_100k / FIRST_VALUE(taxa_100k) OVER (ORDER BY ano), 1) AS indice_base_100,
    -- média móvel de 3 anos suaviza oscilações de um ano
    ROUND(AVG(taxa_100k) OVER (ORDER BY ano ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS media_movel_3a
FROM brasil
ORDER BY ano;
