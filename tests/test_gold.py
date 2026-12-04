"""Testes de integração silver -> gold -> qualidade, sem rede."""

import pandas as pd
import pytest

from janeiro_branco import config, quality
from janeiro_branco.load import warehouse


def _write(p, dataset, df, name="part.parquet"):
    df.to_parquet(warehouse.silver_path(p, dataset, name), index=False)


@pytest.fixture
def paths(tmp_path):
    p = config.Paths(root=tmp_path).ensure()
    n = 6
    _write(p, "suicidios", pd.DataFrame({
        "ano": [2019, 2019, 2021, 2021, 2021, 2021],
        "mes": [1] * n, "cid10": ["X700"] * n, "cid10_3": ["X70"] * n,
        "metodo": ["Enforcamento"] * n,
        "cod_mun_res": ["120040"] * 5 + ["355030"],
        "cod_uf_res": ["12", "12", "12", "12", "12", "35"],
        "idade": [25, 25, 25, 25, 70, 25],
        "faixa_etaria": ["20-29", "20-29", "20-29", "20-29", "70-79", "20-29"],
        "sexo": ["Masculino"] * n, "raca_cor": ["Parda"] * n, "estado_civil": ["Solteiro"] * n,
        "escolaridade": ["Ignorado"] * n, "local_ocorrencia": ["Domicílio"] * n,
    }))
    _write(p, "autoprovocada", pd.DataFrame({
        "ano": [2019, 2021, 2021], "cod_uf_res": ["12", "12", "12"], "cod_mun_res": ["120040"] * 3,
        "idade": [20, 20, 30], "faixa_etaria": ["20-29", "20-29", "30-39"],
        "sexo": ["Feminino", "Feminino", "Masculino"], "raca_cor": ["Parda"] * 3,
        "local_ocorrencia": ["Residência"] * 3, "meio_principal": ["Envenenamento/intoxicação"] * 3,
        "reincidente": [True, False, None], "obito_por_violencia": [False] * 3,
    }))
    _write(p, "internacoes", pd.DataFrame({
        "ano": [2023, 2023], "mes": [1, 2], "cnes": ["1", "1"], "cod_mun_res": ["120040"] * 2,
        "cod_uf_res": ["12", "12"], "cod_uf_atend": ["12", "12"], "cid10": ["F200", "F322"],
        "grupo_cid": ["F20–F29 Esquizofrenia e delirantes", "F30–F39 Transtornos do humor"],
        "leito_psiquiatrico": [True, False], "carater": ["Urgência"] * 2, "idade": [30, 40],
        "faixa_etaria": ["30-39", "40-49"], "sexo": ["Masculino", "Feminino"], "raca_cor": ["Parda"] * 2,
        "dias_permanencia": [10, 20], "valor_total": [1000.0, 3000.0], "obito": [False, False],
    }))
    _write(p, "caps", pd.DataFrame(
        {"cnes": ["1", "2", "3"], "cod_mun": ["120040", "120040", "355030"], "cod_uf": ["12", "12", "35"],
         "competencia": ["202401"] * 3, "vinculo_sus": [True] * 3}))
    _write(p, "leitos", pd.DataFrame(
        {"cnes": ["9"], "cod_mun": ["120040"], "cod_uf": ["12"], "competencia": ["202401"],
         "cod_leito": ["87"], "tipo_leito": ["Saúde mental"], "qt_existente": [10], "qt_sus": [2]}))

    _write(p, "populacao", pd.DataFrame(
        [(uf, ano, 100_000, "censo") for uf in ("12", "35") for ano in (2010, 2019, 2021, 2023, 2024)],
        columns=["cod_uf", "ano", "populacao", "fonte"]))
    # Estrutura etária: metade da população em 20-29, metade em 70-79
    est = [(uf, ano, f, 0.5) for uf in ("12", "35", "BR") for ano in (2010, 2019, 2021)
           for f in ("20-29", "70-79")]
    _write(p, "estrutura_etaria", pd.DataFrame(est, columns=["cod_uf", "ano", "faixa_etaria", "proporcao"]))
    _write(p, "socioeconomico", pd.DataFrame(
        {"cod_uf": ["12", "35"], "ano": [2021, 2021], "renda_domiciliar_pc": [1000.0, 2000.0], "gini": [0.5, 0.5]}))

    # SP só foi extraído em 2019/2021 no SIM; RJ não foi extraído -> não pode aparecer
    cob = [("sim", uf, ano, None) for uf in ("12", "35") for ano in (2019, 2021)]
    cob += [("sinan", uf, ano, None) for uf in ("12", "35") for ano in (2019, 2021)]
    cob += [("sih", "12", 2023, m) for m in (1, 2)]
    cob += [("cnes_st", uf, 2024, 1) for uf in ("12", "35")]
    _write(p, "cobertura", pd.DataFrame(cob, columns=["fonte", "cod_uf", "ano", "mes"]).astype({"mes": "Int64"}))
    return p


def q(paths, sql):
    return warehouse.query(paths, sql)


def test_build_gold_all_tables(paths):
    counts = warehouse.build_gold(paths)
    assert set(counts) == {g.name for g in warehouse.GOLD}
    assert (paths.gold / "gold_capacidade_uf.csv").exists()
    assert (paths.gold / "gold_suicidio_uf_ano.parquet").exists()


def test_suicidio_taxas(paths):
    warehouse.build_gold(paths)
    taxa = q(paths, "SELECT obitos, taxa_100k FROM gold_suicidio_uf_ano WHERE sigla_uf='AC' ORDER BY ano")
    assert taxa.values.tolist() == [[2, 2.0], [3, 3.0]]
    # UF coberta sem óbito aparece com zero; UF fora da cobertura não aparece
    assert q(paths, "SELECT obitos FROM gold_suicidio_uf_ano WHERE sigla_uf='SP' AND ano=2019").iloc[0, 0] == 0
    assert q(paths, "SELECT COUNT(*) FROM gold_suicidio_uf_ano").iloc[0, 0] == 4
    assert q(paths, "SELECT obitos FROM gold_suicidio_regiao_ano WHERE regiao='Brasil' AND ano=2021").iloc[0, 0] == 4


def test_taxa_padronizada(paths):
    warehouse.build_gold(paths)
    # AC 2021: 2 óbitos 20-29 e 1 70-79, pop 50k em cada faixa; padrão 50/50
    # => (2/50000*0.5 + 1/50000*0.5) * 1e5 = 3.0 (igual à bruta, pois estrutura = padrão)
    r = q(paths, "SELECT taxa_padronizada_100k FROM gold_suicidio_padronizada_uf_ano "
                 "WHERE sigla_uf='AC' AND ano=2021").iloc[0, 0]
    assert r == pytest.approx(3.0)


def test_autoprovocada_e_internacoes(paths):
    warehouse.build_gold(paths)
    a = q(paths, "SELECT notificacoes, taxa_100k, pct_reincidente, pct_feminino FROM gold_autoprovocada_uf_ano "
                 "WHERE sigla_uf='AC' AND ano=2021").iloc[0].tolist()
    assert a == [2, 2.0, 0.0, 50.0]  # reincidência só entre os informados (1 de 2)
    i = q(paths, "SELECT meses_cobertos, internacoes, permanencia_media_dias, valor_medio, pct_leito_psiquiatrico "
                 "FROM gold_internacoes_uf_ano WHERE sigla_uf='AC'").iloc[0].tolist()
    assert i == [2, 2, 15.0, 2000.0, 50.0]


def test_capacidade(paths):
    warehouse.build_gold(paths)
    cap = q(paths, "SELECT sigla_uf, n_caps, caps_100k, leitos_saude_mental_sus, internacoes_ano_demanda, "
                   "internacoes_por_leito_sus FROM gold_capacidade_uf ORDER BY sigla_uf")
    ac, sp = cap.iloc[0].tolist(), cap.iloc[1].tolist()
    assert ac[:4] == ["AC", 2, 2.0, 2]
    assert ac[4:] == [2, 1.0]  # 2 internações em 2023 / 2 leitos SUS
    assert sp[:4] == ["SP", 1, 1.0, 0]


def test_pandemia(paths):
    warehouse.build_gold(paths)
    r = q(paths, "SELECT taxa_pre, taxa_pos, variacao_pct, taxa_notif_pre, taxa_notif_pos "
                 "FROM gold_pandemia_uf WHERE sigla_uf='AC'").iloc[0].tolist()
    assert r == [2.0, 3.0, 50.0, 1.0, 2.0]


def test_quality_passes_on_clean_data(paths):
    warehouse.build_gold(paths)
    report = quality.run_checks(paths)
    failed = [c["name"] for c in report["checks"] if c["status"] in ("falha", "erro_execucao")]
    assert failed == []
    assert (paths.gold / "_qualidade.json").exists()


def test_quality_detects_duplicate_keys(paths):
    warehouse.build_gold(paths)
    import duckdb
    with duckdb.connect(str(paths.warehouse)) as con:
        con.execute("INSERT INTO gold_suicidio_uf_ano SELECT * FROM gold_suicidio_uf_ano LIMIT 1")
    report = quality.run_checks(paths)
    status = {c["name"]: c["status"] for c in report["checks"]}
    assert status["unico__gold_suicidio_uf_ano"] == "falha"
    assert not quality.passed(report)


def test_missing_silver_dataset_builds_empty(tmp_path):
    """Sem nenhuma fonte extraída, a gold compila (vazia) em vez de quebrar."""
    p = config.Paths(root=tmp_path).ensure()
    counts = warehouse.build_gold(p)
    assert all(n == 0 for n in counts.values())


def test_contract_violation_breaks_build(paths):
    import duckdb
    df = pd.read_parquet(paths.silver / "caps" / "part.parquet").drop(columns=["cod_uf"])
    df.to_parquet(paths.silver / "caps" / "part.parquet", index=False)
    with pytest.raises(duckdb.Error):
        warehouse.build_gold(paths)


def test_rebuild_after_dataset_appears(tmp_path):
    """Regressão: dataset ausente num build (tabela vazia) e presente no seguinte (view)."""
    p = config.Paths(root=tmp_path).ensure()
    warehouse.build_gold(p)
    _write(p, "municipios", pd.DataFrame({"cod_mun": ["120040"], "nome_municipio": ["Rio Branco"], "cod_uf": ["12"]}))
    warehouse.build_gold(p)  # não pode falhar
    assert q(p, "SELECT COUNT(*) FROM silver_municipios").iloc[0, 0] == 1
