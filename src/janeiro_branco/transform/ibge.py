"""Bronze -> Silver: séries populacionais e indicadores socioeconômicos do IBGE."""

from __future__ import annotations

import pandas as pd

from janeiro_branco import reference


def build_population_series(bronze: pd.DataFrame, years, key: str = "cod_uf") -> pd.DataFrame:
    """Gera população anual por localidade (UF ou município) para todos os ``years``.

    Regras:
    - Censo tem prioridade sobre estimativa no mesmo ano.
    - Anos sem dado (ex.: 2007, 2023) são interpolados linearmente entre os
      vizinhos; nas pontas, usa-se o valor conhecido mais próximo.
    """
    df = bronze.rename(columns={"cod_localidade": key}).copy()
    df["prioridade"] = (df["fonte"] == "censo").astype(int)
    df = df.sort_values("prioridade").drop_duplicates([key, "ano"], keep="last")

    years = sorted(set(years))
    frames = []
    for cod, g in df.groupby(key):
        s = g.set_index("ano")["populacao"].astype(float)
        full_idx = sorted(set(s.index) | set(years))
        s = s.reindex(full_idx)
        fonte = g.set_index("ano")["fonte"].reindex(full_idx).fillna("interpolada")
        s = s.interpolate(method="index", limit_area="inside").ffill().bfill()
        frames.append(
            pd.DataFrame({key: cod, "ano": full_idx, "populacao": s.round().astype("int64").values, "fonte": fonte.values})
        )
    out = pd.concat(frames, ignore_index=True)
    return out[out["ano"].isin(years)].reset_index(drop=True)


def build_age_structure(bronze: pd.DataFrame, years) -> pd.DataFrame:
    """Proporção da população em cada faixa etária do projeto, por UF/Brasil e ano.

    Os grupos quinquenais da projeção são reagrupados nas FAIXAS_ETARIAS do
    projeto. Guardamos a PROPORÇÃO (não o número absoluto): a gold a multiplica
    pela população total da série oficial, mantendo taxas brutas e padronizadas
    sobre o mesmo denominador.
    """
    df = bronze[bronze["ano"].isin(set(years))].copy()
    faixa = pd.Series(pd.NA, index=df.index, dtype="string")
    for lo, hi, label in reference.FAIXAS_ETARIAS:
        faixa = faixa.mask((df["idade_min"] >= lo) & (df["idade_max"] <= hi), label)
    df["faixa_etaria"] = faixa
    if df["faixa_etaria"].isna().any():
        raise ValueError("grupo de idade da projeção não cabe em nenhuma faixa do projeto")

    g = df.groupby(["cod_localidade", "ano", "faixa_etaria"], as_index=False)["populacao"].sum()
    g["proporcao"] = g["populacao"] / g.groupby(["cod_localidade", "ano"])["populacao"].transform("sum")
    g["cod_localidade"] = g["cod_localidade"].replace({"1": "BR"})
    return g.rename(columns={"cod_localidade": "cod_uf", "populacao": "populacao_projetada"})


def build_socioeconomic(bronze: pd.DataFrame) -> pd.DataFrame:
    """Formato largo: (cod_uf, ano, renda_domiciliar_pc, gini)."""
    wide = bronze.pivot_table(index=["cod_uf", "ano"], columns="indicador", values="valor").reset_index()
    wide.columns.name = None
    return wide
