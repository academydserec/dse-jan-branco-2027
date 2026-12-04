"""Dashboard — Mapa da Saúde Mental no Brasil (Janeiro Branco).

Executar:  jb dashboard   (ou: streamlit run analise/dashboard/app.py)
Lê apenas o snapshot em analise/dados — não precisa do pipeline nem de rede.
"""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from janeiro_branco.analytics import data, viz
from janeiro_branco.analytics import indicadores as ind

st.set_page_config(page_title="Mapa da Saúde Mental no Brasil", page_icon="🤍", layout="wide")
TEMPLATE = viz.template_plotly()

FMT = lambda v, d=1: f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731


def ver_dados(df, titulo="Ver dados"):
    """Toda visualização tem uma visão em tabela (acessibilidade e conferência)."""
    with st.expander(titulo):
        st.dataframe(df, hide_index=True, width="stretch")


def linha_regioes(df, y, titulo, rotulo_y):
    fig = go.Figure()
    finais = {r: float(df[df["regiao"] == r][y].iloc[-1]) for r in ["Brasil", *viz.REGIOES]
              if not df[df["regiao"] == r].empty}
    span = df[y].max() - df[y].min()
    y_rotulo = viz.separar_rotulos(finais, span * 0.06)
    for reg in ["Brasil", *viz.REGIOES]:
        d = df[df["regiao"] == reg]
        if d.empty:
            continue
        fig.add_trace(go.Scatter(
            x=d["ano"], y=d[y], name=reg, mode="lines+markers",
            line={"color": viz.COR_REGIAO[reg], "width": 3 if reg == "Brasil" else 2,
                  "dash": "solid"},
            marker={"size": 7}, hovertemplate=f"<b>{reg}</b><br>%{{x}}: %{{y:.2f}}<extra></extra>"))
        fig.add_annotation(x=d["ano"].iloc[-1], y=y_rotulo[reg], text=reg, showarrow=False,
                           xanchor="left", xshift=8, font={"color": viz.INK, "size": 12})
    anos_ = sorted(df["ano"].unique())
    fig.update_layout(template=TEMPLATE, title=titulo, yaxis_title=rotulo_y, hovermode="x unified",
                      showlegend=True, margin={"r": 110, "t": 50},
                      legend={"orientation": "h", "y": -0.12, "yanchor": "top", "x": 0},
                      xaxis={"dtick": 1, "range": [anos_[0] - 0.3, anos_[-1] + 0.3]})
    return fig


# --- carga ---------------------------------------------------------------------------
try:
    meta = data.metadados()
    k = ind.kpis()
except FileNotFoundError as err:
    st.error(f"Snapshot de dados não encontrado. {err}")
    st.stop()

a0, a1 = k["ano_inicial"], k["ano_final"]

# --- barra lateral --------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🤍 Precisa de apoio?")
    st.info("**CVV — ligue 188** (24h, gratuito) ou acesse **cvv.org.br**. "
            "Em emergência, procure o SAMU (192) ou a UPA mais próxima.")
    ano = st.slider("Ano", min_value=a0, max_value=a1, value=a1)
    regioes = st.multiselect("Regiões", viz.REGIOES, default=viz.REGIOES)
    st.caption(f"Dados: snapshot gerado em {meta.get('gerado_em', '?')[:10]}. "
               "Fontes: SIM, SINAN, SIH, SIA e CNES (DATASUS) e IBGE.")

st.title("Mapa da Saúde Mental no Brasil")
st.caption("Mortalidade por suicídio, violência autoprovocada e rede de atenção psicossocial — "
           "Janeiro Branco 2027")

# --- KPIs -------------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"Suicídios por 100 mil hab. ({a1})", FMT(k["taxa_ultimo_ano"], 2),
          f"{k['variacao_taxa_pct']:+.1f}% desde {a0}".replace(".", ","), delta_color="inverse")
c2.metric(f"Óbitos em {a1}", FMT(k["obitos_ultimo_ano"], 0), f"{FMT(k['obitos_por_dia'])} por dia",
          delta_color="off")
c3.metric(f"Autolesões notificadas ({k['ano_notificacoes']})", FMT(k["notificacoes_ultimo_ano"], 0))
c4.metric("CAPS por 100 mil hab.", FMT(k["caps_100k_brasil"], 2), f"{FMT(k['caps_total'], 0)} CAPS",
          delta_color="off")

abas = st.tabs(["Panorama", "Quem", "Tentativas", "Rede e prioridade", "Pandemia", "Municípios", "Método"])

# --- Panorama -----------------------------------------------------------------------------
with abas[0]:
    esq, dir_ = st.columns([1, 1])
    ufs = ind.ufs_ano(ano)
    ufs = ufs[ufs["regiao"].isin(regioes)]
    mapa = px.choropleth(
        ufs, geojson=data.geojson_uf(), locations="cod_uf", featureidkey="properties.codarea",
        color="taxa_padronizada_100k", color_continuous_scale=viz.ESCALA_SEQUENCIAL,
        hover_name="nome_uf", hover_data={"cod_uf": False, "taxa_padronizada_100k": ":.2f",
                                          "taxa_bruta_100k": ":.2f", "obitos": True},
        labels={"taxa_padronizada_100k": "Taxa padronizada", "taxa_bruta_100k": "Taxa bruta",
                "obitos": "Óbitos"})
    mapa.update_geos(fitbounds="locations", visible=False)
    mapa.update_layout(template=TEMPLATE, title=f"Taxa padronizada por idade, {ano} (por 100 mil)",
                       coloraxis_colorbar={"title": ""}, height=520)
    esq.plotly_chart(mapa, width="stretch")

    reg = ind.serie_regioes()
    reg = reg[reg["regiao"].isin(["Brasil", *regioes])]
    dir_.plotly_chart(linha_regioes(reg, "taxa_100k", "Taxa bruta por região (por 100 mil)", "por 100 mil"),
                      width="stretch")
    ver_dados(ufs[["sigla_uf", "regiao", "obitos", "taxa_bruta_100k", "taxa_padronizada_100k",
                   "ic_inf", "ic_sup"]], "Ver dados por UF (com IC 95% da taxa bruta)")

# --- Quem ------------------------------------------------------------------------------------
with abas[1]:
    esq, dir_ = st.columns(2)
    fx = ind.taxa_faixa_etaria(ano)
    fig = px.bar(fx, x="faixa_etaria", y="taxa_100k", color_discrete_sequence=[viz.DESTAQUE],
                 labels={"faixa_etaria": "Faixa etária", "taxa_100k": "por 100 mil"},
                 title=f"Taxa por faixa etária, {ano}")
    fig.update_traces(marker_line_width=0, hovertemplate="%{x}: %{y:.2f} por 100 mil<extra></extra>")
    fig.update_layout(template=TEMPLATE, bargap=0.25)
    esq.plotly_chart(fig, width="stretch")

    rs = ind.razao_sexo()
    fig = px.line(rs, x="ano", y="razao_h_m", markers=True, color_discrete_sequence=[viz.DESTAQUE],
                  labels={"razao_h_m": "óbitos de homens por óbito de mulher", "ano": ""},
                  title=f"Homens: {FMT(rs['razao_h_m'].iloc[-1])} óbitos por óbito de mulher em {int(rs['ano'].iloc[-1])}")
    fig.update_layout(template=TEMPLATE, yaxis_rangemode="tozero")
    dir_.plotly_chart(fig, width="stretch")

    met = ind.metodos(ano)
    fig = px.bar(met.sort_values("pct"), x="pct", y="metodo", orientation="h",
                 color_discrete_sequence=[viz.DESTAQUE], labels={"pct": "% dos óbitos", "metodo": ""},
                 title=f"Distribuição por meio, {ano}")
    fig.update_layout(template=TEMPLATE, xaxis={"showgrid": True, "gridcolor": viz.GRADE},
                      yaxis={"showgrid": False})
    st.plotly_chart(fig, width="stretch")
    st.caption("Por recomendação da OMS para comunicação responsável, não detalhamos meios além "
               "do agrupamento da CID-10.")
    ver_dados(fx)

# --- Tentativas --------------------------------------------------------------------------------
with abas[2]:
    esq, dir_ = st.columns(2)
    nb = ind.notificacoes_brasil()
    fig = px.bar(nb, x="ano", y="notificacoes", color_discrete_sequence=[viz.CATEGORICA[1]],
                 labels={"notificacoes": "notificações", "ano": ""},
                 title="Notificações de violência autoprovocada (Brasil)")
    fig.update_layout(template=TEMPLATE)
    esq.plotly_chart(fig, width="stretch")

    try:
        npo = ind.notificacoes_por_obito()
    except ValueError as err:
        npo = None
        dir_.info(f"Razão notificações/óbito indisponível: {err}.")
    if npo is not None:
        fig = px.bar(npo, x="faixa_etaria", y="notificacoes_por_obito", color="sexo", barmode="group",
                     color_discrete_map=viz.COR_SEXO,
                     labels={"notificacoes_por_obito": "notificações por óbito", "faixa_etaria": "", "sexo": ""},
                     title=f"Tentativas notificadas para cada óbito, {int(npo['ano'].iloc[0])}")
        fig.update_layout(template=TEMPLATE)
        dir_.plotly_chart(fig, width="stretch")
    st.caption("Notificação mede a capacidade de vigilância, não só a ocorrência. A notificação de "
               "tentativa de suicídio tornou-se compulsória e imediata em 2014.")
    ver_dados(npo if npo is not None else nb)

# --- Rede e prioridade -----------------------------------------------------------------------------
with abas[3]:
    cap = ind.capacidade()
    cap["grupo"] = cap["quadrante"].where(cap["quadrante"].str.startswith("Prioridade"), "Demais UFs")
    fig = px.scatter(cap, x="caps_100k", y="taxa_padronizada_100k", text="sigla_uf", color="grupo",
                     color_discrete_map={"Prioridade: taxa alta, rede pequena": viz.CATEGORICA[7],
                                         "Demais UFs": viz.NEUTRO},
                     labels={"caps_100k": "CAPS por 100 mil hab.", "taxa_padronizada_100k":
                             "Taxa padronizada de suicídio (por 100 mil)"},
                     hover_data={"quadrante": True, "indice_prioridade": True},
                     title="Cobertura de CAPS × mortalidade por suicídio, por UF")
    fig.update_traces(marker={"size": 11, "line": {"width": 2, "color": viz.SUPERFICIE}},
                      textposition="top right", textfont={"color": viz.INK_2, "size": 11})
    fig.add_vline(x=cap.attrs["mediana_caps"], line={"color": viz.EIXO, "dash": "dot"})
    fig.add_hline(y=cap.attrs["mediana_taxa"], line={"color": viz.EIXO, "dash": "dot"})
    fig.add_annotation(x=cap["caps_100k"].min(), y=cap["taxa_padronizada_100k"].max(),
                       text="taxa alta, rede pequena", showarrow=False, xanchor="left",
                       font={"color": viz.INK_2})
    fig.update_layout(template=TEMPLATE, height=520,
                      legend={"orientation": "h", "y": -0.15, "yanchor": "top", "x": 0, "title": {"text": ""}})
    st.plotly_chart(fig, width="stretch")

    st.subheader("Índice de prioridade (0–100)")
    st.caption("Média dos percentis entre UFs: taxa padronizada e de notificação (quanto maior, pior) "
               "e CAPS e leitos SUS por 100 mil (quanto menor, pior).")
    st.dataframe(cap[["sigla_uf", "regiao", "indice_prioridade", "quadrante", "taxa_padronizada_100k",
                      "taxa_notif_100k", "caps_100k", "leitos_sus_100k", "pacientes_por_caps"]],
                 hide_index=True, width="stretch",
                 column_config={"indice_prioridade": st.column_config.ProgressColumn(
                     "Índice", min_value=0, max_value=100, format="%.0f")})

# --- Pandemia ------------------------------------------------------------------------------------
def grafico_projecao(proj):
    t = proj.tabela
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(t["ano"]) + list(t["ano"][::-1]),
                             y=list(t["ic_sup"]) + list(t["ic_inf"][::-1]), fill="toself",
                             fillcolor="rgba(156,156,156,0.18)", line={"width": 0},
                             name="Faixa esperada (IC 95%)", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=t["ano"], y=t["esperado"], name="Tendência pré-pandemia projetada",
                             line={"color": viz.NEUTRO, "dash": "dash", "width": 2}))
    fig.add_trace(go.Scatter(x=t["ano"], y=t["observado"], name="Observado", mode="lines+markers",
                             line={"color": viz.DESTAQUE, "width": 3}))
    fig.update_layout(template=TEMPLATE, title="Observado × esperado pela tendência pré-pandemia (Brasil)",
                      yaxis_title="taxa por 100 mil", hovermode="x unified")
    return fig


with abas[4]:
    try:
        proj = ind.projecao_brasil()
    except ValueError:
        proj = None
        st.warning("O snapshot tem menos de 3 anos antes de 2020: não dá para projetar a tendência pré-pandemia.")
    if proj is not None:
        st.plotly_chart(grafico_projecao(proj), width="stretch")
        st.markdown(f"No período pós-pandemia, a taxa observada ficou em média "
                    f"**{FMT(proj.excesso_medio_pct)}%** em relação ao que a tendência anterior previa.")

    pu = ind.pandemia_uf()
    pu = pu[pu["regiao"].isin(regioes)].sort_values("variacao_pct")
    lim = float(pu["variacao_pct"].abs().max())
    fig = px.bar(pu, x="variacao_pct", y="sigla_uf", orientation="h", color="variacao_pct",
                 color_continuous_scale=viz.ESCALA_DIVERGENTE, range_color=[-lim, lim],
                 labels={"variacao_pct": "variação da taxa (%)", "sigla_uf": ""},
                 title="Variação da taxa: 2018–2019 → 2020–2023, por UF")
    fig.update_layout(template=TEMPLATE, height=650, coloraxis_showscale=False)
    st.plotly_chart(fig, width="stretch")
    ver_dados(pu)

# --- Municípios -----------------------------------------------------------------------------------
with abas[5]:
    pop_min = st.select_slider("População mínima", [20_000, 50_000, 100_000, 250_000], value=50_000)
    mun = ind.municipios(pop_min=pop_min)
    mun = mun[mun["regiao"].isin(regioes)]
    st.caption("Taxa = média móvel de 3 anos. Em municípios menores o intervalo de confiança é largo: "
               "use a coluna IC antes de comparar posições.")
    st.dataframe(mun[["nome_municipio", "sigla_uf", "populacao", "taxa_media_movel_3a_100k",
                      "ic_inf", "ic_sup", "n_caps"]].head(100),
                 hide_index=True, width="stretch")

# --- Método ----------------------------------------------------------------------------------------
with abas[6]:
    st.markdown("""
**Definições.** Suicídio = óbitos com causa básica CID-10 X60–X84 (SIM), por município de residência.
Violência autoprovocada = notificações do SINAN com lesão autoprovocada. Taxa padronizada por idade
pelo método direto (população-padrão Brasil 2010).

**Limitações.** Subnotificação de suicídio no SIM; notificação ≠ incidência; degrau populacional no
ano do Censo 2022; correlações entre UFs são ecológicas (associação, não causalidade).

Detalhes: `analise/README.md` e `docs/ARQUITETURA.md`.
""")
    st.json(meta.get("cobertura", {}))
