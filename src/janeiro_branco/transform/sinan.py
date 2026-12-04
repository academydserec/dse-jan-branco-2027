"""Bronze -> Silver: notificações de violência autoprovocada (SINAN/VIOL).

Inclui tentativas de suicídio e automutilação notificadas pelos serviços de saúde.
A base é nacional: cada arquivo anual traz todas as UFs.
"""

from __future__ import annotations

import pandas as pd

from janeiro_branco import reference
from janeiro_branco.transform import common


def _num_text(s: pd.Series) -> pd.Series:
    """dbfread devolve campos N como número; '4033.0' -> '4033'."""
    return common.text(s).str.replace(r"\.0+$", "", regex=True)


def meio_principal(df: pd.DataFrame) -> pd.Series:
    """Primeiro meio assinalado ('1'), na ordem de prioridade de SINAN_MEIOS."""
    out = pd.Series(pd.NA, index=df.index, dtype="string")
    for col, label in reversed(list(reference.SINAN_MEIOS.items())):
        if col in df:
            out = out.mask(common.text(df[col]).eq("1").fillna(False).astype(bool), label)
    return out.fillna("Ignorado/não informado")


def transform_sinan(bronze: pd.DataFrame) -> pd.DataFrame:
    df = bronze.loc[common.text(bronze["LES_AUTOP"]).eq("1").fillna(False).astype(bool)].copy()
    idade = common.decode_idade_unidade(_num_text(df["NU_IDADE_N"]), width=4)
    dt_notif = common.parse_date(df["DT_NOTIFIC"])
    ano = pd.to_numeric(_num_text(df["NU_ANO"]), errors="coerce").astype("Int64")

    silver = pd.DataFrame(
        {
            "ano": ano.fillna(dt_notif.dt.year.astype("Int64")),
            "data_notificacao": dt_notif,
            "data_ocorrencia": common.parse_date(df["DT_OCOR"]),
            "cod_uf_res": common.text(df["SG_UF"]).where(common.text(df["SG_UF"]).isin(list(reference.UFS))),
            "cod_uf_notif": common.text(df["SG_UF_NOT"]),
            "cod_mun_res": common.text(df["ID_MN_RESI"]),
            "idade": idade,
            "faixa_etaria": common.faixa_etaria(idade),
            "sexo": common.map_codes(df["CS_SEXO"], reference.SINAN_SEXO),
            "raca_cor": common.map_codes(df["CS_RACA"], reference.SINAN_RACA),
            "local_ocorrencia": common.map_codes(df["LOCAL_OCOR"], reference.SINAN_LOCAL),
            "meio_principal": meio_principal(df),
            "reincidente": common.text(df["OUT_VEZES"]).map({"1": True, "2": False}).astype("boolean"),
            "obito_por_violencia": common.text(df["EVOLUCAO"]).eq("3").fillna(False).astype(bool)
            if "EVOLUCAO" in df else False,
        }
    )
    for col in reference.SINAN_MEIOS:
        if col in df:
            silver[f"meio_{col[3:].lower()}"] = common.text(df[col]).eq("1").fillna(False).astype(bool)
    return silver.reset_index(drop=True)
