-- Pergunta: quem são as vítimas? Como se distribuem sexo e método ao longo do tempo?
-- Técnicas: PIVOT condicional com FILTER, participação percentual com SUM() OVER.

WITH por_ano_sexo AS (
    SELECT ano,
           SUM(obitos) FILTER (WHERE sexo = 'Masculino') AS homens,
           SUM(obitos) FILTER (WHERE sexo = 'Feminino')  AS mulheres
    FROM gold_suicidio_perfil
    GROUP BY ano
),
metodos AS (
    SELECT metodo, SUM(obitos) AS obitos
    FROM gold_suicidio_perfil
    WHERE ano = (SELECT MAX(ano) FROM gold_suicidio_perfil)
    GROUP BY metodo
)
-- 1) razão homens:mulheres por ano
SELECT 'razao_sexo' AS analise, CAST(ano AS VARCHAR) AS categoria,
       ROUND(homens * 1.0 / mulheres, 2) AS valor
FROM por_ano_sexo
UNION ALL
-- 2) participação de cada método no último ano (%)
SELECT 'metodo_pct', metodo, ROUND(100 * obitos / SUM(obitos) OVER (), 1)
FROM metodos
ORDER BY analise, valor DESC;
