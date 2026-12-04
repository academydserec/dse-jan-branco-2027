import pandas as pd

from janeiro_branco.transform import cnes, ibge, sim


def test_decode_idade():
    s = pd.Series(["462", "501", "305", "999", None, "400"])
    assert sim.decode_idade(s).tolist() == [62, 101, 0, pd.NA, pd.NA, 0]


def test_faixa_etaria():
    anos = pd.Series([5, 15, 25, 85, pd.NA], dtype="Int64")
    assert sim.faixa_etaria(anos).tolist() == ["0-9", "15-19", "20-29", "80+", "Ignorada"]


def test_is_suicide_range():
    s = pd.Series(["X600", "X700", "X849", "X850", "W000", "Y870", None])
    assert sim.is_suicide(s).tolist() == [True, True, True, False, False, False, False]


def test_transform_sim():
    bronze = pd.DataFrame(
        {
            "CAUSABAS": ["X700", "I219", "X740", "X800"],
            "DTOBITO": ["31012022", "01012022", "15062021", "xx"],
            "IDADE": ["462", "470", "419", "430"],
            "SEXO": ["1", "2", "2", "9"],
            "RACACOR": ["4", "1", "", "2"],
            "CODMUNRES": ["120040", "120040", "355030", "999999"],
            "ESTCIV": ["1", "1", "2", "9"],
            "ESC": ["3", "3", "5", "9"],
            "LOCOCOR": ["3", "1", "1", "4"],
            "_arquivo": ["DOAC2022.dbc"] * 4,
        }
    ).astype("string")
    out = sim.transform_sim(bronze)

    assert len(out) == 3  # I219 (infarto) é descartado
    assert out["metodo"].tolist() == [
        "Enforcamento/estrangulamento/sufocação",
        "Arma de fogo",
        "Precipitação de lugar elevado",
    ]
    assert out["cod_uf_res"].tolist()[:2] == ["12", "35"]
    assert pd.isna(out.loc[2, "cod_uf_res"])  # código de UF inválido
    assert out["ano"].tolist() == [2022, 2021, 2022]  # data inválida -> ano do arquivo
    assert out["sexo"].tolist() == ["Masculino", "Feminino", "Ignorado"]
    assert out["raca_cor"].tolist() == ["Parda", "Ignorado", "Preta"]


def test_transform_caps_filters_and_dedups():
    bronze = pd.DataFrame(
        {
            "CNES": ["0000001", "0000001", "0000002", "0000003"],
            "CODUFMUN": ["120001", "120001", "355030", "355030"],
            "TP_UNID": ["70", "70", "02", "70"],
            "COMPETEN": ["202401"] * 4,
            "VINC_SUS": ["1", "1", "1", "0"],
        }
    ).astype("string")
    out = cnes.transform_caps(bronze)
    assert out["cnes"].tolist() == ["0000001", "0000003"]
    assert out["cod_uf"].tolist() == ["12", "35"]
    assert out["vinculo_sus"].tolist() == [True, False]


def test_population_series_interpolates_and_prefers_census():
    bronze = pd.DataFrame(
        {
            "cod_localidade": ["12"] * 4,
            "ano": [2021, 2022, 2022, 2024],
            "populacao": [900, 999_999, 800, 1000],
            "fonte": ["estimativa", "estimativa", "censo", "estimativa"],
        }
    )
    out = ibge.build_population_series(bronze, (2021, 2022, 2023, 2025)).set_index("ano")
    assert out.loc[2022, "populacao"] == 800  # censo vence estimativa
    assert out.loc[2022, "fonte"] == "censo"
    assert out.loc[2023, "populacao"] == 900  # interpolado entre 800 e 1000
    assert out.loc[2023, "fonte"] == "interpolada"
    assert out.loc[2025, "populacao"] == 1000  # ponta: último valor conhecido
    assert len(out) == 4


