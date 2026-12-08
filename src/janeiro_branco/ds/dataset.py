"""Dataset de modelagem: notificações de violência autoprovocada (SINAN) prontas para ML.

Gerado a partir da BRONZE do pipeline (``jb ds-dataset``) e versionado em
``ciencia/dados/reincidencia.parquet`` para que o projeto rode sem o pipeline.

Privacidade: o SINAN publicado pelo DATASUS já é desidentificado. Ainda assim o
dataset guarda apenas categorias amplas — região/UF, faixa etária, sexo, raça/cor,
escolaridade agrupada — e **nenhum** município, data ou idade exata, para reduzir o
risco de reidentificação por combinação de atributos.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from janeiro_branco import config, reference
from janeiro_branco.transform import common
from janeiro_branco.transform import sinan as t_sinan

log = logging.getLogger(__name__)

DESTINO = config.PROJECT_ROOT / "ciencia" / "dados"
ARQUIVO = "reincidencia.parquet"

# CS_ESCOL_N (SINAN) agrupado
ESCOLARIDADE = {
    "00": "Sem escolaridade", "01": "Fundamental incompleto", "02": "Fundamental incompleto",
    "03": "Fundamental incompleto", "04": "Fundamental completo", "05": "Médio incompleto",
    "06": "Médio completo", "07": "Superior incompleto", "08": "Superior completo",
    "10": "Não se aplica",
}

ALVO = "reincidente"
CATEGORICAS = ["regiao", "sigla_uf", "faixa_etaria", "sexo", "raca_cor", "escolaridade",
               "local_ocorrencia", "meio_principal", "transtorno_mental", "deficiencia"]
BINARIAS = ["meio_enven", "meio_corte", "meio_enfor", "meio_forca", "meio_objeto", "meio_fogo",
            "meio_quente", "meio_outros", "notificada_fora_da_uf"]
FEATURES = CATEGORICAS + BINARIAS + ["ano", "n_meios"]


def _transtorno(deficiencia: pd.Series, transtorno: pd.Series) -> pd.Series:
    """TRAN_MENT só é perguntado se DEF_TRANS = 1 (8 = não se aplica)."""
    d, t = common.text(deficiencia), common.text(transtorno)
    out = pd.Series("Ignorado", index=d.index, dtype="string")
    out = out.mask(d.eq("2").fillna(False) | t.isin(["2", "8"]).fillna(False), "Não")
    return out.mask(t.eq("1").fillna(False), "Sim")


def montar(bronze: pd.DataFrame) -> pd.DataFrame:
    """Bronze SINAN/VIOL de um ano -> linhas de modelagem (apenas lesão autoprovocada)."""
    mask = common.text(bronze["LES_AUTOP"]).eq("1").fillna(False).astype(bool)
    extra = bronze.loc[mask].reset_index(drop=True)
    base = t_sinan.transform_sinan(bronze)  # aplica o mesmo filtro, mesma ordem
    assert len(base) == len(extra)

    uf = base["cod_uf_res"].map({k: v[0] for k, v in reference.UFS.items()})
    regiao = base["cod_uf_res"].map({k: v[2] for k, v in reference.UFS.items()})
    meios = [c for c in base.columns if c.startswith("meio_") and c != "meio_principal"]

    df = pd.DataFrame({
        "ano": base["ano"].astype("Int64"),
        "regiao": regiao.fillna("Ignorado"),
        "sigla_uf": uf.fillna("Ignorado"),
        "faixa_etaria": base["faixa_etaria"],
        "sexo": base["sexo"],
        "raca_cor": base["raca_cor"],
        "escolaridade": common.map_codes(extra["CS_ESCOL_N"], ESCOLARIDADE),
        "local_ocorrencia": base["local_ocorrencia"],
        "meio_principal": base["meio_principal"],
        "transtorno_mental": _transtorno(extra["DEF_TRANS"], extra["TRAN_MENT"]),
        "deficiencia": common.map_codes(extra["DEF_TRANS"], {"1": "Sim", "2": "Não"}),
        **{m: base[m] for m in meios},
        "n_meios": base[meios].sum(axis=1).astype("int8"),
        "notificada_fora_da_uf": (base["cod_uf_notif"] != base["cod_uf_res"]).fillna(False),
        ALVO: base["reincidente"],
    })
    return df


def exportar(paths: config.Paths | None = None, destino: Path = DESTINO) -> dict:
    """Lê todos os anos da bronze do SINAN e grava o dataset + metadados."""
    paths = paths or config.Paths()
    arquivos = sorted((paths.bronze / "sinan").rglob("*.parquet"))
    if not arquivos:
        raise FileNotFoundError("bronze do SINAN não encontrada: rode `jb extract --sources sinan` antes")
    partes = [montar(pd.read_parquet(f)) for f in arquivos]
    df = pd.concat(partes, ignore_index=True)
    total = len(df)
    df = df[df[ALVO].notna()].reset_index(drop=True)  # alvo informado
    for c in CATEGORICAS:
        df[c] = df[c].astype("category")
    df[ALVO] = df[ALVO].astype(bool)

    destino.mkdir(parents=True, exist_ok=True)
    df.to_parquet(destino / ARQUIVO, index=False, compression="zstd")
    meta = {
        "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "fonte": "SINAN/VIOL (DATASUS), lesão autoprovocada = 1",
        "anos": [int(df["ano"].min()), int(df["ano"].max())],
        "notificacoes_total": total,
        "linhas_com_alvo": len(df),
        "prevalencia_alvo": round(float(df[ALVO].mean()), 4),
        "alvo": "reincidente: a notificação informa episódio anterior de violência autoprovocada (OUT_VEZES = 1)",
        "features": FEATURES,
    }
    (destino / "_dataset.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("dataset de modelagem: %d linhas", len(df))
    return meta


def carregar(destino: Path = DESTINO) -> pd.DataFrame:
    path = destino / ARQUIVO
    if not path.exists():
        raise FileNotFoundError(f"{path} não existe. Gere com `jb ds-dataset` (veja o README).")
    return pd.read_parquet(path)
