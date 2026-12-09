# Engenharia de IA — Assistente do Mapa da Saúde Mental

> **Se você ou alguém próximo precisa de apoio: CVV — ligue 188** (24h, gratuito) ou acesse cvv.org.br.

Para quem quer trabalhar como **engenheiro(a) de IA**. Você constrói um assistente que responde perguntas
sobre saúde mental no Brasil usando um **modelo pequeno rodando na sua máquina** ([Ollama](https://ollama.com)):
sem chave de API e sem custo por pergunta. Os dados já vêm prontos na branch.

## O que você vai construir

- busca na documentação do projeto (RAG);
- ferramentas que consultam os indicadores agregados, com a fonte de cada resposta;
- conferência dos números que o modelo escreve;
- proteções para um tema sensível;
- avaliação que mede se o assistente acerta;
- API e conversa no navegador.

## Começo rápido

```bash
git clone -b engenharia-ia https://github.com/academydserec/dse-jan-branco-2027.git
cd dse-jan-branco-2027
python -m venv .venv
source .venv/bin/activate        # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -e ".[ia,dev]"
ollama pull qwen2.5:7b
jb ia-chat
```

## Passo a passo completo

➡️ **[ia/README.md](ia/README.md)**: as seis etapas, o que aprender em cada uma, como avaliar e
desafios para ir além.

Os outros projetos do repositório (engenharia, análise e ciência de dados) estão descritos na
[`main`](https://github.com/academydserec/dse-jan-branco-2027).

## Comunicação responsável

O assistente segue as recomendações da OMS: não informa meios ou métodos e oferece canais de ajuda.
Ele é um exercício de portfólio, **não um serviço de apoio emocional**.
