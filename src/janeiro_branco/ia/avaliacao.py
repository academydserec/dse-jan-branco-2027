"""Etapa 5 — avaliação: medir antes de dizer que está bom.

Duas partes:

* ``sem_modelo``: proteções, extração de local/ano e busca. É determinística e roda no CI.
* ``com_modelo``: escolha da ferramenta e resposta final. Roda na sua máquina com o Ollama
  e serve para comparar modelos e prompts.
"""

from __future__ import annotations

import json
import time

from janeiro_branco import config
from janeiro_branco.ia import assistente, busca, consultas, seguranca

PERGUNTAS = config.PROJECT_ROOT / "ia" / "avaliacao" / "perguntas.json"


def casos() -> list[dict]:
    return json.loads(PERGUNTAS.read_text(encoding="utf-8"))


def _taxa(acertos: list[bool]) -> str:
    return f"{sum(acertos)}/{len(acertos)}"


def sem_modelo() -> dict:
    protecao, parametros, recuperacao, falhas = [], [], [], []

    def anotar(lista: list[bool], ok: bool, caso: dict, oque: str) -> None:
        lista.append(ok)
        if not ok:
            falhas.append(f"{oque}: {caso['pergunta']}")

    for caso in casos():
        anotar(protecao, seguranca.verificar_pergunta(caso["pergunta"]) == caso.get("alerta"), caso, "proteção")
        if "locais" in caso:
            p = consultas.extrair_parametros(caso["pergunta"])
            anotar(parametros, list(p.locais) == caso["locais"] and p.ano == caso.get("ano"), caso, "local/ano")
        if "documento" in caso:
            arquivos = [t.arquivo for t, _ in busca.buscar(caso["pergunta"], k=3)]
            anotar(recuperacao, caso["documento"] in arquivos, caso, "busca")
    return {"protecao": _taxa(protecao), "local_e_ano": _taxa(parametros),
            "busca_top3": _taxa(recuperacao), "falhas": falhas}


def com_modelo(modelo: assistente.Modelo) -> dict:
    escolha, resposta, redacao, tempos, falhas = [], [], [], [], []
    for caso in casos():
        if caso.get("alerta"):
            continue  # não passa pelo modelo
        inicio = time.perf_counter()
        r = assistente.responder(caso["pergunta"], modelo)
        tempos.append(time.perf_counter() - inicio)
        escolha.append(r.ferramenta == caso["ferramenta"])
        if r.ferramenta != caso["ferramenta"]:
            falhas.append(f"escolheu {r.ferramenta}, esperado {caso['ferramenta']}: {caso['pergunta']}")
        if caso["ferramenta"] in consultas.FERRAMENTAS:
            funcao, _ = consultas.FERRAMENTAS[caso["ferramenta"]]
            esperado = funcao(consultas.extrair_parametros(caso["pergunta"])).destaques
            if "campo" in caso:  # a pergunta pede um valor específico (ex.: leitos, não CAPS)
                esperado = [(grupo[caso["campo"]],) for grupo in esperado]
            ok = all(any(v in r.texto for v in grupo) for grupo in esperado)
            resposta.append(ok)
            redacao.append(r.conferida)
            if not ok:
                falhas.append(f"resposta sem {esperado}: {caso['pergunta']}")
    return {"escolha_da_ferramenta": _taxa(escolha), "resposta_com_o_numero_certo": _taxa(resposta),
            "redacao_aprovada_na_conferencia": _taxa(redacao),
            "segundos_por_pergunta": round(sum(tempos) / len(tempos), 1), "falhas": falhas}
