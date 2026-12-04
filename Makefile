# Atalhos (Linux/macOS/WSL). No Windows, use os comandos `jb ...` diretamente.
.PHONY: install test lint sample full quality docs clean dagster

install:
	pip install -e ".[dev,dagster]"

test:
	pytest

lint:
	ruff check src tests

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
