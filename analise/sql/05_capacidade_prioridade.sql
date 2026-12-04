-- Pergunta: onde a rede (CAPS) é menor justamente onde a mortalidade é maior?
-- Técnicas: medianas com PERCENTILE_CONT, classificação em quadrantes com CASE.

WITH ultimo AS (
    SELECT MAX(ano) AS ano FROM gold_suicidio_padronizada_uf_ano
),
base AS (
    SELECT c.sigla_uf, c.regiao, c.caps_100k, c.leitos_sus_100k, p.taxa_padronizada_100k
    FROM gold_capacidade_uf c
    JOIN gold_suicidio_padronizada_uf_ano p ON p.cod_uf = c.cod_uf
    JOIN ultimo u ON p.ano = u.ano
    WHERE c.competencia = (SELECT MAX(competencia) FROM gold_capacidade_uf)
),
medianas AS (
    SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY caps_100k)            AS med_caps,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY taxa_padronizada_100k) AS med_taxa
    FROM base
)
SELECT b.*,
       CASE
           WHEN taxa_padronizada_100k >= med_taxa AND caps_100k <  med_caps THEN '1. Prioridade: taxa alta, rede pequena'
           WHEN taxa_padronizada_100k >= med_taxa AND caps_100k >= med_caps THEN '2. Taxa alta, rede maior'
           WHEN taxa_padronizada_100k <  med_taxa AND caps_100k <  med_caps THEN '3. Taxa baixa, rede pequena'
           ELSE '4. Taxa baixa, rede maior'
       END AS quadrante
FROM base b CROSS JOIN medianas
ORDER BY quadrante, taxa_padronizada_100k DESC;
