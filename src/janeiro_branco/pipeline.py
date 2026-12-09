"""Orquestração do pipeline: extract -> silver -> gold -> quality.

Uso:
    jb run --years 2018-2023 --ufs AC,RR             # pipeline completo, recorte
    jb run --sources sim,ibge --years 2010-2023      # só mortalidade, Brasil todo
    jb extract --sources sih --monthly-years 2023    # só bronze de uma fonte
    jb silver && jb gold && jb quality               # reprocessa sem baixar
    jb status                                        # o que já foi ingerido
    jb docs                                          # gera o dicionário de dados
    jb snapshot                                      # publica a gold em analise/dados
    jb relatorio                                     # gera as figuras do relatório
    jb dashboard                                     # abre o dashboard (Streamlit)
    jb ds-dataset                                    # monta o dataset de modelagem (SINAN)
    jb ds-treinar                                    # treina e avalia o classificador
    jb ia-perguntar "Quantos CAPS há no Piauí?"      # assistente local (Ollama)
    jb ia-avaliar [--com-modelo]                     # avalia o assistente
    jb ia-chat  |  jb ia-api                         # conversa no navegador | API
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from janeiro_branco import catalog, config, quality, reference
from janeiro_branco.extract import datasus, ibge
from janeiro_branco.extract.sources import REGISTRY
from janeiro_branco.load import warehouse
from janeiro_branco.transform import cnes as t_cnes
from janeiro_branco.transform import ibge as t_ibge
from janeiro_branco.transform import raas as t_raas
from janeiro_branco.transform import sih as t_sih
from janeiro_branco.transform import sim as t_sim
from janeiro_branco.transform import sinan as t_sinan

log = logging.getLogger("janeiro_branco")

# fonte bronze -> (dataset silver, transform)
SILVER_MAP: dict[str, tuple[str, Callable[[pd.DataFrame], pd.DataFrame]]] = {
    "sim": ("suicidios", t_sim.transform_sim),
    "sinan": ("autoprovocada", t_sinan.transform_sinan),
    "sih": ("internacoes", t_sih.transform_sih),
    "raas": ("raas", t_raas.transform_raas),
    "cnes_st": ("caps", t_cnes.transform_caps),
    "cnes_lt": ("leitos", t_cnes.transform_leitos),
}

# opção --sources -> fontes do registro
SOURCE_GROUPS = {"sim": ["sim"], "sinan": ["sinan"], "sih": ["sih"], "raas": ["raas"],
                 "cnes": ["cnes_st", "cnes_lt"], "ibge": []}


def parse_years(spec: str) -> tuple[int, ...]:
    years: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            years.update(range(int(a), int(b) + 1))
        elif part:
            years.add(int(part))
    return tuple(sorted(years))


def parse_ufs(spec: str | None) -> tuple[str, ...]:
    if not spec:
        return reference.SIGLAS
    ufs = tuple(u.strip().upper() for u in spec.split(",") if u.strip())
    invalid = set(ufs) - set(reference.SIGLAS)
    if invalid:
        raise SystemExit(f"UF(s) inválida(s): {', '.join(sorted(invalid))}")
    return ufs


def parse_sources(spec: str | None) -> tuple[str, ...]:
    if not spec:
        return config.ALL_SOURCES
    srcs = tuple(s.strip().lower() for s in spec.split(",") if s.strip())
    invalid = set(srcs) - set(config.ALL_SOURCES)
    if invalid:
        raise SystemExit(f"fonte(s) inválida(s): {', '.join(sorted(invalid))}. Opções: {', '.join(config.ALL_SOURCES)}")
    return srcs


# --- extract ----------------------------------------------------------------
def plan_extract_jobs(run: config.RunConfig) -> list[tuple[str, dict]]:
    """Lista de (fonte, kwargs) a extrair, conforme o recorte do RunConfig."""
    jobs: list[tuple[str, dict]] = []
    comp_y, comp_m = int(run.cnes_competencia[:4]), int(run.cnes_competencia[4:])
    for group in run.sources:
        for name in SOURCE_GROUPS[group]:
            src = REGISTRY[name]
            if name == "sim":
                jobs += [(name, {"uf": uf, "year": y}) for uf in run.ufs for y in run.years]
            elif name == "sinan":
                jobs += [(name, {"year": y}) for y in run.years if y >= 2009]
            elif name in ("sih", "raas"):
                jobs += [(name, {"uf": uf, "year": y, "month": m})
                         for uf in run.ufs for y in run.monthly_years for m in range(1, 13)]
            elif src.name.startswith("cnes"):
                jobs += [(name, {"uf": uf, "year": comp_y, "month": comp_m}) for uf in run.ufs]
    return jobs


def step_extract(run: config.RunConfig, paths: config.Paths, workers: int = 4, force: bool = False) -> int:
    failures: list[str] = []

    # IBGE: poucas chamadas grandes, sequenciais
    ibge_jobs = [ibge.extract_population, ibge.extract_age_structure, ibge.extract_socioeconomic]
    if run.municipal:
        ibge_jobs += [lambda p: ibge.extract_population(p, nivel="n6"), ibge.extract_municipalities]
    for fn in ibge_jobs:
        try:
            fn(paths)
        except Exception as err:  # noqa: BLE001
            failures.append(f"ibge:{getattr(fn, '__name__', 'populacao_municipio')}")
            log.error("IBGE falhou: %s", err)

    # DATASUS: muitos arquivos pequenos, em paralelo (I/O bound)
    jobs = plan_extract_jobs(run)
    not_published: list[str] = []
    log.info("DATASUS: %d arquivos planejados", len(jobs))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(datasus.extract, REGISTRY[name], paths, force=force, **kw): (name, kw)
                   for name, kw in jobs}
        for fut in as_completed(futures):
            name, kw = futures[fut]
            label = f"{name}:{REGISTRY[name].filename(kw.get('uf'), kw['year'], kw.get('month'))}"
            try:
                fut.result()
            except datasus.FileNotPublished:
                not_published.append(label)
            except Exception as err:  # noqa: BLE001 — um arquivo ruim não derruba o lote
                failures.append(label)
                log.error("falhou %s: %s", label, err)

    if not_published:
        log.warning("%d arquivos ainda não publicados pelo DATASUS (ignorados): %s",
                    len(not_published), sorted(not_published)[:10])
    if failures:
        log.error("%d falhas de extração: %s", len(failures), sorted(failures)[:20])
    return len(failures)


# --- silver -----------------------------------------------------------------
_PART = re.compile(r"ano=(\d{4})(?:/mes=(\d{2}))?/uf=([A-Z]{2})\.parquet$")


def parse_partition(rel: str) -> tuple[int, int | None, str]:
    m = _PART.search(rel.replace("\\", "/"))
    if not m:
        raise ValueError(f"partição inválida: {rel}")
    return int(m.group(1)), int(m.group(2)) if m.group(2) else None, m.group(3)


def _is_fresh(src: Path, dst: Path) -> bool:
    return dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime


def silver_source(fonte: str, paths: config.Paths, force: bool = False) -> dict[str, int]:
    """Transforma todas as partições bronze de uma fonte (incremental por mtime)."""
    dataset, transform = SILVER_MAP[fonte]
    root = paths.bronze / fonte
    files = sorted(root.rglob("*.parquet")) if root.exists() else []
    done = rows = 0
    for f in files:
        rel = f.relative_to(root).as_posix()
        out = warehouse.silver_path(paths, dataset, *rel.split("/"))
        if _is_fresh(f, out) and not force:
            continue  # incremental: bronze não mudou desde o último processamento
        df = transform(pd.read_parquet(f))
        df.to_parquet(out, index=False)
        done += 1
        rows += len(df)
    if files:
        log.info("silver %-14s %d arquivos (%d reprocessados)", dataset, len(files), done)
    return {"particoes": len(files), "reprocessadas": done, "linhas_reprocessadas": rows}


def build_coverage(paths: config.Paths) -> pd.DataFrame:
    """Deriva a cobertura (fonte, UF, ano, mês) das partições existentes na bronze."""
    cobertura: list[tuple[str, str, int, int | None]] = []
    for fonte in SILVER_MAP:
        root = paths.bronze / fonte
        for f in sorted(root.rglob("*.parquet")) if root.exists() else []:
            ano, mes, uf = parse_partition(f.relative_to(root).as_posix())
            ufs = list(reference.UFS) if uf == "BR" else [reference.SIGLA_TO_COD[uf]]
            cobertura += [(fonte, cod, ano, mes) for cod in ufs]
    cob = pd.DataFrame(cobertura, columns=["fonte", "cod_uf", "ano", "mes"]).astype({"mes": "Int64"})
    cob.to_parquet(warehouse.silver_path(paths, "cobertura", "cobertura.parquet"), index=False)
    return cob


def step_silver(run: config.RunConfig, paths: config.Paths, force: bool = False) -> None:
    for fonte in SILVER_MAP:
        silver_source(fonte, paths, force=force)
    cob = build_coverage(paths)
    silver_ibge(paths, set(run.years) | set(cob["ano"].unique().tolist()) | {int(run.cnes_competencia[:4])})
    log.info("silver pronta em %s", paths.silver)


def silver_ibge(paths: config.Paths, years: set[int]) -> list[str]:
    """Silver dos dados do IBGE para os anos pedidos. Retorna os datasets escritos."""
    b = paths.bronze / "ibge"
    years = set(years) | {config.STANDARD_POPULATION_YEAR}
    written = []

    if (b / "populacao_uf.parquet").exists():
        pop = t_ibge.build_population_series(pd.read_parquet(b / "populacao_uf.parquet"), years)
        pop.to_parquet(warehouse.silver_path(paths, "populacao", "populacao_uf.parquet"), index=False)
        written.append("populacao")
    if (b / "populacao_idade.parquet").exists():
        est = t_ibge.build_age_structure(pd.read_parquet(b / "populacao_idade.parquet"), years)
        est.to_parquet(warehouse.silver_path(paths, "estrutura_etaria", "estrutura.parquet"), index=False)
        written.append("estrutura_etaria")
    if (b / "socioeconomico_uf.parquet").exists():
        se = t_ibge.build_socioeconomic(pd.read_parquet(b / "socioeconomico_uf.parquet"))
        se.to_parquet(warehouse.silver_path(paths, "socioeconomico", "socioeconomico.parquet"), index=False)
        written.append("socioeconomico")
    if (b / "populacao_municipio.parquet").exists():
        bm = pd.read_parquet(b / "populacao_municipio.parquet")
        bm["cod_localidade"] = bm["cod_localidade"].str[:6]  # DATASUS usa 6 dígitos
        popm = t_ibge.build_population_series(bm, years, key="cod_mun")
        popm.to_parquet(warehouse.silver_path(paths, "populacao_municipio", "populacao.parquet"), index=False)
        written.append("populacao_municipio")
    if (b / "municipios.parquet").exists():
        m = pd.read_parquet(b / "municipios.parquet")
        pd.DataFrame({"cod_mun": m["cod_mun7"].str[:6], "nome_municipio": m["nome_municipio"],
                      "cod_uf": m["cod_mun7"].str[:2]}).to_parquet(
            warehouse.silver_path(paths, "municipios", "municipios.parquet"), index=False)
        written.append("municipios")
    return written


# --- gold / quality / status ------------------------------------------------
def step_gold(paths: config.Paths) -> None:
    counts = warehouse.build_gold(paths)
    for name, n in counts.items():
        print(f"  {name:<36} {n:>8} linhas")


def step_quality(paths: config.Paths) -> bool:
    report = quality.run_checks(paths)
    quality.print_report(report)
    return quality.passed(report)


def step_status(paths: config.Paths) -> None:
    manifest = paths.bronze / "_manifest.jsonl"
    if not manifest.exists():
        print("nada ingerido ainda")
        return
    rows = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if line]
    df = pd.DataFrame(rows).drop_duplicates("arquivo", keep="last")
    summary = df.groupby("fonte").agg(arquivos=("arquivo", "count"), linhas=("linhas", "sum"),
                                      mb_dbc=("bytes_dbc", lambda s: round(s.sum() / 1e6, 1)),
                                      ultima_ingestao=("ingerido_em", "max"))
    print(summary.to_string())


# --- CLI --------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    d = config.RunConfig()
    p = argparse.ArgumentParser(prog="jb", description="Pipeline Mapa da Saúde Mental no Brasil")
    p.add_argument("command", choices=["extract", "silver", "gold", "quality", "run", "status", "docs",
                                           "snapshot", "relatorio", "dashboard",
                                           "ds-dataset", "ds-treinar",
                                           "ia-perguntar", "ia-avaliar", "ia-chat", "ia-api"])
    p.add_argument("texto", nargs="?", help="pergunta para o ia-perguntar")
    p.add_argument("--com-modelo", action="store_true", help="ia-avaliar: inclui as etapas que usam o Ollama")
    p.add_argument("--years", default="2010-2023", help="anos das bases anuais (SIM, SINAN). Ex.: 2010-2023")
    p.add_argument("--monthly-years", default=f"{d.monthly_years[0]}-{d.monthly_years[-1]}",
                   help="anos das bases mensais (SIH, RAAS)")
    p.add_argument("--ufs", default=None, help="siglas separadas por vírgula (padrão: todas)")
    p.add_argument("--sources", default=None, help=f"fontes: {','.join(config.ALL_SOURCES)} (padrão: todas)")
    p.add_argument("--cnes-competencia", default=d.cnes_competencia, help="AAAAMM da foto do CNES")
    p.add_argument("--municipal", action="store_true", help="inclui população e nomes de municípios")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--force", action="store_true", help="reprocessa mesmo o que já está atualizado")
    p.add_argument("-v", "--verbose", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    run = config.RunConfig(
        years=parse_years(args.years), monthly_years=parse_years(args.monthly_years),
        ufs=parse_ufs(args.ufs), sources=parse_sources(args.sources),
        cnes_competencia=args.cnes_competencia, municipal=args.municipal,
    )
    paths = config.Paths().ensure()
    ok = True

    if args.command == "status":
        step_status(paths)
        return 0
    if args.command == "docs":
        out = catalog.write_data_dictionary(paths)
        print(f"dicionário de dados: {out}")
        return 0
    # --- ciência de dados (imports tardios: extra [ciencia]) ---
    if args.command == "ds-dataset":
        from janeiro_branco.ds import dataset
        print(json.dumps(dataset.exportar(paths), indent=2, ensure_ascii=False))
        return 0
    if args.command == "ds-treinar":
        from janeiro_branco.ds import classifier, dataset
        resumo = classifier.salvar(classifier.treinar(dataset.carregar()))
        print(json.dumps(resumo["teste"], indent=2, ensure_ascii=False))
        return 0
    # --- engenharia de IA (imports tardios: extra [ia]) ---
    if args.command == "ia-perguntar":
        from janeiro_branco.ia import assistente
        from janeiro_branco.ia.modelo import ModeloIndisponivel, Ollama
        if not args.texto:
            print('Informe a pergunta: jb ia-perguntar "sua pergunta"')
            return 2
        try:
            r = assistente.responder(args.texto, Ollama())
        except ModeloIndisponivel as err:
            print(err)
            return 1
        print(r.texto)
        for fonte in r.fontes:
            print(f"fonte: {fonte}")
        return 0
    if args.command == "ia-avaliar":
        from janeiro_branco.ia import avaliacao
        from janeiro_branco.ia.modelo import ModeloIndisponivel, Ollama
        try:
            res = avaliacao.com_modelo(Ollama()) if args.com_modelo else avaliacao.sem_modelo()
        except ModeloIndisponivel as err:
            print(err)
            return 1
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.command == "ia-chat":
        import subprocess
        app = config.PROJECT_ROOT / "ia" / "app.py"
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app)])
    if args.command == "ia-api":
        import uvicorn
        uvicorn.run("janeiro_branco.ia.api:app", host="127.0.0.1", port=8000)
        return 0
    # --- análise (consome a gold; imports tardios: dependências opcionais) ---
    if args.command == "snapshot":
        from janeiro_branco.analytics import snapshot
        meta = snapshot.exportar(paths)
        print(json.dumps(meta["cobertura"], indent=2, ensure_ascii=False))
        return 0
    if args.command == "relatorio":
        from janeiro_branco.analytics import report
        for f in report.gerar_figuras():
            print(f"figura: {f}")
        return 0
    if args.command == "dashboard":
        import subprocess
        app = config.PROJECT_ROOT / "analise" / "dashboard" / "app.py"
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app)])
    if args.command in ("extract", "run"):
        ok &= step_extract(run, paths, workers=args.workers, force=args.force) == 0
    if args.command in ("silver", "run"):
        step_silver(run, paths, force=args.force)
    if args.command in ("gold", "run"):
        step_gold(paths)
    if args.command in ("quality", "run"):
        ok &= step_quality(paths)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
