"""Identidade visual dos gráficos (matplotlib nos notebooks/relatório, Plotly no dashboard).

Regras seguidas (e por quê):
* **Cor segue a entidade, nunca a posição**: cada região/sexo tem cor fixa em
  todos os gráficos, mesmo quando um filtro remove séries.
* **Categórica em ordem fixa** (paleta validada para daltonismo nas posições
  adjacentes). Para dispersão, nunca mais de 3 cores: UFs ficam numa cor só, com rótulo.
* **Sequencial = um tom (azul), claro → escuro** para magnitude (mapas).
* **Divergente = azul ↔ vermelho com cinza no meio** para variações (+/−).
* **Um único eixo Y** por gráfico; linhas finas; grade discreta; rótulos diretos
  seletivos (fim da linha), nunca número em todo ponto.
"""

from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt

# --- paleta (instância de referência, modo claro) ------------------------------
CATEGORICA = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SEQUENCIAL = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced",
              "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
DIVERGENTE = ["#0e3d7e", "#257de0", "#9dc8f7", "#efefef", "#f5b0b0", "#ec4647", "#a32222"]

INK = "#191919"
INK_2 = "#666666"
GRADE = "#e7e7e7"
EIXO = "#c2c2c2"
SUPERFICIE = "#ffffff"
DESTAQUE = CATEGORICA[0]
NEUTRO = "#9c9c9c"

REGIOES = ["Norte", "Nordeste", "Sudeste", "Sul", "Centro-Oeste"]
COR_REGIAO = dict(zip(REGIOES, CATEGORICA, strict=False)) | {"Brasil": INK}
COR_SEXO = {"Masculino": CATEGORICA[0], "Feminino": CATEGORICA[1]}

FONTE = ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"]


def estilo_matplotlib() -> None:
    """Aplica o estilo do projeto ao matplotlib (chamar no início do notebook)."""
    mpl.rcParams.update({
        "figure.facecolor": SUPERFICIE, "axes.facecolor": SUPERFICIE, "savefig.facecolor": SUPERFICIE,
        "figure.dpi": 110, "savefig.dpi": 160, "savefig.bbox": "tight",
        "font.family": "sans-serif", "font.sans-serif": FONTE, "font.size": 10,
        "text.color": INK, "axes.labelcolor": INK_2, "axes.titlecolor": INK,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 12,
        "axes.edgecolor": EIXO, "axes.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRADE, "grid.linewidth": 0.8,
        "axes.axisbelow": True,
        "xtick.color": INK_2, "ytick.color": INK_2, "xtick.major.size": 0, "ytick.major.size": 0,
        "axes.prop_cycle": mpl.cycler(color=CATEGORICA),
        "lines.linewidth": 2, "lines.markersize": 6, "lines.solid_capstyle": "round",
        "legend.frameon": False, "legend.fontsize": 9,
        "patch.edgecolor": SUPERFICIE, "patch.linewidth": 1.5,  # 2px de respiro entre barras
    })


def titulo(ax, titulo: str, subtitulo: str | None = None) -> None:
    """Título (a conclusão) + subtítulo (o que está sendo medido)."""
    ax.set_title(titulo, loc="left", pad=26 if subtitulo else 12)
    if subtitulo:
        ax.annotate(subtitulo, xy=(0, 1), xycoords="axes fraction", xytext=(0, 8),
                    textcoords="offset points", color=INK_2, fontsize=9, va="bottom", ha="left")


def fonte(fig, texto: str = "Fonte: SIM, SINAN, SIH, SIA, CNES/DATASUS e IBGE. Elaboração própria.") -> None:
    fig.text(0.01, -0.02, texto, color=INK_2, fontsize=8, ha="left", va="top")


def rotulo_fim(ax, x, y, texto: str, cor: str = INK, dx: float = 0.15) -> None:
    """Rótulo direto no fim de uma linha (substitui a dependência da legenda)."""
    ax.annotate(texto, (x, y), xytext=(x + dx, y), color=cor if cor != INK else INK, fontsize=9,
                va="center", ha="left", fontweight="bold" if cor == INK else "normal")


def separar_rotulos(valores: dict[str, float], min_gap: float) -> dict[str, float]:
    """Afasta verticalmente rótulos de fim de linha que colidiriam (mantém a ordem)."""
    itens = sorted(valores.items(), key=lambda kv: kv[1])
    out, ult = {}, None
    for k, v in itens:
        v2 = v if ult is None else max(v, ult + min_gap)
        out[k], ult = v2, v2
    return out


def rotular_pontos(ax, xs, ys, rotulos, destaque=None, fontsize: int = 8) -> None:
    """Rótulos de dispersão sem sobreposição: testa posições ao redor do ponto e fica com a
    primeira que não cobre outro rótulo nem outro ponto (sem dependências externas)."""
    ax.figure.canvas.draw()
    trans = ax.transData
    destaque = list(destaque) if destaque is not None else [False] * len(rotulos)
    pts = [tuple(trans.transform((x, y))) for x, y in zip(xs, ys, strict=True)]
    w, h = 6.5 * fontsize / 8 * 2, 9  # caixa aproximada de uma sigla de 2 letras (pt)
    candidatos = [(5, 3), (5, -12), (-5 - w, 3), (-5 - w, -12), (5, 12), (-w / 2, -16)]
    caixas: list[tuple[float, float]] = []

    def livre(cx, cy, i):
        if any(abs(cx - bx) < w and abs(cy - by) < h for bx, by in caixas):
            return False
        return not any(j != i and bx - 6 < cx + w and cx < bx + 6 and by - 6 < cy + h and cy < by + 6
                       for j, (bx, by) in enumerate(pts))

    for i in sorted(range(len(pts)), key=lambda k: -pts[k][1]):
        px, py = pts[i]
        dx, dy = next(((dx, dy) for dx, dy in candidatos if livre(px + dx, py + dy, i)), candidatos[0])
        caixas.append((px + dx, py + dy))
        ax.annotate(rotulos.iloc[i] if hasattr(rotulos, "iloc") else rotulos[i], (xs.iloc[i] if hasattr(xs, "iloc") else xs[i],
                    ys.iloc[i] if hasattr(ys, "iloc") else ys[i]), xytext=(dx, dy), textcoords="offset points",
                    fontsize=fontsize, color=INK if destaque[i] else INK_2, va="bottom")


# --- Plotly ---------------------------------------------------------------------

def template_plotly():
    import plotly.graph_objects as go
    import plotly.io as pio

    t = go.layout.Template()
    t.layout = go.Layout(
        font={"family": "system-ui, -apple-system, 'Segoe UI', sans-serif", "color": INK, "size": 13},
        paper_bgcolor=SUPERFICIE, plot_bgcolor=SUPERFICIE, colorway=CATEGORICA,
        title={"x": 0, "xanchor": "left", "font": {"size": 16}},
        xaxis={"showgrid": False, "linecolor": EIXO, "ticks": "", "tickfont": {"color": INK_2},
               "title": {"font": {"color": INK_2}}},
        yaxis={"gridcolor": GRADE, "zeroline": False, "linecolor": EIXO, "tickfont": {"color": INK_2},
               "title": {"font": {"color": INK_2}}},
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "title": {"text": ""}},
        hoverlabel={"bgcolor": SUPERFICIE, "bordercolor": EIXO, "font": {"color": INK}},
        hovermode="closest", margin={"l": 10, "r": 10, "t": 60, "b": 10},
    )
    pio.templates["janeiro_branco"] = t
    return "janeiro_branco"


ESCALA_SEQUENCIAL = [[i / (len(SEQUENCIAL) - 1), c] for i, c in enumerate(SEQUENCIAL)]
ESCALA_DIVERGENTE = [[i / (len(DIVERGENTE) - 1), c] for i, c in enumerate(DIVERGENTE)]


def fechar(fig) -> None:
    plt.close(fig)
