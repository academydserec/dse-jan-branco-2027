"""Etapa 1 — busca na documentação (o "R" do RAG).

Os documentos são pequenos, então usamos BM25 (busca por palavras), escrito aqui em
poucas linhas: sem banco vetorial, sem baixar modelo de embeddings e fácil de depurar.
Só vale trocar por embeddings se a avaliação mostrar que a busca erra.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from janeiro_branco import config
from janeiro_branco.ia.texto import sem_acento

DOCUMENTOS = (
    "docs/ARQUITETURA.md",
    "docs/DICIONARIO_DADOS.md",
    "analise/README.md",
    "analise/RELATORIO.md",
    "ciencia/MODEL_CARD.md",
)
STOPWORDS = frozenset(
    "a ao aos as com como da das de do dos e ela ele em entre essa esse esta este eu foi ha isso "
    "mais mas me na nas no nos o os ou para pela pelo por qual quais quando quanto que se sem ser "
    "sao seu sua sobre tem um uma voce".split()
)


@dataclass(frozen=True)
class Trecho:
    arquivo: str
    titulo: str
    texto: str

    @property
    def fonte(self) -> str:
        return f"{self.arquivo} › {self.titulo}"


def termos(texto: str) -> list[str]:
    """Palavras relevantes, sem acento e com o plural simples cortado."""
    palavras = re.findall(r"[a-z0-9]+", sem_acento(texto))
    return [p[:-1] if len(p) > 3 and p.endswith("s") else p for p in palavras if p not in STOPWORDS]


def dividir(arquivo: str, markdown: str, limite: int = 900) -> list[Trecho]:
    """Um trecho por título; seções longas são quebradas por parágrafo."""
    trechos: list[Trecho] = []
    titulo, bloco = Path(arquivo).stem, []

    def fechar() -> None:
        atual = ""
        for paragrafo in "\n".join(bloco).split("\n\n"):
            if atual and len(atual) + len(paragrafo) > limite:
                trechos.append(Trecho(arquivo, titulo, atual.strip()))
                atual = ""
            atual += paragrafo[:limite] + "\n\n"
        if atual.strip():
            trechos.append(Trecho(arquivo, titulo, atual.strip()))
        bloco.clear()

    em_codigo = False
    for linha in markdown.splitlines():
        em_codigo ^= linha.startswith("```")
        if not em_codigo and re.match(r"#{1,4} ", linha):
            fechar()
            titulo = linha.lstrip("# ").strip()
        else:
            bloco.append(linha)
    fechar()
    return trechos


class Indice:
    def __init__(self, trechos: list[Trecho], k1: float = 1.5, b: float = 0.75):
        self.trechos, self.k1, self.b = trechos, k1, b
        # o título conta junto: ele costuma dizer do que a seção trata
        self.contagens = [Counter(termos(f"{t.titulo} {t.titulo} {t.texto}")) for t in trechos]
        self.tamanhos = [sum(c.values()) for c in self.contagens]
        self.media = sum(self.tamanhos) / max(len(self.tamanhos), 1)
        presenca = Counter(termo for c in self.contagens for termo in c)
        n = len(trechos)
        self.idf = {t: math.log(1 + (n - df + 0.5) / (df + 0.5)) for t, df in presenca.items()}

    def buscar(self, pergunta: str, k: int = 3) -> list[tuple[Trecho, float]]:
        consulta = set(termos(pergunta))
        pontos = []
        for trecho, contagem, tamanho in zip(self.trechos, self.contagens, self.tamanhos, strict=True):
            norma = self.k1 * (1 - self.b + self.b * tamanho / self.media)
            score = sum(
                self.idf[t] * contagem[t] * (self.k1 + 1) / (contagem[t] + norma)
                for t in consulta if t in contagem
            )
            if score > 0:
                pontos.append((trecho, score))
        return sorted(pontos, key=lambda p: p[1], reverse=True)[:k]


@lru_cache(maxsize=1)
def indice_padrao() -> Indice:
    trechos = []
    for nome in DOCUMENTOS:
        caminho = config.PROJECT_ROOT / nome
        if caminho.exists():
            trechos += dividir(nome, caminho.read_text(encoding="utf-8"))
    if not trechos:
        raise FileNotFoundError("Nenhum documento encontrado para indexar.")
    return Indice(trechos)


def buscar(pergunta: str, k: int = 3) -> list[tuple[Trecho, float]]:
    return indice_padrao().buscar(pergunta, k)
