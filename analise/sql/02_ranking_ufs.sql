-- Pergunta: quais UFs têm as maiores taxas — e quem mais piorou?
-- Técnicas: taxa PADRONIZADA por idade (compara UFs com pirâmides diferentes),
--           RANK() em dois anos, self-join para mudança de posição.

WITH limites AS (
    SELECT MIN(ano) AS ano_ini, MAX(ano) AS ano_fim FROM gold_suicidio_padronizada_uf_ano
),
ranking AS (
    SELECT sigla_uf, regiao, ano, taxa_padronizada_100k,
           RANK() OVER (PARTITION BY ano ORDER BY taxa_padronizada_100k DESC) AS posicao
    FROM gold_suicidio_padronizada_uf_ano
)
SELECT f.sigla_uf, f.regiao,
       i.taxa_padronizada_100k AS taxa_inicio,
       f.taxa_padronizada_100k AS taxa_fim,
       ROUND(100 * (f.taxa_padronizada_100k / i.taxa_padronizada_100k - 1), 1) AS variacao_pct,
       i.posicao AS posicao_inicio,
       f.posicao AS posicao_fim,
       i.posicao - f.posicao AS subiu_posicoes
FROM ranking f
JOIN ranking i ON i.sigla_uf = f.sigla_uf
JOIN limites l ON f.ano = l.ano_fim AND i.ano = l.ano_ini
ORDER BY f.posicao;
