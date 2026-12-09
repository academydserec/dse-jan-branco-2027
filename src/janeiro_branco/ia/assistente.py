"""Etapa 3 — o assistente: proteção -> escolha da ferramenta -> resposta -> conferência.

Desenho pensado para modelos pequenos, que erram mais:

1. o modelo só **escolhe** a ferramenta, entre opções fechadas (saída estruturada);
2. local e ano são extraídos por código;
3. o modelo redige usando apenas os fatos recebidos;
4. todo número da resposta é conferido contra os fatos. Se aparecer um que não está lá,
   a redação é descartada e os fatos são entregues como estão.

A conferência pega número inventado, mas não pega número certo atribuído ao lugar errado.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Protocol

from janeiro_branco.ia import busca, consultas, seguranca

DOCUMENTACAO, FORA = "documentacao", "fora_de_escopo"
NAO_SEI = ("Não encontrei isso nos dados do projeto. Posso responder sobre suicídio, notificações de "
           "violência autoprovocada, internações, CAPS e leitos por UF, e sobre a metodologia.")

SISTEMA_ESCOLHA = """Você classifica perguntas sobre saúde mental no Brasil. Escolha uma opção:
{opcoes}
- documentacao: perguntas sobre ESTE projeto: como os números são calculados, o que significa uma
  coluna ou tabela, metodologia, limitações, etapas do pipeline de dados e modelos de previsão
- fora_de_escopo: assuntos sem relação com saúde mental nem com o projeto

Exemplos:
"Qual a diferença de suicídios entre Bahia e Goiás?" -> suicidio
"De onde vêm os dados de população?" -> documentacao
"Para que serve a camada silver?" -> documentacao
"O modelo de previsão tem algum viés?" -> documentacao
"Me indique um filme" -> fora_de_escopo
Responda só com o JSON."""

SISTEMA_RESPOSTA = """Você é o assistente do Mapa da Saúde Mental no Brasil.
Responda em português, em frases completas que citem o local, o ano e a unidade, em no máximo 4 frases.
Se receber uma lista, repita a lista com os valores.
Use SOMENTE as informações abaixo. Copie os números exatamente como estão, sem calcular,
arredondar ou estimar. Se a informação não responder à pergunta, diga que não sabe.
Não explique causas e não cite meios ou métodos de autolesão.

INFORMAÇÕES:
{contexto}"""


class Modelo(Protocol):
    def gerar(self, sistema: str, pergunta: str) -> str: ...
    def escolher(self, sistema: str, pergunta: str, opcoes: list[str]) -> str: ...


@dataclass
class Resposta:
    texto: str
    ferramenta: str
    fontes: list[str] = field(default_factory=list)
    conferida: bool = True  # False: a redação do modelo foi descartada

    def dict(self) -> dict:
        return asdict(self)


def numeros(texto: str) -> set[float]:
    """Números no formato brasileiro: '16.262' -> 16262.0; '8,40' -> 8.4."""
    achados = re.findall(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?", texto)
    saida = set()
    for n in achados:
        if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", n):
            n = n.replace(".", "")
        saida.add(float(n.replace(",", ".")))
    return saida


def numeros_conferem(resposta: str, *permitidos: str) -> bool:
    sem_marcadores = re.sub(r"(?m)^\s*\d{1,2}[.)]\s+", "", resposta)  # "1. " de listas
    base = set().union(*(numeros(t) for t in permitidos))
    return numeros(sem_marcadores) <= base


def escolher_ferramenta(pergunta: str, modelo: Modelo) -> str:
    opcoes = "\n".join(f"- {nome}: {desc}" for nome, (_, desc) in consultas.FERRAMENTAS.items())
    nomes = [*consultas.FERRAMENTAS, DOCUMENTACAO, FORA]
    escolha = modelo.escolher(SISTEMA_ESCOLHA.format(opcoes=opcoes), pergunta, nomes)
    return escolha if escolha in nomes else FORA


def responder(pergunta: str, modelo: Modelo) -> Resposta:
    alerta = seguranca.verificar_pergunta(pergunta)
    if alerta:
        texto = seguranca.RESPOSTA_CRISE if alerta == "crise" else seguranca.RESPOSTA_METODO
        return Resposta(texto, ferramenta=f"seguranca_{alerta}")

    ferramenta = escolher_ferramenta(pergunta, modelo)
    if ferramenta == FORA:
        return Resposta(NAO_SEI, ferramenta=FORA)

    if ferramenta == DOCUMENTACAO:
        achados = busca.buscar(pergunta, k=3)
        if not achados:
            return Resposta(NAO_SEI, ferramenta=ferramenta)
        contexto = "\n\n".join(f"[{t.fonte}]\n{t.texto}" for t, _ in achados)
        fontes = [t.fonte for t, _ in achados]
        reserva = "Veja a documentação indicada nas fontes."
    else:
        funcao, _ = consultas.FERRAMENTAS[ferramenta]
        try:
            resultado = funcao(consultas.extrair_parametros(pergunta))
        except consultas.ConsultaInvalida as err:
            return Resposta(str(err), ferramenta=ferramenta)
        contexto = reserva = "\n".join(resultado.fatos)
        fontes = [resultado.fonte]

    texto = modelo.gerar(SISTEMA_RESPOSTA.format(contexto=contexto), pergunta)
    conferida = bool(texto) and numeros_conferem(texto, contexto, pergunta, "100 mil") \
        and seguranca.resposta_segura(texto)
    if not conferida:
        texto = reserva
    if ferramenta in ("suicidio", "ranking_ufs", "notificacoes"):
        texto += f"\n\n{seguranca.APOIO}"
    return Resposta(texto, ferramenta, fontes, conferida)
