"""Gráficos dos três problemas de ciência de dados (mesma identidade da análise)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from janeiro_branco.analytics import viz


def encolhimento(r: pd.DataFrame):
    """SMR bruto × suavizado: o Bayes empírico 'puxa' os pequenos para a média."""
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    topo = float(np.ceil(r["smr_bruto"].quantile(0.999)))
    for ax, col, rot in [(axs[0], "smr_bruto", "SMR bruto (eixo cortado no percentil 99,9)"), (axs[1], "smr_suavizado", "SMR suavizado (Bayes empírico)")]:
        ax.scatter(r["populacao"], r[col], s=6, color=viz.DESTAQUE, alpha=0.35, linewidth=0)
        ax.axhline(1, color=viz.INK_2, lw=1, ls=":")
        ax.set_xscale("log")
        ax.set_xlabel("População (escala log)")
        ax.set_title(rot)
        ax.set_ylim(0, topo)
    axs[0].set_ylabel("Risco relativo (1 = média nacional)")
    viz.fonte(fig)
    return fig


def previsao(historico: pd.DataFrame, backtest_br: pd.DataFrame, futuro: pd.DataFrame, titulo: str):
    """Observado, previsões do backtest (fora da amostra) e projeção com intervalo."""
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.plot(historico["ano"], historico["obitos"], color=viz.INK, marker="o", lw=2.5, label="observado")
    ax.plot(backtest_br["ano"], backtest_br["previsto"], color=viz.CATEGORICA[1], ls="none", marker="D", ms=6,
            label="previsto no backtest (1 ano à frente)")
    ult = historico.iloc[-1]
    x = np.r_[ult["ano"], futuro["ano"]]
    ax.fill_between(x, np.r_[ult["obitos"], futuro["ic_inf"]], np.r_[ult["obitos"], futuro["ic_sup"]],
                    color=viz.DESTAQUE, alpha=0.18, lw=0, label="intervalo de 80%")
    ax.plot(x, np.r_[ult["obitos"], futuro["previsto"]], color=viz.DESTAQUE, ls="--", marker="o", label="projeção")
    ax.set_xticks(range(int(historico["ano"].min()), int(futuro["ano"].max()) + 1))
    ax.legend(loc="upper left")
    ax.set_ylim(bottom=0)
    viz.titulo(ax, titulo, "Óbitos por suicídio no Brasil por ano")
    viz.fonte(fig)
    return fig


def calibracao(y: np.ndarray, probs: dict[str, np.ndarray], bins: int = 10):
    """Curva de confiabilidade: previsto × observado por decil."""
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.plot([0, 1], [0, 1], color=viz.EIXO, ls=":", lw=1.5, label="perfeito")
    for i, (nome, p) in enumerate(probs.items()):
        d = pd.DataFrame({"y": y, "p": p})
        d["bin"] = pd.qcut(d["p"].rank(method="first"), bins, labels=False)
        g = d.groupby("bin")[["p", "y"]].mean()
        ax.plot(g["p"], g["y"], marker="o", color=viz.CATEGORICA[i], label=nome)
    lim = [0.1, 0.95]
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_xlabel("probabilidade prevista")
    ax.set_ylabel("frequência observada")
    ax.grid(axis="x", color=viz.GRADE)
    ax.legend(loc="upper left")
    viz.titulo(ax, "Calibração no ano de teste", "Pontos sobre a diagonal = probabilidades confiáveis")
    return fig


def importancia(imp: pd.DataFrame, n: int = 10):
    d = imp.head(n).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.barh(d["feature"], d["queda_auc"], xerr=d["desvio"], color=viz.DESTAQUE, height=0.65,
            error_kw={"ecolor": viz.INK_2, "elinewidth": 1})
    ax.grid(axis="x", color=viz.GRADE)
    ax.grid(axis="y", visible=False)
    viz.titulo(ax, "O que o modelo mais usa", "Queda na AUC ao embaralhar cada variável (importância por permutação)")
    return fig


def equidade(eq: pd.DataFrame):
    """Observado × previsto por grupo: desvios mostram onde o modelo erra mais."""
    d = eq.assign(rotulo=eq["atributo"] + ": " + eq["grupo"]).iloc[::-1]
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(8, 0.28 * len(d) + 1.2))
    ax.hlines(y, d["observado"], d["previsto"], color=viz.EIXO, lw=2)
    ax.scatter(d["observado"], y, color=viz.CATEGORICA[0], s=45, label="observado", zorder=3)
    ax.scatter(d["previsto"], y, color=viz.CATEGORICA[1], s=45, label="previsto", zorder=3)
    ax.set_yticks(y, d["rotulo"])
    ax.grid(axis="x", color=viz.GRADE)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right")
    ax.set_xlabel("proporção de notificações com repetição")
    viz.titulo(ax, "Calibração por grupo", "Distância entre os pontos = erro do modelo naquele grupo")
    return fig
