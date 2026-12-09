"""Etapa 6 — API de indicadores e perguntas (``jb ia-api``; documentação em /docs)."""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from janeiro_branco.ia import assistente, consultas
from janeiro_branco.ia.modelo import ModeloIndisponivel, Ollama

log = logging.getLogger("janeiro_branco.ia")
app = FastAPI(title="Mapa da Saúde Mental — indicadores e assistente")


class Pergunta(BaseModel):
    pergunta: str = Field(min_length=3, max_length=500)


def obter_modelo() -> assistente.Modelo:
    return Ollama()


@app.get("/saude")
def saude() -> dict:
    return {"status": "ok"}


@app.get("/indicadores/{tema}")
def indicadores(tema: str, local: str = "Brasil", ano: int | None = None) -> dict:
    """Indicadores sem modelo de linguagem. ``local``: sigla de UF, região ou Brasil."""
    if tema not in consultas.FERRAMENTAS:
        raise HTTPException(404, f"Temas disponíveis: {', '.join(consultas.FERRAMENTAS)}")
    validos = {"Brasil", *consultas.REGIOES, *consultas.reference.SIGLAS}
    if local not in validos:
        raise HTTPException(422, "Local deve ser a sigla de uma UF, uma região ou Brasil.")
    funcao, _ = consultas.FERRAMENTAS[tema]
    try:
        r = funcao(consultas.Parametros(locais=(local,), ano=ano))
    except consultas.ConsultaInvalida as err:
        raise HTTPException(422, str(err)) from err
    return {"fatos": r.fatos, "fonte": r.fonte}


@app.post("/perguntar")
def perguntar(corpo: Pergunta) -> dict:
    inicio = time.perf_counter()
    try:
        r = assistente.responder(corpo.pergunta, obter_modelo())
    except ModeloIndisponivel as err:
        raise HTTPException(503, str(err)) from err
    # registra o que importa para operar, sem guardar o texto da pergunta
    log.info("ferramenta=%s conferida=%s segundos=%.1f", r.ferramenta, r.conferida, time.perf_counter() - inicio)
    return r.dict()
