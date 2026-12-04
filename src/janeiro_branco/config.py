"""Configuração central do pipeline: caminhos das camadas e parâmetros das fontes."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Paths:
    """Arquitetura medalhão: bronze (bruto), silver (limpo), gold (indicadores)."""

    root: Path = Path(os.environ.get("JB_DATA_DIR", PROJECT_ROOT / "data"))

    @property
    def bronze(self) -> Path:
        return self.root / "bronze"

    @property
    def silver(self) -> Path:
        return self.root / "silver"

    @property
    def gold(self) -> Path:
        return self.root / "gold"

    @property
    def warehouse(self) -> Path:
        return self.root / "janeiro_branco.duckdb"

    def ensure(self) -> Paths:
        for p in (self.bronze, self.silver, self.gold):
            p.mkdir(parents=True, exist_ok=True)
        return self


# --- DATASUS (FTP público) --------------------------------------------------
# Os diretórios e padrões de nome de arquivo de cada sistema ficam no registro
# de fontes (extract/sources.py).
DATASUS_FTP_HOST = "ftp.datasus.gov.br"

# --- IBGE / SIDRA -----------------------------------------------------------
SIDRA_API = "https://apisidra.ibge.gov.br/values"
# {nivel}: n3 = UF, n6 = município. Formato /f/a = códigos + nomes.
SIDRA_POP_ESTIMATES = "/t/6579/{nivel}/all/v/9324/p/{periodos}/f/c"  # estimativas anuais
# A API SIDRA recusa consultas com mais de 100 mil valores: em nível municipal
# (~5.570 municípios) as estimativas são pedidas em blocos de anos.
SIDRA_MAX_VALUES = 100_000
SIDRA_POP_CENSUS_2010 = "/t/1552/{nivel}/all/v/93/p/2010/c2/0/c1/0/f/c"
SIDRA_POP_CENSUS_2022 = "/t/4709/{nivel}/all/v/93/p/2022/f/c"
# Projeção da população por idade (revisão 2018), usada para a ESTRUTURA etária
# na padronização das taxas. c1933 = ano projetado.
SIDRA_POP_AGE_PROJECTION = "/t/7358/{nivel}/all/v/606/p/2018/c2/6794/c287/{idades}/c1933/all/f/a"
# PNAD Contínua anual: rendimento domiciliar per capita (R$) e índice de Gini
SIDRA_RENDA_PC = "/t/7531/n3/all/v/10824/p/all/c1019/49243/f/c"
SIDRA_GINI = "/t/7435/n3/all/v/10681/p/all/f/c"

# --- Regras de negócio ------------------------------------------------------
# Lesões autoprovocadas intencionalmente (CID-10 X60–X84)
SUICIDE_CID_RANGE = ("X60", "X84")
# CNES: tipo de unidade 70 = Centro de Atenção Psicossocial (CAPS)
CNES_TP_UNID_CAPS = "70"
# CNES leitos (CODLEITO) de saúde mental:
# 47 = Psiquiatria | 73 = Hospital-dia saúde mental | 87 = Saúde mental (hosp. geral)
CNES_LEITOS_SAUDE_MENTAL = {"47": "Psiquiatria", "73": "Hospital-dia saúde mental", "87": "Saúde mental"}

PRE_PANDEMIC_YEARS = (2018, 2019)
POST_PANDEMIC_YEARS = (2020, 2021, 2022, 2023)
# População-padrão para taxas padronizadas por idade: Brasil no ano abaixo
STANDARD_POPULATION_YEAR = 2010

ALL_SOURCES = ("sim", "sinan", "sih", "raas", "cnes", "ibge")


@dataclass(frozen=True)
class RunConfig:
    years: tuple[int, ...] = tuple(range(2010, 2024))
    ufs: tuple[str, ...] = field(default_factory=lambda: ())  # vazio = todas
    # Competência (AAAAMM) do CNES usada para a "foto" da rede (CAPS e leitos)
    cnes_competencia: str = "202401"
    sources: tuple[str, ...] = ALL_SOURCES
    # SIH e RAAS são mensais (27 UFs x 12 meses x ano): recorte próprio
    monthly_years: tuple[int, ...] = (2018, 2019, 2020, 2021, 2022, 2023)
    municipal: bool = False  # população municipal (SIDRA n6) para a gold por município
