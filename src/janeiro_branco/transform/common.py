"""Funções de limpeza compartilhadas entre as bases do DATASUS."""

from __future__ import annotations

import pandas as pd

from janeiro_branco import reference


def text(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip()


def map_codes(series: pd.Series, mapping: dict[str, str], default: str = "Ignorado") -> pd.Series:
    return text(series).map(mapping).fillna(default).astype("string")


def label_ranges(values: pd.Series, ranges: list[tuple], default=pd.NA) -> pd.Series:
    """Rotula ``values`` por intervalos fechados [lo, hi]. NA nunca casa com faixa."""
    out = pd.Series(pd.NA, index=values.index, dtype="string")
    for lo, hi, label in ranges:
        out = out.mask(values.between(lo, hi).fillna(False).astype(bool), label)
    return out if default is pd.NA else out.fillna(default)


def faixa_etaria(anos: pd.Series) -> pd.Series:
    return label_ranges(anos, reference.FAIXAS_ETARIAS, default="Ignorada")


def decode_idade_unidade(idade: pd.Series, width: int) -> pd.Series:
    """Idade codificada com dígito de unidade (padrão SIM e SINAN).

    1º dígito: 0 min, 1 h, 2 dias, 3 meses, 4 anos, 5 anos (+100); resto = valor.
    SIM usa 3 dígitos ('462' = 62 anos); SINAN usa 4 ('4033' = 33 anos).
    """
    s = text(idade).str.zfill(width)
    unidade = s.str[0]
    valor = pd.to_numeric(s.str[1:], errors="coerce")
    anos = pd.Series(pd.NA, index=s.index, dtype="Int64")
    anos = anos.mask(unidade.isin(["0", "1", "2", "3"]), 0)
    anos = anos.mask(unidade == "4", valor)
    anos = anos.mask(unidade == "5", valor + 100)
    return anos.astype("Int64").where(anos.between(0, 130))


def uf_from_municipio(cod_mun: pd.Series) -> pd.Series:
    """2 primeiros dígitos do código IBGE do município; inválidos viram <NA>."""
    cod = text(cod_mun).str[:2]
    return cod.where(cod.isin(list(reference.UFS)))


def parse_date(s: pd.Series) -> pd.Series:
    """Aceita 'ddmmaaaa' (SIM), 'aaaammdd' (SIH) e 'aaaa-mm-dd' (dbfread)."""
    t = text(s)
    out = pd.to_datetime(t, format="%Y-%m-%d", errors="coerce")
    out = out.fillna(pd.to_datetime(t.where(t.str.len() == 8), format="%Y%m%d", errors="coerce"))
    ddmm = pd.to_datetime(t.where(t.str.len() == 8), format="%d%m%Y", errors="coerce")
    # ddmmaaaa só é aceito se aaaammdd falhou
    return out.fillna(ddmm)
