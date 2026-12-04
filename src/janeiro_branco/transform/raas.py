"""Bronze -> Silver: atendimentos psicossociais em CAPS (RAAS, SIA/SUS)."""

from __future__ import annotations

import hashlib

import pandas as pd

from janeiro_branco import reference
from janeiro_branco.transform import common
from janeiro_branco.transform.sih import grupo_cid_f

RAAS_SEXO = {"M": "Masculino", "F": "Feminino"}


def pseudonimizar(s: pd.Series) -> pd.Series:
    """Hash irreversível do CNS do paciente.

    O campo já vem criptografado pelo DATASUS; ainda assim, a silver não guarda o
    valor original — só um hash usado para contar pacientes distintos.
    """
    return common.text(s).map(
        lambda v: hashlib.sha256(v.encode()).hexdigest()[:16] if isinstance(v, str) and v else pd.NA
    ).astype("string")


def transform_raas(bronze: pd.DataFrame) -> pd.DataFrame:
    dt = common.text(bronze["DT_ATEND"])  # AAAAMM
    idade = pd.to_numeric(common.text(bronze["IDADEPAC"]), errors="coerce").astype("Int64")
    idade = idade.where(idade.between(0, 130))
    return pd.DataFrame(
        {
            "ano": pd.to_numeric(dt.str[:4], errors="coerce").astype("Int64"),
            "mes": pd.to_numeric(dt.str[4:6], errors="coerce").astype("Int64"),
            "cnes": common.text(bronze["CNES_EXEC"]),
            "cod_mun_caps": common.text(bronze["UFMUN"]),
            "cod_uf_caps": common.uf_from_municipio(bronze["UFMUN"]),
            "cod_mun_res": common.text(bronze["MUNPAC"]),
            "cod_uf_res": common.uf_from_municipio(bronze["MUNPAC"]),
            "paciente_id": pseudonimizar(bronze["CNS_PAC"]),
            "idade": idade,
            "faixa_etaria": common.faixa_etaria(idade),
            "sexo": common.map_codes(bronze["SEXOPAC"], RAAS_SEXO),
            "raca_cor": common.map_codes(common.text(bronze["RACACOR"]).str.lstrip("0"), reference.RACACOR),
            "cid10": common.text(bronze["CIDPRI"]).str.upper(),
            "grupo_cid": grupo_cid_f(bronze["CIDPRI"]),
            "procedimento": common.text(bronze["PA_PROC_ID"]),
            "atendimentos": pd.to_numeric(common.text(bronze["QTDATE"]), errors="coerce").fillna(0).astype("int64"),
            "situacao_rua": common.text(bronze["SIT_RUA"]).eq("S").fillna(False).astype(bool),
        }
    )
