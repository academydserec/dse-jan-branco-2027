"""Bronze -> Silver: óbitos por suicídio (SIM) limpos e enriquecidos."""

from __future__ import annotations

import pandas as pd

from janeiro_branco import config, reference
from janeiro_branco.transform import common


def decode_idade(idade: pd.Series) -> pd.Series:
    """IDADE do SIM (3 dígitos): '462' -> 62; '501' -> 101; '305' (meses) -> 0."""
    return common.decode_idade_unidade(idade, width=3)


faixa_etaria = common.faixa_etaria


def metodo(cid3: pd.Series) -> pd.Series:
    out = pd.Series(pd.NA, index=cid3.index, dtype="string")
    for lo, hi, label in reference.METODO_SUICIDIO:
        out = out.mask(cid3.between(lo, hi).fillna(False).astype(bool), label)
    return out


def is_suicide(causabas: pd.Series) -> pd.Series:
    lo, hi = config.SUICIDE_CID_RANGE
    cid3 = causabas.astype("string").str.strip().str.upper().str[:3]
    return cid3.between(lo, hi).fillna(False)


def _map(series: pd.Series, mapping: dict[str, str]) -> pd.Series:
    return series.astype("string").str.strip().map(mapping).fillna("Ignorado").astype("string")


def transform_sim(bronze: pd.DataFrame) -> pd.DataFrame:
    """Filtra suicídios (X60–X84) e padroniza as colunas analíticas.

    A UF considerada é a de **residência** (CODMUNRES), padrão para taxas
    populacionais. O ano vem da data do óbito (DTOBITO, ddmmaaaa).
    """
    df = bronze.loc[is_suicide(bronze["CAUSABAS"])].copy()

    dt = pd.to_datetime(df["DTOBITO"].astype("string").str.strip(), format="%d%m%Y", errors="coerce")
    cid = df["CAUSABAS"].astype("string").str.strip().str.upper()
    cod_uf = df["CODMUNRES"].astype("string").str.strip().str[:2]
    idade = decode_idade(df["IDADE"])

    silver = pd.DataFrame(
        {
            "data_obito": dt,
            "ano": dt.dt.year.astype("Int64"),
            "mes": dt.dt.month.astype("Int64"),
            "cid10": cid,
            "cid10_3": cid.str[:3],
            "metodo": metodo(cid.str[:3]),
            "cod_mun_res": df["CODMUNRES"].astype("string").str.strip(),
            "cod_uf_res": cod_uf.where(cod_uf.isin(list(reference.UFS))),
            "idade": idade,
            "faixa_etaria": faixa_etaria(idade),
            "sexo": _map(df["SEXO"], reference.SEXO),
            "raca_cor": _map(df["RACACOR"], reference.RACACOR),
            "estado_civil": _map(df["ESTCIV"], reference.ESTCIV) if "ESTCIV" in df else "Ignorado",
            "escolaridade": _map(df["ESC"], reference.ESC) if "ESC" in df else "Ignorado",
            "local_ocorrencia": _map(df["LOCOCOR"], reference.LOCOCOR) if "LOCOCOR" in df else "Ignorado",
        }
    )
    # fallback do ano: ano do arquivo (DOUFAAAA.dbc), caso a data esteja corrompida
    if "_arquivo" in df:
        ano_arq = pd.to_numeric(df["_arquivo"].astype("string").str.extract(r"(\d{4})\.dbc$", expand=False))
        silver["ano"] = silver["ano"].fillna(ano_arq.astype("Int64"))
    return silver.reset_index(drop=True)
