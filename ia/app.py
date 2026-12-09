"""Conversa com o assistente (``jb ia-chat``). Roda só na sua máquina, com o Ollama."""

from __future__ import annotations

import streamlit as st

from janeiro_branco.ia import assistente, seguranca
from janeiro_branco.ia.modelo import ModeloIndisponivel, Ollama

st.set_page_config(page_title="Assistente — Mapa da Saúde Mental", page_icon="🤍")
st.title("Assistente do Mapa da Saúde Mental")
modelo = Ollama()
st.caption(f"Modelo local: {modelo.modelo}. Responde sobre os dados e a metodologia do projeto. "
           "Pode errar: confira a fonte.")
st.info(seguranca.APOIO)

historico = st.session_state.setdefault("historico", [])


def mostrar(item: dict) -> None:
    with st.chat_message(item["papel"]):
        st.markdown(item["texto"].replace("\n", "  \n"))
        if item.get("fontes"):
            st.caption("Fontes: " + " | ".join(item["fontes"]))


for item in historico:
    mostrar(item)

if pergunta := st.chat_input("Ex.: Qual a taxa de suicídio no Ceará em 2022?"):
    historico.append({"papel": "user", "texto": pergunta})
    mostrar(historico[-1])
    try:
        with st.spinner("Consultando..."):
            r = assistente.responder(pergunta, modelo)
        historico.append({"papel": "assistant", "texto": r.texto, "fontes": r.fontes})
        mostrar(historico[-1])
    except ModeloIndisponivel as err:
        st.error(str(err))
