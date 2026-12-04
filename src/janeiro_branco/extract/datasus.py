"""Extrator genérico de microdados do FTP público do DATASUS (arquivos .dbc).

Fluxo de um arquivo:
    FTP (.dbc) -> bronze/_raw (cache) -> DBF temporário -> bronze/<fonte>/<partição>.parquet

Os arquivos .dbc são DBF comprimidos (PKWare blast): ``pyreaddbc`` descomprime e
``dbfread`` lê. Na bronze o dado fica bruto (todas as colunas como texto), só com
recorte de colunas e metadados de linhagem (``_arquivo``, ``_ingerido_em``).
Cada arquivo processado é registrado no manifesto (``bronze/_manifest.jsonl``).
"""

from __future__ import annotations

import ftplib
import hashlib
import json
import logging
import tempfile
import threading
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from janeiro_branco import config
from janeiro_branco.extract.sources import DatasusSource

log = logging.getLogger(__name__)
_manifest_lock = threading.Lock()


class FileNotPublished(FileNotFoundError):
    """O DATASUS ainda não publicou o arquivo (ex.: ano corrente)."""


def _try_download(remote_dir: str, filename: str, tmp: Path) -> None:
    with ftplib.FTP(config.DATASUS_FTP_HOST, timeout=180) as ftp:
        ftp.login()
        ftp.cwd(remote_dir)
        with open(tmp, "wb") as fh:
            ftp.retrbinary(f"RETR {filename}", fh.write)


def download_ftp(dirs: tuple[str, ...], filename: str, dest: Path, retries: int = 3) -> Path:
    """Baixa um arquivo do FTP (idempotente). Tenta cada diretório em ordem."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        log.debug("cache hit: %s", dest.name)
        return dest

    tmp = dest.with_suffix(dest.suffix + ".part")
    for remote_dir in dirs:
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                _try_download(remote_dir, filename, tmp)
                tmp.replace(dest)
                log.info("baixado: %s/%s (%d bytes)", remote_dir, filename, dest.stat().st_size)
                return dest
            except ftplib.error_perm:
                tmp.unlink(missing_ok=True)
                last_err = None
                break  # não existe neste diretório: tenta o próximo
            except (OSError, EOFError, ftplib.Error) as err:
                tmp.unlink(missing_ok=True)
                last_err = err
                log.warning("falha %s (tentativa %d/%d): %s", filename, attempt, retries, err)
        if last_err is not None:
            raise RuntimeError(f"não foi possível baixar {filename}") from last_err
    raise FileNotPublished(f"{filename} não encontrado em {dirs}")


def read_dbc(path: Path, columns: tuple[str, ...] | None = None, encoding: str = "iso-8859-1") -> pd.DataFrame:
    """Lê um .dbc do DATASUS como DataFrame de texto, opcionalmente só com ``columns``."""
    from dbfread import DBF
    from pyreaddbc import dbc2dbf

    with tempfile.TemporaryDirectory() as tmpdir:
        dbf_path = Path(tmpdir) / (path.stem + ".dbf")
        dbc2dbf(str(path), str(dbf_path))
        table = DBF(str(dbf_path), encoding=encoding, char_decode_errors="replace", load=False)
        fields = [f.strip() for f in table.field_names]
        keep = [c for c in columns if c in fields] if columns else fields
        missing = sorted(set(columns or ()) - set(fields))
        if missing:
            log.warning("%s: colunas ausentes no layout: %s", path.name, missing)
        rows = ({k.strip(): v for k, v in rec.items() if k.strip() in keep} for rec in table)
        df = pd.DataFrame(rows, columns=keep)
    # dbfread converte campos D em date; normalizamos tudo para texto (bronze = bruto)
    return df.astype("string")


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def append_manifest(paths: config.Paths, record: dict) -> None:
    with _manifest_lock, open(paths.bronze / "_manifest.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def extract(source: DatasusSource, paths: config.Paths, year: int, uf: str | None = None,
            month: int | None = None, force: bool = False, redownload: bool = False) -> Path:
    """Baixa e converte um arquivo de ``source`` para a bronze. Retorna o parquet.

    ``force`` reconverte a partir do .dbc em cache; ``redownload`` também descarta o
    cache e baixa de novo (o DATASUS republica arquivos, ex.: PRELIM -> FINAIS).
    """
    out = paths.bronze / source.name / source.partition(uf, year, month)
    if out.exists() and not (force or redownload):
        log.debug("bronze já existe: %s", out)
        return out

    fname = source.filename(uf, year, month)
    if redownload:
        (paths.bronze / "_raw" / source.name / fname).unlink(missing_ok=True)
    raw = download_ftp(source.dirs, fname, paths.bronze / "_raw" / source.name / fname)
    df = read_dbc(raw, source.columns)
    df["_arquivo"] = fname
    df["_ingerido_em"] = datetime.now(UTC).isoformat(timespec="seconds")

    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    append_manifest(paths, {
        "fonte": source.name, "arquivo": fname, "parquet": out.relative_to(paths.root).as_posix(),
        "linhas": len(df), "bytes_dbc": raw.stat().st_size, "md5_dbc": _md5(raw),
        "ingerido_em": df["_ingerido_em"].iat[0] if len(df) else None,
    })
    return out
