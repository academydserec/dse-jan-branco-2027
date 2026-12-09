"""Cliente mínimo do Ollama (https://ollama.com), o modelo pequeno que roda na sua máquina.

Variáveis de ambiente:
    JB_MODELO      modelo a usar (padrão: qwen2.5:7b)
    JB_OLLAMA_URL  endereço do Ollama (padrão: http://localhost:11434)
"""

from __future__ import annotations

import json
import os

import requests

MODELO_PADRAO = "qwen2.5:7b"


class ModeloIndisponivel(RuntimeError):
    pass


class Ollama:
    def __init__(self, modelo: str | None = None, url: str | None = None, timeout: int = 600):
        self.modelo = modelo or os.environ.get("JB_MODELO", MODELO_PADRAO)
        self.url = (url or os.environ.get("JB_OLLAMA_URL", "http://localhost:11434")).rstrip("/")
        self.timeout = timeout

    def gerar(self, sistema: str, pergunta: str, esquema: dict | None = None) -> str:
        corpo = {
            "model": self.modelo,
            "stream": False,
            "keep_alive": "10m",
            "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 400},
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": pergunta}],
        }
        if esquema:
            corpo["format"] = esquema  # saída estruturada: o Ollama força este JSON
        try:
            r = requests.post(f"{self.url}/api/chat", json=corpo, timeout=self.timeout)
        except requests.ConnectionError as err:
            raise ModeloIndisponivel(
                f"O Ollama não respondeu em {self.url}. Abra o aplicativo Ollama ou rode `ollama serve`."
            ) from err
        except requests.Timeout as err:
            raise ModeloIndisponivel("O modelo demorou demais. Tente um modelo menor (JB_MODELO).") from err
        if r.status_code == 404:
            raise ModeloIndisponivel(f"Modelo '{self.modelo}' não instalado. Rode: ollama pull {self.modelo}")
        r.raise_for_status()
        return r.json()["message"]["content"].strip()

    def escolher(self, sistema: str, pergunta: str, opcoes: list[str]) -> str:
        """Força o modelo a devolver uma das opções."""
        esquema = {
            "type": "object",
            "properties": {"ferramenta": {"type": "string", "enum": opcoes}},
            "required": ["ferramenta"],
        }
        saida = self.gerar(sistema, pergunta, esquema)
        try:
            return json.loads(saida)["ferramenta"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return ""
