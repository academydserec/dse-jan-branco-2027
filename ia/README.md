# Passo a passo: assistente local com um modelo pequeno (SLM)

Você vai construir um assistente que responde perguntas sobre os indicadores e a metodologia do projeto,
rodando **na sua máquina** com o [Ollama](https://ollama.com): sem chave de API, sem custo por pergunta e
sem enviar a pergunta para fora do computador.

## Preparação

1. Instale o Python 3.11 ou mais novo e o [Ollama](https://ollama.com/download).
2. Baixe o modelo (cerca de 4,7 GB):

```bash
ollama pull qwen2.5:7b
```

3. Instale o projeto:

```bash
git clone -b engenharia-ia https://github.com/academydserec/dse-jan-branco-2027.git
cd dse-jan-branco-2027
python -m venv .venv
source .venv/bin/activate        # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -e ".[ia,dev]"
```

Os dados já vêm no repositório (`analise/dados`): não é preciso rodar o pipeline.

4. Teste:

```bash
jb ia-perguntar "Quantos CAPS existem no Piauí?"
```

A primeira pergunta demora mais, porque o modelo é carregado na memória.

### Máquina mais modesta

O projeto foi testado com `qwen2.5:7b` em um notebook com 16 GB de RAM e GPU de 6 GB (cerca de 8 segundos
por pergunta). Com menos memória, experimente um modelo menor, como `qwen2.5:3b` ou `llama3.2:3b`
(ainda não avaliados aqui), e compare com `jb ia-avaliar --com-modelo`:

```bash
ollama pull qwen2.5:3b
JB_MODELO=qwen2.5:3b jb ia-avaliar --com-modelo    # PowerShell: $env:JB_MODELO="qwen2.5:3b"
```

## Como funciona

```
pergunta ─► proteção (regras) ─► modelo escolhe a ferramenta ─┬─► consulta aos dados ─┐
                │                                             └─► busca nos documentos ┤
                └─► resposta de apoio (sem modelo)                                     ▼
                                                    modelo redige ─► conferência dos números ─► resposta + fonte
```

Um modelo pequeno erra mais que um grande. Por isso ele faz só duas coisas (escolher e redigir), e o
restante é código que dá para testar.

## As seis etapas

Faça na ordem. Cada uma funciona sozinha; da 1 à 3 você já tem o que mostrar.

| Etapa | Arquivo (`src/janeiro_branco/ia/`) | O que você aprende | Precisa do Ollama? |
|---|---|---|---|
| 1. Busca na documentação | `busca.py` | dividir documentos em trechos e recuperar com BM25 | não |
| 2. Ferramentas sobre os dados | `consultas.py` | expor dados agregados como funções; extrair local e ano com código | não |
| 3. Assistente | `modelo.py`, `assistente.py` | saída estruturada, prompt com contexto e conferência da resposta | sim |
| 4. Proteções | `seguranca.py` | responder a pedidos de ajuda e recusar o que não deve ser dito | não |
| 5. Avaliação | `avaliacao.py`, `ia/avaliacao/perguntas.json` | medir acertos, comparar modelos e prompts | parte |
| 6. Entrega | `api.py`, `ia/app.py` | API com FastAPI e conversa com Streamlit | sim, para perguntar |

Para experimentar cada peça:

```bash
python -c "from janeiro_branco.ia import busca; [print(t.fonte) for t, _ in busca.buscar('taxa padronizada')]"
jb ia-avaliar                 # proteções, local/ano e busca (sem modelo)
jb ia-avaliar --com-modelo    # escolha da ferramenta e resposta final
jb ia-chat                    # http://localhost:8501
jb ia-api                     # http://127.0.0.1:8000/docs
pytest tests/test_ia.py       # não precisa do Ollama
```

## Avaliação: leia o número com cuidado

Com `qwen2.5:7b`, as 15 perguntas que passam pelo modelo foram respondidas corretamente. O prompt foi
ajustado olhando para elas, então esse resultado é otimista. Antes de confiar, acrescente perguntas suas ao
arquivo `ia/avaliacao/perguntas.json` **sem mexer no prompt** e meça de novo.

## Limites e cuidados

* **Não é um serviço de apoio emocional.** A detecção de crise usa uma lista de expressões e deixa passar
  formas diferentes de pedir ajuda. Em caso de necessidade, CVV: **188**.
* A conferência pega número inventado, mas não número certo atribuído ao lugar errado.
* O assistente consulta só dados agregados. Não ligue os microdados de `ciencia/dados` a ele.
* A API escuta apenas em `127.0.0.1` e não tem autenticação: não a exponha na internet como está.

## Desafios para o seu portfólio

1. **Ranking de internações:** "Qual estado teve mais internações?" ainda não é respondido, porque o ranking
   só cobre suicídio. Crie a ferramenta e as perguntas de avaliação.
2. Compare dois ou três modelos e publique a tabela de acertos e tempo.
3. Troque o BM25 por embeddings do Ollama e prove, com a avaliação, se melhorou.
4. Faça o assistente lembrar o local da pergunta anterior ("e em 2022?").
5. Amplie as proteções com mais formas de pedir ajuda, com um teste para cada uma.
