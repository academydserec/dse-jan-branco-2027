"""Extração de dados do IBGE via API SIDRA: população, estrutura etária e renda."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import pandas as pd
import requests

from janeiro_branco import config

log = logging.getLogger(__name__)

# Códigos SIDRA (classificação 287) dos grupos quinquenais de idade
IDADE_QUINQUENAL = {
    "93070": (0, 4), "93084": (5, 9), "93085": (10, 14), "93086": (15, 19),
    "93087": (20, 24), "93088": (25, 29), "93089": (30, 34), "93090": (35, 39),
    "93091": (40, 44), "93092": (45, 49), "93093": (50, 54), "93094": (55, 59),
    "93095": (60, 64), "93096": (65, 69), "93097": (70, 74), "93098": (75, 79),
    "113623": (80, 200),
}


def fetch_sidra(query: str, timeout: int = 180, retries: int = 3) -> pd.DataFrame:
    """Chama a API SIDRA e devolve um DataFrame (sem a linha de cabeçalho descritivo)."""
    url = config.SIDRA_API + query
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            rows = resp.json()
            return pd.DataFrame(rows[1:])
        except (requests.RequestException, ValueError) as err:
            status = getattr(getattr(err, "response", None), "status_code", None)
            if attempt == retries or (status is not None and 400 <= status < 500):
                raise  # 4xx (ex.: limite de valores) não melhora tentando de novo
            log.warning("SIDRA falhou (%d/%d): %s", attempt, retries, err)
            time.sleep(5 * attempt)
    raise AssertionError("inalcançável")


def parse_population(df: pd.DataFrame, fonte: str) -> pd.DataFrame:
    """Normaliza a resposta SIDRA em (cod_localidade, ano, populacao, fonte)."""
    out = pd.DataFrame(
        {
            "cod_localidade": df["D1C"].astype(str),
            "ano": df["D3C"].astype(int),
            "populacao": pd.to_numeric(df["V"], errors="coerce"),
            "fonte": fonte,
        }
    )
    return out.dropna(subset=["populacao"]).astype({"populacao": "int64"})


def _save(df: pd.DataFrame, paths: config.Paths, name: str) -> Path:
    out = paths.bronze / "ibge" / f"{name}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    log.info("IBGE %s: %d linhas", name, len(df))
    return out


def fetch_estimates(nivel: str) -> pd.DataFrame:
    """Estimativas anuais; em nível municipal, em blocos que respeitam o limite da API."""
    if nivel == "n3":
        return parse_population(fetch_sidra(config.SIDRA_POP_ESTIMATES.format(nivel=nivel, periodos="all")),
                                "estimativa")
    # Descobre os anos disponíveis pela consulta (barata) em nível de UF
    anos = sorted(parse_population(
        fetch_sidra(config.SIDRA_POP_ESTIMATES.format(nivel="n3", periodos="all")), "estimativa")["ano"].unique())
    bloco = max(1, config.SIDRA_MAX_VALUES // 6000)  # ~5.570 municípios por ano, com folga
    partes = []
    for i in range(0, len(anos), bloco):
        periodos = ",".join(str(a) for a in anos[i:i + bloco])
        partes.append(parse_population(
            fetch_sidra(config.SIDRA_POP_ESTIMATES.format(nivel=nivel, periodos=periodos)), "estimativa"))
    return pd.concat(partes, ignore_index=True)


def extract_population(paths: config.Paths, nivel: str = "n3") -> Path:
    """Estimativas + censos 2010/2022. nivel n3 = UF, n6 = município."""
    estimativas = fetch_estimates(nivel)
    parts = [
        estimativas,
        parse_population(fetch_sidra(config.SIDRA_POP_CENSUS_2010.format(nivel=nivel)), "censo"),
        parse_population(fetch_sidra(config.SIDRA_POP_CENSUS_2022.format(nivel=nivel)), "censo"),
    ]
    name = "populacao_uf" if nivel == "n3" else "populacao_municipio"
    return _save(pd.concat(parts, ignore_index=True), paths, name)


def parse_age_projection(df: pd.DataFrame) -> pd.DataFrame:
    """Resposta /f/a da tabela 7358 -> (cod_localidade, ano, idade_min, idade_max, populacao)."""
    # D3 = período da revisão (2018); D5 = idade; D6 = ano projetado (nome = "AAAA")
    faixa = df["D5C"].astype(str).map(IDADE_QUINQUENAL)
    return pd.DataFrame(
        {
            "cod_localidade": df["D1C"].astype(str),
            "ano": df["D6N"].astype(int),
            "idade_min": faixa.str[0].astype(int),
            "idade_max": faixa.str[1].astype(int),
            "populacao": pd.to_numeric(df["V"], errors="coerce"),
        }
    ).dropna(subset=["populacao"])


def extract_age_structure(paths: config.Paths) -> Path:
    """Projeção por idade (UF e Brasil) para padronização de taxas."""
    idades = ",".join(IDADE_QUINQUENAL)
    uf = parse_age_projection(fetch_sidra(config.SIDRA_POP_AGE_PROJECTION.format(nivel="n3", idades=idades)))
    br = parse_age_projection(fetch_sidra(config.SIDRA_POP_AGE_PROJECTION.format(nivel="n1", idades=idades)))
    return _save(pd.concat([uf, br], ignore_index=True), paths, "populacao_idade")


def extract_socioeconomic(paths: config.Paths) -> Path:
    """Rendimento domiciliar per capita e Gini (PNAD Contínua anual) por UF."""
    def parse(df: pd.DataFrame, nome: str) -> pd.DataFrame:
        return pd.DataFrame({
            "cod_uf": df["D1C"].astype(str), "ano": df["D3C"].astype(int),
            "indicador": nome, "valor": pd.to_numeric(df["V"], errors="coerce"),
        }).dropna(subset=["valor"])

    df = pd.concat([
        parse(fetch_sidra(config.SIDRA_RENDA_PC), "renda_domiciliar_pc"),
        parse(fetch_sidra(config.SIDRA_GINI), "gini"),
    ], ignore_index=True)
    return _save(df, paths, "socioeconomico_uf")


LOCALIDADES_MUNICIPIOS = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"


def extract_municipalities(paths: config.Paths) -> Path:
    """Nomes dos municípios (API de localidades). Código de 6 dígitos = padrão DATASUS."""
    resp = requests.get(LOCALIDADES_MUNICIPIOS, timeout=180)
    resp.raise_for_status()
    df = pd.DataFrame(
        [{"cod_mun7": str(m["id"]), "nome_municipio": m["nome"]} for m in resp.json()]
    )
    return _save(df, paths, "municipios")
