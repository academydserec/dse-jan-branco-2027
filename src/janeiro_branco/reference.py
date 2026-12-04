"""Tabelas de referência: UFs, regiões e dicionários de códigos do SIM."""

from __future__ import annotations

import pandas as pd

# código IBGE -> (sigla, nome, região)
UFS: dict[str, tuple[str, str, str]] = {
    "11": ("RO", "Rondônia", "Norte"),
    "12": ("AC", "Acre", "Norte"),
    "13": ("AM", "Amazonas", "Norte"),
    "14": ("RR", "Roraima", "Norte"),
    "15": ("PA", "Pará", "Norte"),
    "16": ("AP", "Amapá", "Norte"),
    "17": ("TO", "Tocantins", "Norte"),
    "21": ("MA", "Maranhão", "Nordeste"),
    "22": ("PI", "Piauí", "Nordeste"),
    "23": ("CE", "Ceará", "Nordeste"),
    "24": ("RN", "Rio Grande do Norte", "Nordeste"),
    "25": ("PB", "Paraíba", "Nordeste"),
    "26": ("PE", "Pernambuco", "Nordeste"),
    "27": ("AL", "Alagoas", "Nordeste"),
    "28": ("SE", "Sergipe", "Nordeste"),
    "29": ("BA", "Bahia", "Nordeste"),
    "31": ("MG", "Minas Gerais", "Sudeste"),
    "32": ("ES", "Espírito Santo", "Sudeste"),
    "33": ("RJ", "Rio de Janeiro", "Sudeste"),
    "35": ("SP", "São Paulo", "Sudeste"),
    "41": ("PR", "Paraná", "Sul"),
    "42": ("SC", "Santa Catarina", "Sul"),
    "43": ("RS", "Rio Grande do Sul", "Sul"),
    "50": ("MS", "Mato Grosso do Sul", "Centro-Oeste"),
    "51": ("MT", "Mato Grosso", "Centro-Oeste"),
    "52": ("GO", "Goiás", "Centro-Oeste"),
    "53": ("DF", "Distrito Federal", "Centro-Oeste"),
}

SIGLAS = tuple(v[0] for v in UFS.values())
SIGLA_TO_COD = {v[0]: k for k, v in UFS.items()}

SEXO = {"1": "Masculino", "2": "Feminino"}  # 0/9 = ignorado

RACACOR = {
    "1": "Branca",
    "2": "Preta",
    "3": "Amarela",
    "4": "Parda",
    "5": "Indígena",
}

ESTCIV = {
    "1": "Solteiro",
    "2": "Casado",
    "3": "Viúvo",
    "4": "Separado/Divorciado",
    "5": "União estável",
}

ESC = {  # escolaridade em anos de estudo
    "1": "Nenhuma",
    "2": "1 a 3 anos",
    "3": "4 a 7 anos",
    "4": "8 a 11 anos",
    "5": "12 anos ou mais",
}

LOCOCOR = {
    "1": "Hospital",
    "2": "Outro estab. de saúde",
    "3": "Domicílio",
    "4": "Via pública",
    "5": "Outros",
    "6": "Aldeia indígena",
}

# Agrupamento de método a partir da causa básica (CID-10, 3 caracteres)
METODO_SUICIDIO: list[tuple[str, str, str]] = [
    ("X60", "X69", "Autointoxicação (medicamentos/pesticidas/outros)"),
    ("X70", "X70", "Enforcamento/estrangulamento/sufocação"),
    ("X71", "X71", "Afogamento"),
    ("X72", "X74", "Arma de fogo"),
    ("X75", "X77", "Explosivo/fogo/vapor"),
    ("X78", "X79", "Objeto cortante ou contundente"),
    ("X80", "X80", "Precipitação de lugar elevado"),
    ("X81", "X82", "Precipitação/colisão com veículo"),
    ("X83", "X84", "Outros meios/não especificado"),
]

FAIXAS_ETARIAS: list[tuple[int, int, str]] = [
    (0, 9, "0-9"),
    (10, 14, "10-14"),
    (15, 19, "15-19"),
    (20, 29, "20-29"),
    (30, 39, "30-39"),
    (40, 49, "40-49"),
    (50, 59, "50-59"),
    (60, 69, "60-69"),
    (70, 79, "70-79"),
    (80, 200, "80+"),
]


def dim_uf() -> pd.DataFrame:
    return pd.DataFrame(
        [(cod, s, n, r) for cod, (s, n, r) in UFS.items()],
        columns=["cod_uf", "sigla_uf", "nome_uf", "regiao"],
    )


# --- SINAN (violência autoprovocada) -----------------------------------------
SINAN_SEXO = {"M": "Masculino", "F": "Feminino"}
SINAN_RACA = RACACOR
# Meio de agressão: cada coluna AG_* vale '1' = sim, '2' = não, '9' = ignorado
SINAN_MEIOS = {
    "AG_ENVEN": "Envenenamento/intoxicação",
    "AG_CORTE": "Objeto perfurocortante",
    "AG_ENFOR": "Enforcamento",
    "AG_FORCA": "Força corporal",
    "AG_OBJETO": "Objeto contundente",
    "AG_FOGO": "Arma de fogo",
    "AG_QUENTE": "Substância/objeto quente",
    "AG_OUTROS": "Outros",
}
SINAN_LOCAL = {"01": "Residência", "02": "Habitação coletiva", "03": "Escola",
               "04": "Local de prática esportiva", "05": "Bar ou similar", "06": "Via pública",
               "07": "Comércio/serviços", "08": "Indústria/construção", "09": "Outro"}

# --- SIH (internações) -------------------------------------------------------
SIH_SEXO = {"1": "Masculino", "2": "Feminino", "3": "Feminino"}  # 3 = feminino no layout RD
SIH_CARATER = {"01": "Eletivo", "02": "Urgência"}

# Grupos do capítulo V (F00–F99) da CID-10
GRUPOS_CID_F: list[tuple[str, str, str]] = [
    ("F00", "F09", "F00–F09 Transtornos mentais orgânicos"),
    ("F10", "F19", "F10–F19 Uso de substâncias psicoativas"),
    ("F20", "F29", "F20–F29 Esquizofrenia e delirantes"),
    ("F30", "F39", "F30–F39 Transtornos do humor"),
    ("F40", "F48", "F40–F48 Neuróticos/ansiedade/estresse"),
    ("F50", "F59", "F50–F59 Síndromes comportamentais"),
    ("F60", "F69", "F60–F69 Personalidade e comportamento"),
    ("F70", "F79", "F70–F79 Retardo mental"),
    ("F80", "F89", "F80–F89 Desenvolvimento psicológico"),
    ("F90", "F98", "F90–F98 Infância e adolescência"),
    ("F99", "F99", "F99 Não especificado"),
]
