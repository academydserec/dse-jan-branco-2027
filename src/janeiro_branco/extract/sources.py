"""Registro declarativo das fontes do DATASUS.

Cada fonte descreve ONDE está (diretório FTP), COMO o arquivo é nomeado e QUAL a
granularidade de particionamento. Adicionar uma nova base é acrescentar uma
entrada aqui + um transform — o extrator é genérico.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Grain(StrEnum):
    UF_YEAR = "uf_ano"          # DOAC2022.dbc
    UF_MONTH = "uf_mes"         # RDAC2301.dbc
    NATIONAL_YEAR = "br_ano"    # VIOLBR23.dbc


@dataclass(frozen=True)
class DatasusSource:
    name: str
    description: str
    dirs: tuple[str, ...]          # tentados em ordem (ex.: FINAIS antes de PRELIM)
    prefix: str
    grain: Grain
    # Colunas mantidas na bronze. None = todas. Bases largas (SIH tem 113 colunas,
    # SINAN 159) guardam só o necessário: menos disco e nenhum campo sensível à toa.
    columns: tuple[str, ...] | None = None

    def filename(self, uf: str | None, year: int, month: int | None = None) -> str:
        yy = f"{year % 100:02d}"
        if self.grain is Grain.UF_YEAR:
            return f"{self.prefix}{uf.upper()}{year}.dbc"
        if self.grain is Grain.UF_MONTH:
            if month is None:
                raise ValueError(f"{self.name}: mês obrigatório")
            return f"{self.prefix}{uf.upper()}{yy}{month:02d}.dbc"
        return f"{self.prefix}BR{yy}.dbc"

    def partition(self, uf: str | None, year: int, month: int | None = None) -> str:
        """Caminho relativo (estilo Hive) do arquivo na bronze/silver."""
        if self.grain is Grain.UF_YEAR:
            return f"ano={year}/uf={uf.upper()}.parquet"
        if self.grain is Grain.UF_MONTH:
            return f"ano={year}/mes={month:02d}/uf={uf.upper()}.parquet"
        return f"ano={year}/uf=BR.parquet"


P = "/dissemin/publicos"

SIM = DatasusSource(
    "sim", "Declarações de óbito (SIM)", (f"{P}/SIM/CID10/DORES", f"{P}/SIM/PRELIM/DORES"), "DO",
    Grain.UF_YEAR,
)

SINAN_VIOL = DatasusSource(
    "sinan", "Notificações de violência interpessoal/autoprovocada (SINAN)",
    (f"{P}/SINAN/DADOS/FINAIS", f"{P}/SINAN/DADOS/PRELIM"), "VIOL", Grain.NATIONAL_YEAR,
    columns=(
        "NU_ANO", "DT_NOTIFIC", "DT_OCOR", "SG_UF_NOT", "SG_UF", "ID_MN_RESI", "NU_IDADE_N",
        "CS_SEXO", "CS_RACA", "CS_ESCOL_N", "LOCAL_OCOR", "OUT_VEZES", "LES_AUTOP",
        "AG_FORCA", "AG_ENFOR", "AG_OBJETO", "AG_CORTE", "AG_QUENTE", "AG_ENVEN", "AG_FOGO",
        "AG_OUTROS", "DEF_TRANS", "TRAN_MENT", "EVOLUCAO",
    ),
)

SIH_RD = DatasusSource(
    "sih", "AIH reduzida — internações hospitalares (SIH/SUS)",
    (f"{P}/SIHSUS/200801_/Dados",), "RD", Grain.UF_MONTH,
    columns=(
        "ANO_CMPT", "MES_CMPT", "MUNIC_RES", "MUNIC_MOV", "CNES", "ESPEC", "DIAG_PRINC",
        "DT_INTER", "DT_SAIDA", "DIAS_PERM", "VAL_TOT", "MORTE", "COD_IDADE", "IDADE",
        "SEXO", "RACA_COR", "CAR_INT",
    ),
)

SIA_PS = DatasusSource(
    "raas", "RAAS psicossocial — atendimentos em CAPS (SIA/SUS)",
    (f"{P}/SIASUS/200801_/Dados",), "PS", Grain.UF_MONTH,
    columns=(
        "CNES_EXEC", "UFMUN", "MUNPAC", "DT_ATEND", "CNS_PAC", "IDADEPAC", "SEXOPAC",
        "RACACOR", "CIDPRI", "PA_PROC_ID", "QTDATE", "SIT_RUA", "TP_DROGA",
    ),
)

CNES_ST = DatasusSource(
    "cnes_st", "CNES — Estabelecimentos", (f"{P}/CNES/200508_/Dados/ST",), "ST", Grain.UF_MONTH,
    columns=("CNES", "CODUFMUN", "TP_UNID", "VINC_SUS", "COMPETEN"),
)

CNES_LT = DatasusSource(
    "cnes_lt", "CNES — Leitos", (f"{P}/CNES/200508_/Dados/LT",), "LT", Grain.UF_MONTH,
    columns=("CNES", "CODUFMUN", "TP_UNID", "TP_LEITO", "CODLEITO", "QT_EXIST", "QT_SUS", "QT_NSUS", "COMPETEN"),
)

REGISTRY: dict[str, DatasusSource] = {s.name: s for s in (SIM, SINAN_VIOL, SIH_RD, SIA_PS, CNES_ST, CNES_LT)}
