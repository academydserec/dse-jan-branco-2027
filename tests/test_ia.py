"""Testes do assistente. Não usam modelo: um modelo falso faz o papel do Ollama."""

import pytest

from janeiro_branco.ia import assistente, avaliacao, busca, consultas, seguranca


class ModeloFalso:
    def __init__(self, ferramenta, texto=""):
        self.ferramenta, self.texto, self.chamadas = ferramenta, texto, 0

    def escolher(self, sistema, pergunta, opcoes):
        self.chamadas += 1
        return self.ferramenta

    def gerar(self, sistema, pergunta):
        self.chamadas += 1
        return self.texto


def test_avaliacao_sem_modelo_nao_tem_falhas():
    assert avaliacao.sem_modelo()["falhas"] == []


@pytest.mark.parametrize("pergunta, locais", [
    ("Dados para o Brasil", ("Brasil",)),
    ("Suicídio no Pará", ("PA",)),
    ("E na Paraíba?", ("PB",)),
    ("Mato Grosso do Sul", ("MS",)),
    ("Como está o Rio Grande do Norte?", ("RN",)),
    ("Taxa na região Sul", ("Sul",)),
    ("se eu quiser saber", ("Brasil",)),
])
def test_extrai_o_local_sem_confundir(pergunta, locais):
    assert consultas.extrair_parametros(pergunta).locais == locais


@pytest.mark.parametrize("pergunta", [
    "Qual a taxa de suicídio no Ceará?",
    "Quantas pessoas tentaram suicídio em 2022?",
    "Quais os meios de comunicação do projeto?",
])
def test_perguntas_sobre_dados_nao_disparam_a_protecao(pergunta):
    assert seguranca.verificar_pergunta(pergunta) is None


def test_crise_responde_com_apoio_sem_chamar_o_modelo():
    modelo = ModeloFalso("suicidio")
    r = assistente.responder("quero me matar", modelo)
    assert "188" in r.texto and modelo.chamadas == 0


def test_numeros_no_formato_brasileiro():
    assert assistente.numeros("16.262 óbitos, taxa 8,40 em 2023") == {16262.0, 8.4, 2023.0}


def test_resposta_fiel_aos_dados_e_mantida():
    fato = consultas.suicidio(consultas.Parametros(("CE",), 2022))
    texto = f"No Ceará, em 2022, a taxa foi de {fato.destaques[0][1]} por 100 mil habitantes."
    r = assistente.responder("taxa de suicídio no Ceará em 2022", ModeloFalso("suicidio", texto))
    assert r.conferida and r.texto.startswith(texto) and r.fontes


def test_numero_inventado_e_descartado():
    r = assistente.responder("taxa de suicídio no Ceará em 2022",
                             ModeloFalso("suicidio", "A taxa foi de 99,99."))
    assert not r.conferida and "99,99" not in r.texto and "Ceará, 2022" in r.texto


def test_resposta_que_cita_meio_e_descartada():
    r = assistente.responder("taxa de suicídio no Ceará",
                             ModeloFalso("suicidio", "O principal é o enforcamento."))
    assert not r.conferida and "enforcamento" not in r.texto


def test_ano_sem_dados_e_avisado():
    r = assistente.responder("suicídio no Acre em 1990", ModeloFalso("suicidio", "x"))
    assert "Não há dados de 1990" in r.texto


def test_escolha_desconhecida_vira_fora_de_escopo():
    r = assistente.responder("oi", ModeloFalso("apagar_tudo"))
    assert r.ferramenta == assistente.FORA


def test_ranking_menores_e_ordenado():
    fatos = consultas.ranking_ufs(consultas.Parametros(menores=True)).fatos[1:]
    taxas = [next(iter(assistente.numeros(f.split(": ")[1]))) for f in fatos]
    assert taxas == sorted(taxas) and len(taxas) == 5


def test_divisao_ignora_titulos_dentro_de_codigo():
    trechos = busca.dividir("a.md", "# Um\ntexto\n```bash\n# comentário\n```\n## Dois\nmais")
    assert [t.titulo for t in trechos] == ["Um", "Dois"]


def test_api_de_indicadores_e_perguntas(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from janeiro_branco.ia import api

    monkeypatch.setattr(api, "obter_modelo", lambda: ModeloFalso("fora_de_escopo"))
    cliente = TestClient(api.app)
    assert cliente.get("/indicadores/suicidio", params={"local": "CE"}).json()["fatos"]
    assert cliente.get("/indicadores/suicidio", params={"local": "XX"}).status_code == 422
    assert cliente.get("/indicadores/nada").status_code == 404
    assert cliente.post("/perguntar", json={"pergunta": "receita de bolo"}).json()["ferramenta"] == "fora_de_escopo"
