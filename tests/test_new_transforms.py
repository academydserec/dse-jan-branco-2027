import pandas as pd

from janeiro_branco.transform import cnes, common, ibge, raas, sih, sinan


def test_decode_idade_sinan_4_digitos():
    s = pd.Series(["4033", "4033.0", "3005", "5001", "9999", None])
    assert common.decode_idade_unidade(s.str.replace(r"\.0$", "", regex=True), 4).tolist() == [
        33, 33, 0, 101, pd.NA, pd.NA]


def test_parse_date_formats():
    s = pd.Series(["2023-01-05", "20230105", "05012023", "lixo"])
    out = common.parse_date(s)
    assert out.iloc[:3].dt.strftime("%Y-%m-%d").tolist() == ["2023-01-05"] * 3
    assert pd.isna(out.iloc[3])


def test_transform_sinan_filters_self_harm_and_meio():
    bronze = pd.DataFrame({
        "NU_ANO": ["2023", "2023", "2023"], "DT_NOTIFIC": ["2023-01-01"] * 3, "DT_OCOR": ["2023-01-01"] * 3,
        "SG_UF_NOT": ["12"] * 3, "SG_UF": ["12", "35", "99"], "ID_MN_RESI": ["120040"] * 3,
        "NU_IDADE_N": ["4033", "4015", "4040"], "CS_SEXO": ["F", "M", "I"], "CS_RACA": ["4", "1", "9"],
        "CS_ESCOL_N": ["06"] * 3, "LOCAL_OCOR": ["01", "06", "09"], "OUT_VEZES": ["1", "2", "9"],
        "LES_AUTOP": ["1", "1", "2"],
        "AG_FORCA": ["2"] * 3, "AG_ENFOR": ["1", "2", "2"], "AG_OBJETO": ["2"] * 3, "AG_CORTE": ["2", "1", "2"],
        "AG_QUENTE": ["2"] * 3, "AG_ENVEN": ["1", "2", "2"], "AG_FOGO": ["2"] * 3, "AG_OUTROS": ["2"] * 3,
        "DEF_TRANS": ["1"] * 3, "TRAN_MENT": ["1"] * 3, "EVOLUCAO": ["1", "3", ""],
    }).astype("string")
    out = sinan.transform_sinan(bronze)
    assert len(out) == 2  # LES_AUTOP=2 (violência interpessoal) sai
    assert out["meio_principal"].tolist() == ["Envenenamento/intoxicação", "Objeto perfurocortante"]
    assert out["meio_enven"].tolist() == [True, False] and out["meio_enfor"].tolist() == [True, False]
    assert out["reincidente"].tolist() == [True, False]
    assert out["obito_por_violencia"].tolist() == [False, True]
    assert out["faixa_etaria"].tolist() == ["30-39", "15-19"]


def test_transform_sih_only_chapter_f():
    bronze = pd.DataFrame({
        "ANO_CMPT": ["2023"] * 3, "MES_CMPT": ["01"] * 3, "MUNIC_RES": ["120040", "355030", "120040"],
        "MUNIC_MOV": ["120040"] * 3, "CNES": ["1"] * 3, "ESPEC": ["05", "03", "05"],
        "DIAG_PRINC": ["F200", "I219", "F102"], "DT_INTER": ["20230101"] * 3, "DT_SAIDA": ["20230110"] * 3,
        "DIAS_PERM": ["9", "2", "30"], "VAL_TOT": ["1500.50", "300", "4000"], "MORTE": ["0", "0", "1"],
        "COD_IDADE": ["4", "4", "5"], "IDADE": ["35", "60", "01"], "SEXO": ["1", "3", "3"],
        "RACA_COR": ["04", "01", "99"], "CAR_INT": ["02", "01", "01"],
    }).astype("string")
    out = sih.transform_sih(bronze)
    assert out["cid10"].tolist() == ["F200", "F102"]
    assert out["grupo_cid"].tolist() == ["F20–F29 Esquizofrenia e delirantes", "F10–F19 Uso de substâncias psicoativas"]
    assert out["idade"].tolist() == [35, 101]
    assert out["sexo"].tolist() == ["Masculino", "Feminino"]
    assert out["raca_cor"].tolist() == ["Parda", "Ignorado"]
    assert out["valor_total"].tolist() == [1500.5, 4000.0]
    assert out["obito"].tolist() == [False, True]
    assert out["leito_psiquiatrico"].all()


def test_transform_raas_pseudonymizes_patient():
    bronze = pd.DataFrame({
        "CNES_EXEC": ["1", "1"], "UFMUN": ["120040"] * 2, "MUNPAC": ["120040", "130260"],
        "DT_ATEND": ["202301"] * 2, "CNS_PAC": ["abc", "abc"], "IDADEPAC": ["45", "200"],
        "SEXOPAC": ["M", "F"], "RACACOR": ["04", "01"], "CIDPRI": ["F192", "F322"],
        "PA_PROC_ID": ["0301080194"] * 2, "QTDATE": ["1", "0"], "SIT_RUA": ["S", "N"], "TP_DROGA": ["AO", ""],
    }).astype("string")
    out = raas.transform_raas(bronze)
    assert "CNS_PAC" not in out and out["paciente_id"].nunique() == 1
    assert out["paciente_id"].iloc[0] != "abc" and len(out["paciente_id"].iloc[0]) == 16
    assert out["cod_uf_res"].tolist() == ["12", "13"]
    assert out["idade"].isna().tolist() == [False, True]  # 200 anos = inválido
    assert out["atendimentos"].sum() == 1
    assert out["situacao_rua"].tolist() == [True, False]


def test_transform_leitos_saude_mental():
    bronze = pd.DataFrame({
        "CNES": ["1", "1", "2"], "CODUFMUN": ["120001"] * 3, "TP_UNID": ["05"] * 3,
        "TP_LEITO": ["4", "2", "4"], "CODLEITO": ["87", "33", "47"],
        "QT_EXIST": ["10", "5", "4"], "QT_SUS": ["8", "5", "0"], "QT_NSUS": ["2", "0", "4"],
        "COMPETEN": ["202401"] * 3,
    }).astype("string")
    out = cnes.transform_leitos(bronze)
    assert out["cod_leito"].tolist() == ["87", "47"]
    assert out["qt_existente"].sum() == 14 and out["qt_sus"].sum() == 8


def test_age_structure_regroups_and_sums_to_one():
    bronze = pd.DataFrame({
        "cod_localidade": ["12"] * 4 + ["1"] * 4, "ano": [2020] * 8,
        "idade_min": [0, 5, 20, 25] * 2, "idade_max": [4, 9, 24, 29] * 2,
        "populacao": [10, 30, 20, 40, 1, 1, 1, 1],
    })
    out = ibge.build_age_structure(bronze, [2020])
    ac = out[out.cod_uf == "12"].set_index("faixa_etaria")["proporcao"]
    assert ac.to_dict() == {"0-9": 0.4, "20-29": 0.6}
    assert set(out.cod_uf) == {"12", "BR"}


def test_socioeconomic_wide():
    bronze = pd.DataFrame({"cod_uf": ["12", "12"], "ano": [2022, 2022],
                           "indicador": ["gini", "renda_domiciliar_pc"], "valor": [0.5, 1200.0]})
    out = ibge.build_socioeconomic(bronze)
    assert out.iloc[0][["gini", "renda_domiciliar_pc"]].tolist() == [0.5, 1200.0]
