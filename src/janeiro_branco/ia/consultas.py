"""Etapa 2 — ferramentas: consultas aos indicadores **agregados** da camada gold.

O modelo nunca escreve SQL nem calcula nada: ele só escolhe qual destas funções usar.
Quem identifica o local e o ano na pergunta é código comum, que não alucina.
Microdados (``ciencia/dados``) ficam de fora de propósito.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from janeiro_branco import reference
from janeiro_branco.analytics import indicadores as ind
from janeiro_branco.analytics.data import carregar
from janeiro_branco.ia.texto import sem_acento

REGIOES = ("Norte", "Nordeste", "Sudeste", "Sul", "Centro-Oeste")


class ConsultaInvalida(ValueError):
    """Pergunta pede algo que os dados não cobrem (ano, local)."""


@dataclass(frozen=True)
class Parametros:
    locais: tuple[str, ...] = ("Brasil",)  # siglas de UF, regiões ou "Brasil"
    ano: int | None = None
    menores: bool = False


@dataclass(frozen=True)
class Resultado:
    fatos: list[str]  # frases prontas: é o que o modelo pode usar
    fonte: str
    # para a avaliação: um grupo por item; a resposta deve trazer um valor de cada grupo
    destaques: list[tuple[str, ...]] = field(default_factory=list)


def numero(valor: float, casas: int = 0) -> str:
    """Formato brasileiro: 16262 -> '16.262'; 8.4 -> '8,40'."""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _nomes_uf() -> dict[str, str]:
    d = carregar("dim_uf")
    return dict(zip(d["sigla_uf"], d["nome_uf"], strict=True))


def extrair_parametros(pergunta: str) -> Parametros:
    texto = sem_acento(pergunta)
    locais: list[str] = []
    # "para" é preposição: só é o estado com acento ou depois de "no/do"
    if re.search(r"\bpará\b|\b(no|do) para\b", pergunta.lower()):
        locais.append("PA")
    # nomes mais longos primeiro ("Mato Grosso do Sul" antes de "Mato Grosso" e de "Sul")
    for sigla, nome in sorted(_nomes_uf().items(), key=lambda i: -len(i[1])):
        padrao = rf"\b{re.escape(sem_acento(nome))}\b"
        if sigla != "PA" and re.search(padrao, texto):
            locais.append(sigla)
            texto = re.sub(padrao, " ", texto)
    # siglas só em maiúsculas, para não confundir "se", "to", "am" com estados
    locais += [s for s in re.findall(r"\b[A-Z]{2}\b", pergunta) if s in reference.SIGLAS and s not in locais]
    for regiao in sorted(REGIOES, key=len, reverse=True):
        padrao = rf"\b{sem_acento(regiao).replace('-', '[- ]')}\b"
        if re.search(padrao, texto):
            locais.append(regiao)
            texto = re.sub(padrao, " ", texto)
    anos = re.findall(r"\b(19\d{2}|20\d{2})\b", texto)
    return Parametros(
        locais=tuple(dict.fromkeys(locais))[:3] or ("Brasil",),
        ano=int(anos[-1]) if anos else None,
        menores=bool(re.search(r"\b(menor|menores|mais baix\w+)\b", texto)),
    )


def _ano(df, ano: int | None) -> int:
    disponiveis = sorted(int(a) for a in df["ano"].unique())
    if ano is None:
        return disponiveis[-1]
    if ano not in disponiveis:
        raise ConsultaInvalida(
            f"Não há dados de {ano}. Esta informação cobre de {disponiveis[0]} a {disponiveis[-1]}."
        )
    return ano


def _nome(local: str) -> str:
    return _nomes_uf().get(local, local if local == "Brasil" else f"região {local}")


def _filtro(df, local: str):
    if local == "Brasil":
        return df
    return df[df["regiao" if local in REGIOES else "sigla_uf"] == local]


def suicidio(p: Parametros) -> Resultado:
    df = carregar("gold_suicidio_uf_ano")
    padronizada = carregar("gold_suicidio_padronizada_uf_ano")
    ano = _ano(df, p.ano)
    fatos, destaques = [], []
    for local in p.locais:
        linhas = _filtro(df[df["ano"] == ano], local)
        obitos, populacao = linhas["obitos"].sum(), linhas["populacao"].sum()
        taxa = numero(obitos * 1e5 / populacao, 2)
        frase = (f"Suicídio, {_nome(local)}, {ano}: {numero(obitos)} óbitos; "
                 f"taxa bruta de {taxa} por 100 mil habitantes")
        if local in _nomes_uf():
            linha = _filtro(padronizada[padronizada["ano"] == ano], local)
            frase += f"; taxa padronizada por idade de {numero(linha['taxa_padronizada_100k'].iloc[0], 2)}"
        fatos.append(frase + ".")
        destaques.append((numero(obitos), taxa))
    return Resultado(fatos, "SIM/DATASUS e IBGE (tabela gold_suicidio_uf_ano)", destaques)


def ranking_ufs(p: Parametros) -> Resultado:
    df = carregar("gold_suicidio_padronizada_uf_ano")
    ano = _ano(df, p.ano)
    linhas = df[df["ano"] == ano]
    regioes = [local for local in p.locais if local in REGIOES]
    if regioes:
        linhas = linhas[linhas["regiao"].isin(regioes)]
    linhas = linhas.sort_values("taxa_padronizada_100k", ascending=p.menores).head(5)
    rotulo = "menores" if p.menores else "maiores"
    itens = [(_nomes_uf()[r.sigla_uf], numero(r.taxa_padronizada_100k, 2)) for r in linhas.itertuples()]
    fatos = [f"{len(itens)} {rotulo} taxas de suicídio padronizadas por idade, {ano} (por 100 mil habitantes):"]
    fatos += [f"{i}. {nome}: {taxa}" for i, (nome, taxa) in enumerate(itens, 1)]
    return Resultado(fatos, "SIM/DATASUS e IBGE (tabela gold_suicidio_padronizada_uf_ano)", [itens[0]])


def notificacoes(p: Parametros) -> Resultado:
    df = carregar("gold_autoprovocada_uf_ano")
    ano = _ano(df, p.ano)
    fatos, destaques = [], []
    for local in p.locais:
        linhas = _filtro(df[df["ano"] == ano], local)
        total, populacao = linhas["notificacoes"].sum(), linhas["populacao"].sum()
        taxa = numero(total * 1e5 / populacao, 2)
        fatos.append(f"Violência autoprovocada, {_nome(local)}, {ano}: {numero(total)} notificações; "
                     f"taxa de {taxa} por 100 mil habitantes.")
        destaques.append((numero(total), taxa))
    fatos.append("Notificação mede também a capacidade de vigilância, não só a ocorrência.")
    return Resultado(fatos, "SINAN/DATASUS e IBGE (tabela gold_autoprovocada_uf_ano)", destaques)


def rede_atencao(p: Parametros) -> Resultado:
    df = ind.capacidade()
    competencia = str(df["competencia"].iloc[0])
    quando = f"{competencia[4:]}/{competencia[:4]}"
    if p.ano is not None and p.ano != int(competencia[:4]):
        raise ConsultaInvalida(f"A rede de atenção só tem o retrato de {quando}.")
    fatos, destaques = [], []
    for local in p.locais:
        linhas = _filtro(df, local)
        caps = linhas["n_caps"].sum()
        por_100k = numero(caps * 1e5 / linhas["populacao"].sum(), 2)
        leitos = numero(linhas["leitos_saude_mental_sus"].sum())
        frase = (f"Rede de atenção, {_nome(local)}, {quando}: {numero(caps)} CAPS; "
                 f"{por_100k} CAPS por 100 mil habitantes; "
                 f"{leitos} leitos de saúde mental no SUS")
        if local in _nomes_uf():
            r = linhas.iloc[0]
            frase += f"; índice de prioridade {numero(r['indice_prioridade'])} (de 0 a 100)"
        fatos.append(frase + ".")
        destaques.append((numero(caps), leitos))
    return Resultado(fatos, "CNES/DATASUS e IBGE (tabela gold_capacidade_uf)", destaques)


def internacoes(p: Parametros) -> Resultado:
    df = carregar("gold_internacoes_uf_ano")
    ano = _ano(df, p.ano)
    fatos, destaques = [], []
    for local in p.locais:
        linhas = _filtro(df[df["ano"] == ano], local)
        total = linhas["internacoes"].sum()
        taxa = numero(total * 1e5 / linhas["populacao"].sum(), 2)
        fatos.append(f"Internações por transtornos mentais (SUS), {_nome(local)}, {ano}: {numero(total)} "
                     f"internações; taxa de {taxa} por 100 mil habitantes.")
        destaques.append((numero(total), taxa))
    return Resultado(fatos, "SIH/SUS e IBGE (tabela gold_internacoes_uf_ano)", destaques)


FERRAMENTAS: dict[str, tuple[Callable[[Parametros], Resultado], str]] = {
    "suicidio": (suicidio, "número de óbitos ou taxa de suicídio de um local"),
    "ranking_ufs": (ranking_ufs, "quais estados têm as maiores ou menores taxas de suicídio"),
    "notificacoes": (notificacoes, "tentativas de suicídio e lesões autoprovocadas notificadas"),
    "rede_atencao": (rede_atencao, "quantidade de CAPS e de leitos de saúde mental"),
    "internacoes": (internacoes, "internações por transtornos mentais"),
}
