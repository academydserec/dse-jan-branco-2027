import pandas as pd
import pytest

from janeiro_branco import config
from janeiro_branco.extract.sources import REGISTRY
from janeiro_branco.pipeline import parse_partition, parse_sources, plan_extract_jobs


@pytest.mark.parametrize(
    "fonte, uf, year, month, fname, part",
    [
        ("sim", "ac", 2022, None, "DOAC2022.dbc", "ano=2022/uf=AC.parquet"),
        ("sinan", None, 2023, None, "VIOLBR23.dbc", "ano=2023/uf=BR.parquet"),
        ("sih", "SP", 2023, 1, "RDSP2301.dbc", "ano=2023/mes=01/uf=SP.parquet"),
        ("raas", "RJ", 2019, 12, "PSRJ1912.dbc", "ano=2019/mes=12/uf=RJ.parquet"),
        ("cnes_st", "AC", 2024, 1, "STAC2401.dbc", "ano=2024/mes=01/uf=AC.parquet"),
        ("cnes_lt", "AC", 2024, 1, "LTAC2401.dbc", "ano=2024/mes=01/uf=AC.parquet"),
    ],
)
def test_filenames_and_partitions(fonte, uf, year, month, fname, part):
    src = REGISTRY[fonte]
    assert src.filename(uf, year, month) == fname
    assert src.partition(uf, year, month) == part
    assert parse_partition(part) == (year, month, part[-10:-8])


def test_monthly_source_requires_month():
    with pytest.raises(ValueError):
        REGISTRY["sih"].filename("AC", 2023)


def test_sinan_tries_finais_then_prelim():
    assert REGISTRY["sinan"].dirs[0].endswith("FINAIS")
    assert REGISTRY["sinan"].dirs[1].endswith("PRELIM")


def test_plan_extract_jobs_counts():
    run = config.RunConfig(years=(2022, 2023), monthly_years=(2023,), ufs=("AC", "RR"),
                           sources=("sim", "sinan", "sih", "cnes"))
    jobs = plan_extract_jobs(run)
    by = pd.Series([j[0] for j in jobs]).value_counts().to_dict()
    assert by == {"sim": 4, "sinan": 2, "sih": 24, "cnes_st": 2, "cnes_lt": 2}


def test_parse_sources_rejects_unknown():
    with pytest.raises(SystemExit):
        parse_sources("sim,foo")
