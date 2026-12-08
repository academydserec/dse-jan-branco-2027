"""Indicadores prontos para consumo: a mesma fonte de números para notebooks,
relatório e dashboard (evita que cada lugar calcule de um jeito).
"""

from __future__ import annotations

import pandas as pd

from janeiro_branco import config
from janeiro_branco.analytics import metrics
from janeiro_branco.analytics.data import carregar, metadados

FAIXAS_ORDEM = ["0-9", "10-14", "15-19", "20-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"]
ANOS_BASE_TENDENCIA = range(2015, 2020)  # referência pré-pandemia para a projeção


# --- panorama --------------------------------------------------------------------

def serie_regioes() -> pd.DataFrame:
    return carregar("gold_suicidio_regiao_ano").sort_values(["regiao", "ano"])


def serie_brasil() -> pd.DataFrame:
    s = serie_regioes()
    return s[s["regiao"] == "Brasil"].reset_index(drop=True)


def anos() -> tuple[int, int]:
    s = serie_brasil()
    return int(s["ano"].min()), int(s["ano"].max())


def ufs_ano(ano: int | None = None) -> pd.DataFrame:
    """Taxa bruta e padronizada por UF, com IC 95% da taxa bruta."""
    df = carregar("gold_suicidio_padronizada_uf_ano")
    pop = carregar("gold_suicidio_uf_ano")[["cod_uf", "ano", "populacao", "nome_uf"]]
    df = df.merge(pop, on=["cod_uf", "ano"])
    if ano is not None:
        df = df[df["ano"] == ano]
    ic = [metrics.ic_poisson(o, p) for o, p in zip(df["obitos"], df["populacao"], strict=True)]
    df["ic_inf"] = [round(a, 2) for a, _ in ic]
    df["ic_sup"] = [round(b, 2) for _, b in ic]
    return df.sort_values("taxa_padronizada_100k", ascending=False).reset_index(drop=True)


def ranking_variacao() -> pd.DataFrame:
    """Taxa padronizada no primeiro e no último ano, por UF."""
    a0, a1 = anos()
    df = carregar("gold_suicidio_padronizada_uf_ano")
    w = df[df["ano"].isin([a0, a1])].pivot_table(index=["sigla_uf", "regiao"], columns="ano",
                                                  values="taxa_padronizada_100k").reset_index()
    w.columns = ["sigla_uf", "regiao", "taxa_inicio", "taxa_fim"]
    w["variacao_pct"] = metrics.variacao_pct(w["taxa_inicio"], w["taxa_fim"]).round(1)
    return w.sort_values("taxa_fim", ascending=False).reset_index(drop=True)


# --- perfil ----------------------------------------------------------------------

def taxa_faixa_etaria(ano: int | None = None) -> pd.DataFrame:
    df = carregar("mart_suicidio_faixa_etaria")
    df = df[df["faixa_etaria"].isin(FAIXAS_ORDEM)]
    if ano is not None:
        df = df[df["ano"] == ano]
    df["faixa_etaria"] = pd.Categorical(df["faixa_etaria"], FAIXAS_ORDEM, ordered=True)
    return df.sort_values(["ano", "faixa_etaria"]).reset_index(drop=True)


def razao_sexo() -> pd.DataFrame:
    """Óbitos de homens para cada óbito de mulher, por ano.

    A população é ~49% masculina, então a razão de óbitos aproxima a razão de taxas.
    """
    p = carregar("gold_suicidio_perfil")
    w = p[p["sexo"].isin(["Masculino", "Feminino"])].pivot_table(
        index="ano", columns="sexo", values="obitos", aggfunc="sum").reset_index()
    w["razao_h_m"] = (w["Masculino"] / w["Feminino"]).round(2)
    return w


def metodos(ano: int | None = None) -> pd.DataFrame:
    p = carregar("gold_suicidio_perfil")
    if ano is not None:
        p = p[p["ano"] == ano]
    m = p.groupby("metodo", as_index=False)["obitos"].sum()
    m["pct"] = (100 * m["obitos"] / m["obitos"].sum()).round(1)
    return m.sort_values("obitos", ascending=False).reset_index(drop=True)


def distribuicao(coluna: str, ano: int | None = None, tabela: str = "gold_suicidio_perfil",
                 medida: str = "obitos") -> pd.DataFrame:
    p = carregar(tabela)
    if ano is not None:
        p = p[p["ano"] == ano]
    d = p.groupby(coluna, as_index=False)[medida].sum()
    d["pct"] = (100 * d[medida] / d[medida].sum()).round(1)
    return d.sort_values(medida, ascending=False).reset_index(drop=True)


# --- tentativas (SINAN) ------------------------------------------------------------

def notificacoes_brasil() -> pd.DataFrame:
    a = carregar("gold_autoprovocada_uf_ano")
    s = a.groupby("ano", as_index=False)[["notificacoes", "populacao"]].sum()
    s["taxa_100k"] = metrics.taxa(s["notificacoes"], s["populacao"]).round(1)
    return s


def notificacoes_faixa_etaria() -> pd.DataFrame:
    df = carregar("mart_autoprovocada_faixa_etaria")
    df = df[df["faixa_etaria"].isin(FAIXAS_ORDEM)]
    df["faixa_etaria"] = pd.Categorical(df["faixa_etaria"], FAIXAS_ORDEM, ordered=True)
    return df.sort_values(["ano", "faixa_etaria"]).reset_index(drop=True)


def notificacoes_por_obito(ano: int | None = None) -> pd.DataFrame:
    """Notificações de violência autoprovocada para cada óbito por suicídio.

    Só faz sentido se SIM e SINAN cobrirem as mesmas UFs (os perfis são por região,
    não por UF): com coberturas diferentes, a função recusa em vez de errar em silêncio.
    """
    cob = metadados().get("cobertura", {})
    if cob and cob.get("sim", {}).get("ufs") != cob.get("sinan", {}).get("ufs"):
        raise ValueError("SIM e SINAN cobrem UFs diferentes no snapshot; a razão seria enviesada")
    t = carregar("gold_autoprovocada_perfil")
    o = carregar("gold_suicidio_perfil")
    ano = ano or int(min(t["ano"].max(), o["ano"].max()))
    keys = ["sexo", "faixa_etaria"]
    t = t[(t["ano"] == ano)].groupby(keys, as_index=False)["notificacoes"].sum()
    o = o[(o["ano"] == ano)].groupby(keys, as_index=False)["obitos"].sum()
    df = t.merge(o, on=keys)
    df = df[df["sexo"].isin(["Masculino", "Feminino"]) & df["faixa_etaria"].isin(FAIXAS_ORDEM)]
    df["notificacoes_por_obito"] = (df["notificacoes"] / df["obitos"].where(df["obitos"] > 0)).round(1)
    df["faixa_etaria"] = pd.Categorical(df["faixa_etaria"], FAIXAS_ORDEM, ordered=True)
    df["ano"] = ano
    return df.sort_values(["sexo", "faixa_etaria"]).reset_index(drop=True)


# --- rede e prioridade ---------------------------------------------------------------

def capacidade() -> pd.DataFrame:
    """Rede (última competência) × taxa padronizada (último ano) × notificações, com
    quadrante e índice de prioridade por UF."""
    cap = carregar("gold_capacidade_uf")
    cap = cap[cap["competencia"] == cap["competencia"].max()]
    _, a1 = anos()
    tx = carregar("gold_suicidio_padronizada_uf_ano")
    tx = tx[tx["ano"] == a1][["cod_uf", "taxa_padronizada_100k"]]
    nt = carregar("gold_autoprovocada_uf_ano")
    nt = nt[nt["ano"] == nt["ano"].max()][["cod_uf", "taxa_100k"]].rename(columns={"taxa_100k": "taxa_notif_100k"})
    df = cap.merge(tx, on="cod_uf").merge(nt, on="cod_uf", how="left")

    med_c, med_t = df["caps_100k"].median(), df["taxa_padronizada_100k"].median()
    alto, rede = df["taxa_padronizada_100k"] >= med_t, df["caps_100k"] >= med_c
    df["quadrante"] = "Taxa baixa, rede maior"
    df.loc[alto & ~rede, "quadrante"] = "Prioridade: taxa alta, rede pequena"
    df.loc[alto & rede, "quadrante"] = "Taxa alta, rede maior"
    df.loc[~alto & ~rede, "quadrante"] = "Taxa baixa, rede pequena"
    df["indice_prioridade"] = metrics.indice_prioridade(
        df, piores_quando_alto=["taxa_padronizada_100k", "taxa_notif_100k"],
        piores_quando_baixo=["caps_100k", "leitos_sus_100k"])
    df.attrs["mediana_caps"], df.attrs["mediana_taxa"] = med_c, med_t
    return df.sort_values("indice_prioridade", ascending=False).reset_index(drop=True)


# --- pandemia ----------------------------------------------------------------------

def projecao_brasil(coluna: str = "taxa_100k") -> metrics.Projecao:
    """Tendência pré-pandemia (até 2019, desde 2015) projetada para 2020+ — observado × esperado.

    Levanta ValueError se o snapshot tiver menos de 3 anos antes de 2020.
    """
    b = serie_brasil()
    base = [a for a in ANOS_BASE_TENDENCIA if a in set(b["ano"])]
    return metrics.projetar_tendencia(b, "ano", coluna, base)


def pandemia_uf() -> pd.DataFrame:
    return carregar("gold_pandemia_uf").sort_values("variacao_pct", ascending=False).reset_index(drop=True)


# --- contexto ----------------------------------------------------------------------

def socioeconomico(ano: int | None = None) -> pd.DataFrame:
    df = carregar("gold_socioeconomico_uf_ano")
    ano = ano or int(df.dropna(subset=["renda_domiciliar_pc"])["ano"].max())
    return df[df["ano"] == ano].reset_index(drop=True)


def correlacoes(ano: int | None = None) -> pd.DataFrame:
    """Correlações entre UFs (n=27), com p-valor — recalculadas aqui para mostrar a incerteza."""
    df = socioeconomico(ano).merge(capacidade()[["cod_uf", "caps_100k"]], on="cod_uf", how="left")
    linhas = []
    for fator in ["renda_domiciliar_pc", "gini", "caps_100k"]:
        for ind in ["taxa_suicidio_padronizada_100k", "taxa_notif_autoprovocada_100k"]:
            r = metrics.correlacao(df[fator], df[ind])
            linhas.append({"indicador": ind, "fator": fator, **{k: round(v, 3) if isinstance(v, float) else v
                                                               for k, v in r.items()}})
    return pd.DataFrame(linhas)


# --- municípios --------------------------------------------------------------------

def municipios(pop_min: int = 50_000, ano: int | None = None) -> pd.DataFrame:
    m = carregar("gold_suicidio_municipio_ano")
    ano = ano or int(m["ano"].max())
    # óbitos e população dos 3 anos da média móvel, para o IC
    janela = m[m["ano"].between(ano - 2, ano)].groupby("cod_mun").agg(
        obitos_3a=("obitos", "sum"), pop_3a=("populacao", "sum")).reset_index()
    df = m[(m["ano"] == ano) & (m["populacao"] >= pop_min)].merge(janela, on="cod_mun")
    ic = [metrics.ic_poisson(o, p) for o, p in zip(df["obitos_3a"], df["pop_3a"], strict=True)]
    df["ic_inf"] = [round(a, 1) for a, _ in ic]
    df["ic_sup"] = [round(b, 1) for _, b in ic]
    return df.sort_values("taxa_media_movel_3a_100k", ascending=False).reset_index(drop=True)


# --- KPIs ----------------------------------------------------------------------------

def kpis() -> dict:
    b = serie_brasil()
    a0, a1 = anos()
    ini, fim = b.iloc[0], b.iloc[-1]
    n = notificacoes_brasil()
    cap = capacidade()
    try:
        excesso = round(projecao_brasil().excesso_medio_pct, 1)
    except ValueError:
        excesso = None  # série curta demais para projetar a tendência pré-pandemia
    return {
        "ano_inicial": a0, "ano_final": a1,
        "obitos_ultimo_ano": int(fim["obitos"]),
        "taxa_ultimo_ano": float(fim["taxa_100k"]),
        "taxa_primeiro_ano": float(ini["taxa_100k"]),
        "variacao_taxa_pct": round(float(metrics.variacao_pct(ini["taxa_100k"], fim["taxa_100k"])), 1),
        "cagr_taxa_pct": round(metrics.cagr(ini["taxa_100k"], fim["taxa_100k"], a1 - a0), 1),
        "obitos_por_dia": round(fim["obitos"] / 365, 1),
        "notificacoes_ultimo_ano": int(n.iloc[-1]["notificacoes"]),
        "ano_notificacoes": int(n.iloc[-1]["ano"]),
        "caps_total": int(cap["n_caps"].sum()),
        "caps_100k_brasil": round(cap["n_caps"].sum() * 1e5 / cap["populacao"].sum(), 2),
        "excesso_pos_pandemia_pct": excesso,
        "pre_pandemia": config.PRE_PANDEMIC_YEARS, "pos_pandemia": config.POST_PANDEMIC_YEARS,
    }
