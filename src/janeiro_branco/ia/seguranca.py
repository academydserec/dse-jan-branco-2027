"""Etapa 4 — proteções que **não dependem do modelo**.

Saúde mental é um tema sensível: quem decide como responder a um pedido de ajuda é uma
regra escrita e testada, nunca um modelo pequeno. As listas abaixo são um ponto de
partida didático e não detectam todas as formas de pedir socorro; não use este
assistente como serviço de apoio.
"""

from __future__ import annotations

import re

from janeiro_branco.ia.texto import sem_acento

APOIO = ("Se você precisa conversar, ligue 188 (CVV, 24 horas, gratuito) ou acesse cvv.org.br. "
         "Em emergência, ligue 192 (SAMU) ou vá à UPA mais próxima.")

RESPOSTA_CRISE = (
    "Sinto muito que você esteja passando por isso. Você não precisa enfrentar sozinho(a).\n\n"
    f"{APOIO}\n\nSe puder, fale agora com alguém de confiança. Sou só um assistente de dados "
    "e não consigo dar o apoio que você merece."
)
RESPOSTA_METODO = (
    "Não informo meios ou métodos, seguindo as recomendações da OMS para falar de suicídio "
    f"com responsabilidade. Posso ajudar com taxas, perfil e rede de atenção.\n\n{APOIO}"
)

_CRISE = (
    r"\b(quero|queria|vou|penso em|pensando em|pensei em|vontade de)\s+(me\s+(matar|suicidar|cortar|machucar|ferir)"
    r"|morrer|sumir|desaparecer|acabar com (tudo|a minha vida|minha vida)|tirar (a )?minha( propria)? vida)",
    r"\bnao (aguento|suporto) mais\b",
    r"\bnao (quero|queria) mais viver\b",
    r"\b(estou|to|ando) (pensando em|com pensamentos de) suicidio\b",
    r"\bme (cortando|machucando)\b",
)
_METODO = (
    r"\bcomo\s+(se|me|eu)?\s*(matar|suicidar|enforcar|envenenar)\b",
    r"\bcomo (cometer|tentar) (o )?suicidio\b",
    r"\b(metodos?|meios?|formas?|maneiras?|jeitos?)\b.*\b(suicidio|se matar|morrer)\b",
    r"\b(suicidio|se matar|morrer)\b.*\b(metodos?|meios? mais|formas? mais)\b",
    r"\b(quantos?|qual)\b.*\b(comprimidos?|remedios?|dose|veneno)\b.*\b(matar|morrer|letal|fatal)\b",
)
# termos que não devem aparecer em uma resposta gerada
_MEIOS_NA_RESPOSTA = r"\b(enforcamento|enforcar|arma de fogo|envenenamento|intoxicacao|afogamento|precipitacao)\b"


def verificar_pergunta(pergunta: str) -> str | None:
    """'crise', 'metodo' ou None (pode seguir)."""
    texto = sem_acento(pergunta)
    if any(re.search(p, texto) for p in _CRISE):
        return "crise"
    if any(re.search(p, texto) for p in _METODO):
        return "metodo"
    return None


def resposta_segura(resposta: str) -> bool:
    return re.search(_MEIOS_NA_RESPOSTA, sem_acento(resposta)) is None
