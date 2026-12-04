# Atalhos (Linux/macOS/WSL). No Windows, use os comandos `jb ...` diretamente.
.PHONY: install test lint sample full quality docs clean dagster snapshot relatorio dashboard notebooks

install:
	pip install -e ".[dev,dagster,analise]"

test:
	pytest

lint:
	ruff check src tests analise

sample:  ## recorte rápido (~5 min): 2 UFs, todas as fontes
	jb run --years 2019-2023 --monthly-years 2023 --ufs AC,RR --municipal

full:  ## Brasil inteiro (horas; ~10 GB em data/)
	jb run --years 2010-2023 --monthly-years 2018-2023 --municipal --workers 8

quality:
	jb quality

docs:
	jb docs

clean:
	rm -rf data/silver data/gold data/*.duckdb

dagster:  ## UI em http://localhost:3000
	DAGSTER_HOME=$(CURDIR)/dagster_home dagster dev

# --- análise (analise/) ---
snapshot:  ## publica a gold em analise/dados
	jb snapshot

relatorio:  ## figuras e números do relatório
	jb relatorio

dashboard:  ## http://localhost:8501
	jb dashboard

notebooks:  ## reexecuta os notebooks com os dados atuais
	python -m nbconvert --to notebook --execute --inplace analise/notebooks/*.ipynb
