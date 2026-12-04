-- Pergunta: quais municípios médios/grandes têm taxa alta e nenhum CAPS?
-- Técnicas: filtro de estabilidade (população mínima + média de 3 anos),
--           QUALIFY para pegar só o último ano de cada município.
-- Por que filtrar: em municípios pequenos, 1 óbito a mais muda a taxa em dezenas
-- de pontos; o ranking viraria uma lista de acasos.

SELECT nome_municipio, sigla_uf, regiao, ano, populacao,
       taxa_media_movel_3a_100k, n_caps
FROM gold_suicidio_municipio_ano
WHERE populacao >= 50000
QUALIFY ano = MAX(ano) OVER ()
ORDER BY (n_caps = 0) DESC, taxa_media_movel_3a_100k DESC
LIMIT 25;
