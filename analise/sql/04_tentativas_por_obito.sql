-- Pergunta: para cada óbito, quantas tentativas/autolesões são notificadas?
-- O "paradoxo de gênero": mulheres notificam mais tentativas, homens morrem mais.
-- Técnicas: junção de duas fontes (SINAN × SIM) na mesma granularidade, NULLIF.
-- Atenção: notificação depende da vigilância local; a razão é um indicador, não incidência.

WITH tentativas AS (
    SELECT ano, sexo, faixa_etaria, SUM(notificacoes) AS notificacoes
    FROM gold_autoprovocada_perfil
    GROUP BY ALL
),
obitos AS (
    SELECT ano, sexo, faixa_etaria, SUM(obitos) AS obitos
    FROM gold_suicidio_perfil
    GROUP BY ALL
)
SELECT t.sexo, t.faixa_etaria,
       SUM(t.notificacoes) AS notificacoes,
       SUM(o.obitos) AS obitos,
       ROUND(SUM(t.notificacoes) / NULLIF(SUM(o.obitos), 0), 1) AS notificacoes_por_obito
FROM tentativas t
JOIN obitos o USING (ano, sexo, faixa_etaria)
WHERE t.sexo IN ('Masculino', 'Feminino')
  AND t.faixa_etaria <> 'Ignorada'
  AND t.ano = (SELECT MAX(ano) FROM gold_suicidio_perfil)
GROUP BY ALL
ORDER BY t.sexo, t.faixa_etaria;
