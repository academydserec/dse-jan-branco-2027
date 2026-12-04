"""Gera as figuras e os números-chave do relatório (analise/relatorio).

Uso: ``jb relatorio``. Cada figura tem título com a CONCLUSÃO e subtítulo com a
MEDIDA — o leitor entende a mensagem antes de ler o eixo.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from janeiro_branco import config
from janeiro_branco.analytics import indicadores as ind
from janeiro_branco.analytics import viz

SAIDA = config.PROJECT_ROOT / "analise" / "relatorio"


def _fmt(v: float, d: int = 1) -> str:
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fig_serie_regioes(dest: Path) -> Path:
    df = ind.serie_regioes()
    a0, a1 = ind.anos()
    fig, ax = plt.subplots(figsize=(9, 5))
    finais = {}
    for reg in [*viz.REGIOES, "Brasil"]:
        d = df[df["regiao"] == reg]
        if d.empty:
            continue
        ax.plot(d["ano"], d["taxa_100k"], color=viz.COR_REGIAO[reg], lw=3 if reg == "Brasil" else 2,
                marker="o", ms=4, zorder=3 if reg == "Brasil" else 2)
        finais[reg] = float(d["taxa_100k"].iloc[-1])
    ax.set_ylim(bottom=0)
    span = ax.get_ylim()[1] - ax.get_ylim()[0]
    for reg, y in viz.separar_rotulos(finais, span * 0.045).items():
        viz.rotulo_fim(ax, a1, y, reg, viz.INK if reg == "Brasil" else viz.INK_2, dx=0.2)
    ax.set_xlim(a0 - 0.3, a1 + 1.6)
    ax.set_xticks(range(a0, a1 + 1))
    ax.set_ylim(bottom=0)
    b = ind.serie_brasil()
    w = df[df["regiao"].isin(viz.REGIOES)].pivot(index="regiao", columns="ano", values="taxa_100k")
    subiram, total = int((w[a1] > w[a0]).sum()), len(w)
    onde = "em todas as regiões" if subiram == total else f"em {subiram} de {total} regiões"
    if subiram == total:
        frase = f"A taxa de suicídio subiu em todas as regiões entre {a0} e {a1}"
    else:
        frase = f"A taxa de suicídio subiu {onde} entre {a0} e {a1}"
    viz.titulo(ax, frase,
               f"Óbitos por suicídio por 100 mil habitantes · Brasil {_fmt(b['taxa_100k'].iloc[0], 2)} → "
               f"{_fmt(b['taxa_100k'].iloc[-1], 2)}")
    viz.fonte(fig)
    return _salvar(fig, dest / "fig01_serie_regioes.png")


def fig_ranking_ufs(dest: Path) -> Path:
    _, a1 = ind.anos()
    df = ind.ufs_ano(a1).sort_values("taxa_padronizada_100k")
    fig, ax = plt.subplots(figsize=(8, 8))
    top = df["taxa_padronizada_100k"].rank(ascending=False) <= 5
    cores = np.where(top, viz.DESTAQUE, viz.NEUTRO)
    ax.barh(df["sigla_uf"], df["taxa_padronizada_100k"], color=cores, height=0.7)
    for y, (v, t) in enumerate(zip(df["taxa_padronizada_100k"], top, strict=True)):
        if t:
            ax.text(v + 0.2, y, _fmt(v), va="center", fontsize=9, color=viz.INK)
    mediana = df["taxa_padronizada_100k"].median()
    ax.axvline(mediana, color=viz.EIXO, ls=":", lw=1)
    ax.text(mediana, len(df) - 0.3, f" mediana {_fmt(mediana)}", color=viz.INK_2, fontsize=8, va="bottom")
    ax.grid(axis="x", color=viz.GRADE)
    ax.grid(axis="y", visible=False)
    lideres = ", ".join(df.sort_values("taxa_padronizada_100k", ascending=False)["sigla_uf"].head(3))
    viz.titulo(ax, f"{lideres} lideram a mortalidade por suicídio em {a1}",
               "Taxa padronizada por idade (por 100 mil) · destaque: 5 maiores")
    viz.fonte(fig)
    return _salvar(fig, dest / "fig02_ranking_ufs.png")


def fig_faixa_etaria(dest: Path) -> Path:
    a0, a1 = ind.anos()
    df = ind.taxa_faixa_etaria()
    d0, d1 = df[df["ano"] == a0], df[df["ano"] == a1]
    x = np.arange(len(ind.FAIXAS_ORDEM))
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.bar(x - 0.2, d0["taxa_100k"], 0.38, color=viz.CATEGORICA[2], label=str(a0))
    ax.bar(x + 0.2, d1["taxa_100k"], 0.38, color=viz.CATEGORICA[0], label=str(a1))
    ax.set_xticks(x, ind.FAIXAS_ORDEM)
    ax.legend(loc="upper left", ncols=2)
    # maior alta relativa, só entre faixas com casos suficientes (>= 30 óbitos no último ano)
    v = d1.set_index("faixa_etaria")[["taxa_100k", "obitos"]].join(
        d0.set_index("faixa_etaria")["taxa_100k"].rename("taxa_ini"))
    v = v[(v["obitos"] >= 30) & (v["taxa_ini"] > 0)]
    v["var"] = (v["taxa_100k"] / v["taxa_ini"] - 1) * 100
    if v.empty:
        titulo_txt = "Taxa de suicídio por faixa etária"
    else:
        fx = v["var"].idxmax()
        titulo_txt = f"A maior alta relativa foi entre {fx} anos: {v.loc[fx, 'var']:+.0f}%"
    viz.titulo(ax, titulo_txt,
               f"Taxa de suicídio por faixa etária (por 100 mil), {a0} × {a1}")
    viz.fonte(fig)
    return _salvar(fig, dest / "fig03_faixa_etaria.png")


def fig_notificacoes(dest: Path) -> Path:
    df = ind.notificacoes_faixa_etaria()
    a0, a1 = int(df["ano"].min()), int(df["ano"].max())
    d0, d1 = df[df["ano"] == a0], df[df["ano"] == a1]
    x = np.arange(len(ind.FAIXAS_ORDEM))
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.bar(x - 0.2, d0["taxa_100k"], 0.38, color=viz.CATEGORICA[2], label=str(a0))
    ax.bar(x + 0.2, d1["taxa_100k"], 0.38, color=viz.CATEGORICA[1], label=str(a1))
    ax.set_xticks(x, ind.FAIXAS_ORDEM)
    ax.legend(loc="upper right", ncols=2)
    pico = d1.loc[d1["taxa_100k"].idxmax()]
    viz.titulo(ax, f"Notificações de autolesão concentram-se em {pico['faixa_etaria']} anos",
               f"Notificações de violência autoprovocada por 100 mil hab., por faixa etária, {a0} × {a1}")
    viz.fonte(fig)
    return _salvar(fig, dest / "fig04_notificacoes_faixa.png")


def fig_tentativas_por_obito(dest: Path) -> Path | None:
    try:
        df = ind.notificacoes_por_obito()
    except ValueError:
        return None  # coberturas SIM/SINAN diferentes
    x = np.arange(len(ind.FAIXAS_ORDEM))
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for i, sexo in enumerate(["Feminino", "Masculino"]):
        d = df[df["sexo"] == sexo].set_index("faixa_etaria").reindex(ind.FAIXAS_ORDEM)
        ax.bar(x + (i - 0.5) * 0.38, d["notificacoes_por_obito"], 0.38, color=viz.COR_SEXO[sexo], label=sexo)
    ax.set_xticks(x, ind.FAIXAS_ORDEM)
    ax.legend(loc="upper right", ncols=2)
    f, m = (df[df["sexo"] == s] for s in ("Feminino", "Masculino"))
    rf = f["notificacoes"].sum() / f["obitos"].sum()
    rm = m["notificacoes"].sum() / m["obitos"].sum()
    viz.titulo(ax, f"Mulheres: {_fmt(rf, 0)} notificações por óbito; homens: {_fmt(rm, 0)}",
               f"Notificações de violência autoprovocada para cada óbito por suicídio, {int(df['ano'].iloc[0])}")
    viz.fonte(fig)
    return _salvar(fig, dest / "fig05_tentativas_por_obito.png")


def fig_capacidade(dest: Path) -> Path:
    df = ind.capacidade()
    fig, ax = plt.subplots(figsize=(9, 6))
    prio = df["quadrante"].str.startswith("Prioridade")
    ax.scatter(df.loc[~prio, "caps_100k"], df.loc[~prio, "taxa_padronizada_100k"], s=70, color=viz.NEUTRO,
               edgecolor=viz.SUPERFICIE, linewidth=2, zorder=3, label="demais UFs")
    ax.scatter(df.loc[prio, "caps_100k"], df.loc[prio, "taxa_padronizada_100k"], s=80, color=viz.CATEGORICA[7],
               edgecolor=viz.SUPERFICIE, linewidth=2, zorder=4, label="taxa ≥ mediana e CAPS < mediana")
    viz.rotular_pontos(ax, df["caps_100k"], df["taxa_padronizada_100k"], df["sigla_uf"],
                       destaque=prio.tolist())
    ax.axvline(df.attrs["mediana_caps"], color=viz.EIXO, ls=":", lw=1)
    ax.axhline(df.attrs["mediana_taxa"], color=viz.EIXO, ls=":", lw=1)
    ax.set_xlabel("CAPS por 100 mil habitantes")
    ax.set_ylabel("Taxa padronizada de suicídio (por 100 mil)")
    ax.grid(axis="x", color=viz.GRADE)
    ax.legend(loc="lower right")
    n = int(prio.sum())
    sujeito = "1 UF combina" if n == 1 else f"{n} UFs combinam"
    viz.titulo(ax, f"{sujeito} mortalidade acima da mediana com rede de CAPS abaixo dela",
               "Cada ponto é uma UF · linhas pontilhadas = medianas")
    viz.fonte(fig)
    return _salvar(fig, dest / "fig06_capacidade.png")


def fig_pandemia(dest: Path) -> Path | None:
    try:
        proj = ind.projecao_brasil()
    except ValueError:
        return None  # menos de 3 anos pré-pandemia no snapshot
    t = proj.tabela
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.fill_between(t["ano"], t["ic_inf"], t["ic_sup"], color=viz.NEUTRO, alpha=0.18, lw=0,
                    label="faixa esperada (IC 95%)")
    ax.plot(t["ano"], t["esperado"], color=viz.NEUTRO, ls="--", lw=2, label="tendência 2015–2019 projetada")
    ax.plot(t["ano"], t["observado"], color=viz.DESTAQUE, lw=3, marker="o", ms=5, label="observado")
    ax.axvspan(2019.5, t["ano"].max() + 0.5, color=viz.GRADE, alpha=0.35, lw=0)
    ax.text(2019.6, ax.get_ylim()[1], "pandemia e pós", color=viz.INK_2, fontsize=8, va="top")
    ax.set_xticks(t["ano"])
    ax.legend(loc="upper left")
    ob = ind.projecao_brasil("obitos")
    viz.titulo(ax, f"Após 2020, a taxa ficou em média {_fmt(proj.excesso_medio_pct)}% acima da tendência anterior",
               "Taxa de suicídio no Brasil (por 100 mil) · observado × projeção linear de 2015–2019 · em número "
               f"de óbitos, sem o efeito do Censo 2022, o excesso médio é {_fmt(ob.excesso_medio_pct)}%")
    viz.fonte(fig)
    return _salvar(fig, dest / "fig07_pandemia.png")


def _salvar(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
    return path


FIGURAS = [fig_serie_regioes, fig_ranking_ufs, fig_faixa_etaria, fig_notificacoes,
           fig_tentativas_por_obito, fig_capacidade, fig_pandemia]


def gerar_figuras(dest: Path = SAIDA) -> list[Path]:
    viz.estilo_matplotlib()
    figs = [f for f in (fn(dest / "figuras") for fn in FIGURAS) if f is not None]
    numeros = ind.kpis()
    (dest / "numeros.json").write_text(json.dumps(numeros, ensure_ascii=False, indent=2, default=str),
                                       encoding="utf-8")
    return figs
