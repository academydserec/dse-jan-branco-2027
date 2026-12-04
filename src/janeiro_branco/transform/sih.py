"""Bronze -> Silver: internações por transtornos mentais (SIH/SUS, CID-10 cap. F)."""

from __future__ import annotations

import pandas as pd

from janeiro_branco import reference
from janeiro_branco.transform import common

ESPEC_PSIQUIATRIA = "05"


def grupo_cid_f(cid: pd.Series) -> pd.Series:
    return common.label_ranges(common.text(cid).str.upper().str[:3], reference.GRUPOS_CID_F, default="Outros")


def decode_idade_sih(cod_idade: pd.Series, idade: pd.Series) -> pd.Series:
    """COD_IDADE: 2 dias, 3 meses, 4 anos, 5 centenas (100 + IDADE)."""
    cod = common.text(cod_idade)
    val = pd.to_numeric(common.text(idade), errors="coerce").astype("Int64")
    anos = pd.Series(pd.NA, index=cod.index, dtype="Int64")
    anos = anos.mask(cod.isin(["1", "2", "3"]), 0)
    anos = anos.mask(cod == "4", val)
    anos = anos.mask(cod == "5", val + 100)
    return anos.where(anos.between(0, 130))


def transform_sih(bronze: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por AIH com diagnóstico principal no capítulo F."""
    diag = common.text(bronze["DIAG_PRINC"]).str.upper()
    df = bronze.loc[diag.str.startswith("F").fillna(False).astype(bool)].copy()
    diag = diag.loc[df.index]
    idade = decode_idade_sih(df["COD_IDADE"], df["IDADE"])

    return pd.DataFrame(
        {
            "ano": pd.to_numeric(common.text(df["ANO_CMPT"]), errors="coerce").astype("Int64"),
            "mes": pd.to_numeric(common.text(df["MES_CMPT"]), errors="coerce").astype("Int64"),
            "data_internacao": common.parse_date(df["DT_INTER"]),
            "cnes": common.text(df["CNES"]),
            "cod_mun_res": common.text(df["MUNIC_RES"]),
            "cod_uf_res": common.uf_from_municipio(df["MUNIC_RES"]),
            "cod_uf_atend": common.uf_from_municipio(df["MUNIC_MOV"]),
            "cid10": diag,
            "grupo_cid": grupo_cid_f(diag),
            "leito_psiquiatrico": common.text(df["ESPEC"]).eq(ESPEC_PSIQUIATRIA).fillna(False).astype(bool),
            "carater": common.map_codes(df["CAR_INT"], reference.SIH_CARATER, default="Outros"),
            "idade": idade,
            "faixa_etaria": common.faixa_etaria(idade),
            "sexo": common.map_codes(df["SEXO"], reference.SIH_SEXO),
            "raca_cor": common.map_codes(df["RACA_COR"].str.lstrip("0"), reference.RACACOR),
            "dias_permanencia": pd.to_numeric(common.text(df["DIAS_PERM"]), errors="coerce").astype("Int64"),
            "valor_total": pd.to_numeric(common.text(df["VAL_TOT"]), errors="coerce"),
            "obito": common.text(df["MORTE"]).eq("1").fillna(False).astype(bool),
        }
    ).reset_index(drop=True)
