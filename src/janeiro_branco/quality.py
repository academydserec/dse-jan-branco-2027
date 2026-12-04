"""Testes de qualidade de dados executados sobre o warehouse após o build.

Cada check é uma consulta SQL que retorna as linhas que VIOLAM a regra (padrão
"zero linhas = ok", o mesmo usado pelo dbt). Severidade ``error`` derruba o
pipeline (exit code 1); ``warn`` só entra no relatório.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

import duckdb

from janeiro_branco import config
from janeiro_branco.load.warehouse import GOLD

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Check:
    name: str
    severity: str  # "error" | "warn"
    sql: str
    description: str


def _uniqueness_checks() -> list[Check]:
    return [
        Check(
            f"unico__{g.name}", "error",
            f"SELECT {', '.join(g.keys)}, COUNT(*) AS n FROM {g.name} GROUP BY ALL HAVING COUNT(*) > 1",
            f"granularidade única em {g.name}: ({', '.join(g.keys)})",
        )
        for g in GOLD if g.keys
    ]


CHECKS: list[Check] = [
    Check("populacao_positiva", "error",
          "SELECT * FROM silver_populacao WHERE populacao IS NULL OR populacao <= 0",
          "toda UF/ano tem população > 0"),
    Check("populacao_completa", "error",
          """SELECT c.fonte, c.cod_uf, c.ano FROM silver_cobertura c
             LEFT JOIN silver_populacao p USING (cod_uf, ano)
             WHERE c.fonte IN ('sim', 'sinan', 'sih', 'raas') AND p.populacao IS NULL""",
          "todo UF/ano com dados de saúde tem denominador populacional"),
    Check("suicidio_cid_no_intervalo", "error",
          f"SELECT cid10 FROM silver_suicidios WHERE cid10_3 NOT BETWEEN '{config.SUICIDE_CID_RANGE[0]}' "
          f"AND '{config.SUICIDE_CID_RANGE[1]}'",
          "silver de suicídios só contém X60–X84"),
    Check("suicidio_uf_residencia_preenchida", "warn",
          """SELECT ano, COUNT(*) FILTER (WHERE cod_uf_res IS NULL) * 1.0 / COUNT(*) AS pct
             FROM silver_suicidios GROUP BY ano HAVING pct > 0.02""",
          "no máximo 2% dos óbitos sem UF de residência válida"),
    Check("suicidio_idade_preenchida", "warn",
          """SELECT ano, COUNT(*) FILTER (WHERE faixa_etaria = 'Ignorada') * 1.0 / COUNT(*) AS pct
             FROM silver_suicidios GROUP BY ano HAVING pct > 0.02""",
          "no máximo 2% dos óbitos com idade ignorada (são excluídos da taxa padronizada)"),
    Check("taxa_suicidio_plausivel", "warn",
          "SELECT sigla_uf, ano, taxa_100k FROM gold_suicidio_uf_ano WHERE taxa_100k NOT BETWEEN 0.5 AND 30",
          "taxa bruta estadual entre 0,5 e 30 por 100 mil (fora disso, investigar)"),
    Check("taxa_padronizada_presente", "error",
          """SELECT g.sigla_uf, g.ano FROM gold_suicidio_uf_ano g
             LEFT JOIN gold_suicidio_padronizada_uf_ano p USING (cod_uf, ano)
             WHERE (SELECT COUNT(*) FROM silver_estrutura_etaria) > 0 AND p.taxa_padronizada_100k IS NULL""",
          "toda UF/ano da taxa bruta tem taxa padronizada (quando há estrutura etária)"),
    Check("estrutura_etaria_soma_1", "error",
          """SELECT cod_uf, ano, SUM(proporcao) AS s FROM silver_estrutura_etaria
             GROUP BY ALL HAVING ABS(s - 1) > 1e-6""",
          "proporções por faixa etária somam 1"),
    Check("sih_ano_completo", "warn",
          "SELECT sigla_uf, ano, meses_cobertos FROM gold_internacoes_uf_ano WHERE meses_cobertos < 12",
          "internações: UF/ano com 12 competências (ano parcial subestima a taxa)"),
    Check("raas_ano_completo", "warn",
          "SELECT sigla_uf, ano, meses_cobertos FROM gold_raas_uf_ano WHERE meses_cobertos < 12",
          "RAAS: UF/ano com 12 competências"),
    Check("internacao_valor_nao_negativo", "error",
          "SELECT * FROM silver_internacoes WHERE valor_total < 0 OR dias_permanencia < 0",
          "valores e permanência não negativos"),
    Check("correlacao_no_intervalo", "error",
          "SELECT * FROM gold_correlacoes WHERE pearson_r NOT BETWEEN -1 AND 1",
          "coeficiente de correlação em [-1, 1]"),
    *_uniqueness_checks(),
]


def run_checks(paths: config.Paths, checks: list[Check] = CHECKS) -> dict:
    results = []
    with duckdb.connect(str(paths.warehouse), read_only=True) as con:
        for c in checks:
            try:
                df = con.execute(c.sql).df()
                status = "ok" if df.empty else ("falha" if c.severity == "error" else "alerta")
                sample = df.head(5).astype(str).to_dict(orient="records")
                results.append({**asdict(c), "status": status, "violacoes": len(df), "amostra": sample})
            except duckdb.Error as err:
                results.append({**asdict(c), "status": "erro_execucao", "violacoes": None, "amostra": str(err)})

    report = {
        "executado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "resumo": {s: sum(r["status"] == s for r in results) for s in ("ok", "alerta", "falha", "erro_execucao")},
        "checks": [{k: v for k, v in r.items() if k != "sql"} for r in results],
    }
    out = paths.gold / "_qualidade.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def print_report(report: dict) -> None:
    icon = {"ok": "OK  ", "alerta": "WARN", "falha": "FAIL", "erro_execucao": "ERR "}
    for r in report["checks"]:
        extra = f" ({r['violacoes']} violações)" if r["violacoes"] else ""
        print(f"  [{icon[r['status']]}] {r['name']}{extra}")
    print(f"  resumo: {report['resumo']}")


def passed(report: dict) -> bool:
    return report["resumo"]["falha"] == 0 and report["resumo"]["erro_execucao"] == 0
