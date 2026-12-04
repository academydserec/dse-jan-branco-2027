"""Bronze -> Silver: rede de CAPS a partir do CNES Estabelecimentos."""

from __future__ import annotations

import pandas as pd

from janeiro_branco import config, reference


def transform_caps(bronze: pd.DataFrame) -> pd.DataFrame:
    """Mantém apenas estabelecimentos do tipo CAPS (TP_UNID = 70), um por CNES."""
    tp = bronze["TP_UNID"].astype("string").str.strip()
    df = bronze.loc[tp == config.CNES_TP_UNID_CAPS].copy()

    cod_mun = df["CODUFMUN"].astype("string").str.strip()
    silver = pd.DataFrame(
        {
            "cnes": df["CNES"].astype("string").str.strip(),
            "cod_mun": cod_mun,
            "cod_uf": cod_mun.str[:2],
            "competencia": df["COMPETEN"].astype("string").str.strip()
            if "COMPETEN" in df
            else df.get("_competencia"),
            "vinculo_sus": df["VINC_SUS"].astype("string").str.strip().eq("1")
            if "VINC_SUS" in df
            else pd.NA,
        }
    )
    silver = silver[silver["cod_uf"].isin(list(reference.UFS))]
    return silver.drop_duplicates(subset=["cnes", "competencia"]).reset_index(drop=True)


def transform_leitos(bronze: pd.DataFrame) -> pd.DataFrame:
    """Leitos de saúde mental (CODLEITO 47/73/87) por estabelecimento."""
    cod = bronze["CODLEITO"].astype("string").str.strip()
    df = bronze.loc[cod.isin(list(config.CNES_LEITOS_SAUDE_MENTAL)).fillna(False).astype(bool)].copy()
    cod_mun = df["CODUFMUN"].astype("string").str.strip()
    num = lambda c: pd.to_numeric(df[c].astype("string").str.strip(), errors="coerce").fillna(0).astype("int64")  # noqa: E731
    silver = pd.DataFrame(
        {
            "cnes": df["CNES"].astype("string").str.strip(),
            "cod_mun": cod_mun,
            "cod_uf": cod_mun.str[:2],
            "competencia": df["COMPETEN"].astype("string").str.strip(),
            "cod_leito": df["CODLEITO"].astype("string").str.strip(),
            "tipo_leito": df["CODLEITO"].astype("string").str.strip().map(config.CNES_LEITOS_SAUDE_MENTAL),
            "qt_existente": num("QT_EXIST"),
            "qt_sus": num("QT_SUS"),
        }
    )
    return silver[silver["cod_uf"].isin(list(reference.UFS))].reset_index(drop=True)
