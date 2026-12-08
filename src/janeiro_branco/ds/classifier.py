"""Modelo de propensão à repetição da violência autoprovocada (SINAN).

Pergunta: dado o perfil de uma notificação, qual a probabilidade de ela registrar
um **episódio anterior** (repetição)? Serve para dimensionar e priorizar o
seguimento pós-notificação por perfil — **não** para decidir sobre indivíduos
(ver ``ciencia/MODEL_CARD.md``).

Desenho:
* **Validação temporal**: treino 2015–2021, validação 2022, teste 2023. Simula o uso
  real (o modelo é treinado no passado e aplicado ao ano seguinte) e expõe o drift.
* **Modelos**: baseline (prevalência), regressão logística (interpretável) e
  gradient boosting (HistGradientBoosting, com categorias nativas).
* **Calibração** isotônica na validação: probabilidades que significam o que dizem.
* **Equidade**: desempenho e calibração por sexo, raça/cor, faixa etária e região.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from janeiro_branco import config
from janeiro_branco.ds.dataset import ALVO, BINARIAS, CATEGORICAS, FEATURES

MODELOS_DIR = config.PROJECT_ROOT / "ciencia" / "modelos"
ANOS_TREINO, ANO_VALIDACAO, ANO_TESTE = range(2015, 2022), 2022, 2023
GRUPOS_EQUIDADE = ["sexo", "raca_cor", "faixa_etaria", "regiao"]


# --- dados ------------------------------------------------------------------------

def dividir(df: pd.DataFrame, anos_treino=ANOS_TREINO, ano_val=ANO_VALIDACAO, ano_teste=ANO_TESTE):
    tr = df[df["ano"].isin(list(anos_treino))]
    va = df[df["ano"] == ano_val]
    te = df[df["ano"] == ano_teste]
    return tr, va, te


def _xy(df: pd.DataFrame):
    x = df[FEATURES].copy()
    for c in BINARIAS:
        x[c] = x[c].astype("int8")
    x["ano"] = x["ano"].astype(float)
    return x, df[ALVO].astype(int).to_numpy()


# --- modelos -------------------------------------------------------------------------

def modelo_logistico() -> Pipeline:
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=50), CATEGORICAS),
        ("num", StandardScaler(), [*BINARIAS, "ano", "n_meios"]),
    ])
    return Pipeline([("pre", pre), ("lr", LogisticRegression(max_iter=2000, C=1.0))])


def modelo_boosting(seed: int = 42) -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        categorical_features="from_dtype", learning_rate=0.08, max_iter=400, max_leaf_nodes=31,
        min_samples_leaf=200, l2_regularization=1.0, early_stopping=True, validation_fraction=0.1,
        n_iter_no_change=20, random_state=seed)


@dataclass
class ModeloCalibrado:
    """Estimador + calibração isotônica ajustada na validação."""

    estimador: object
    calibrador: IsotonicRegression | None = None
    nome: str = ""

    def prob_bruta(self, x: pd.DataFrame) -> np.ndarray:
        return self.estimador.predict_proba(x)[:, 1]

    def predict_proba(self, x: pd.DataFrame) -> np.ndarray:
        p = self.prob_bruta(x)
        return self.calibrador.predict(p) if self.calibrador is not None else p


# --- métricas -------------------------------------------------------------------------

def erro_calibracao(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    """ECE: diferença média |observado − previsto| por decil de probabilidade."""
    df = pd.DataFrame({"y": y, "p": p})
    df["bin"] = pd.qcut(df["p"].rank(method="first"), bins, labels=False)
    g = df.groupby("bin").agg(y=("y", "mean"), p=("p", "mean"), n=("y", "size"))
    return float((g["n"] * (g["y"] - g["p"]).abs()).sum() / g["n"].sum())


def metricas(y: np.ndarray, p: np.ndarray, top_frac: float = 0.3) -> dict:
    """Discriminação (AUC), calibração (Brier, ECE) e utilidade (top-k)."""
    corte = np.quantile(p, 1 - top_frac)
    # com probabilidade constante (baseline) não há "top k": todos empatam
    sel = p >= corte if np.ptp(p) > 0 else np.zeros(len(p), dtype=bool)
    sem_topo = not sel.any()
    return {
        "n": int(len(y)), "prevalencia": float(y.mean()),
        "roc_auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan"),
        "pr_auc": float(average_precision_score(y, p)) if len(np.unique(y)) > 1 else float("nan"),
        "brier": float(brier_score_loss(y, p)), "log_loss": float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))),
        "ece": erro_calibracao(y, p),
        f"precisao_top{int(top_frac * 100)}": float("nan") if sem_topo else float(y[sel].mean()),
        f"recall_top{int(top_frac * 100)}": float("nan") if sem_topo else float(y[sel].sum() / max(y.sum(), 1)),
        "media_prevista": float(p.mean()),
    }


def equidade(df: pd.DataFrame, p: np.ndarray, grupos=GRUPOS_EQUIDADE, top_frac: float = 0.3,
             min_n: int = 500) -> pd.DataFrame:
    """Por grupo: AUC, prevalência observada × média prevista e taxa de seleção no top-k global."""
    corte = np.quantile(p, 1 - top_frac)
    y = df[ALVO].astype(int).to_numpy()
    linhas = []
    for g in grupos:
        for valor, idx in df.groupby(g, observed=True).indices.items():
            if len(idx) < min_n or str(valor) in ("Ignorado", "Ignorada"):
                continue
            yy, pp = y[idx], p[idx]
            linhas.append({
                "atributo": g, "grupo": str(valor), "n": len(idx),
                "roc_auc": roc_auc_score(yy, pp) if len(np.unique(yy)) > 1 else np.nan,
                "observado": yy.mean(), "previsto": pp.mean(),
                "dif_calibracao_pp": (pp.mean() - yy.mean()) * 100,
                "selecionados_pct": (pp >= corte).mean() * 100,
                "recall_no_top": ((pp >= corte) & (yy == 1)).sum() / max(yy.sum(), 1) * 100,
            })
    colunas = ["atributo", "grupo", "n", "roc_auc", "observado", "previsto", "dif_calibracao_pp",
               "selecionados_pct", "recall_no_top"]
    return pd.DataFrame(linhas, columns=colunas).round(3)


# --- treino completo ----------------------------------------------------------------

@dataclass
class Resultado:
    modelos: dict[str, ModeloCalibrado]
    metricas_teste: pd.DataFrame
    metricas_validacao: pd.DataFrame
    drift_prevalencia: pd.DataFrame
    equidade: pd.DataFrame = field(default_factory=pd.DataFrame)
    importancia: pd.DataFrame = field(default_factory=pd.DataFrame)


def treinar(df: pd.DataFrame, seed: int = 42, amostra_importancia: int = 40_000) -> Resultado:
    tr, va, te = dividir(df)
    xtr, ytr = _xy(tr)
    xva, yva = _xy(va)
    xte, yte = _xy(te)

    est = {
        "baseline": DummyClassifier(strategy="prior").fit(xtr, ytr),
        "logistica": modelo_logistico().fit(xtr, ytr),
        "boosting": modelo_boosting(seed).fit(xtr, ytr),
    }
    modelos: dict[str, ModeloCalibrado] = {}
    m_val, m_te = {}, {}
    for nome, e in est.items():
        bruto = ModeloCalibrado(e, None, nome)
        m_val[nome] = metricas(yva, bruto.predict_proba(xva))
        cal = IsotonicRegression(out_of_bounds="clip").fit(bruto.prob_bruta(xva), yva) if nome != "baseline" else None
        modelos[nome] = ModeloCalibrado(e, cal, nome)
        m_te[nome] = metricas(yte, bruto.predict_proba(xte))
        if cal is not None:
            m_te[f"{nome}_calibrado"] = metricas(yte, modelos[nome].predict_proba(xte))

    melhor = modelos["boosting"]
    p_te = melhor.predict_proba(xte)
    eq = equidade(te.reset_index(drop=True), p_te)

    rng = np.random.default_rng(seed)
    idx = rng.choice(len(xte), size=min(amostra_importancia, len(xte)), replace=False)
    imp = permutation_importance(melhor.estimador, xte.iloc[idx], yte[idx], scoring="roc_auc",
                                 n_repeats=5, random_state=seed, n_jobs=1)
    importancia = pd.DataFrame({"feature": FEATURES, "queda_auc": imp.importances_mean,
                                "desvio": imp.importances_std}).sort_values("queda_auc", ascending=False)

    drift = df.groupby("ano")[ALVO].agg(["size", "mean"]).rename(columns={"size": "n", "mean": "prevalencia"})
    return Resultado(modelos, pd.DataFrame(m_te).T, pd.DataFrame(m_val).T, drift, eq, importancia)


def salvar(res: Resultado, destino: Path = MODELOS_DIR) -> dict:
    destino.mkdir(parents=True, exist_ok=True)
    joblib.dump(res.modelos["boosting"], destino / "reincidencia_boosting.joblib", compress=3)
    def limpo(d: pd.DataFrame) -> dict:
        return {k: {m: (None if pd.isna(v) else v) for m, v in linha.items()}
                for k, linha in d.round(4).to_dict(orient="index").items()}

    resumo = {
        "divisao": {"treino": [min(ANOS_TREINO), max(ANOS_TREINO)], "validacao": ANO_VALIDACAO, "teste": ANO_TESTE},
        "teste": limpo(res.metricas_teste),
        "validacao": limpo(res.metricas_validacao),
        "importancia": res.importancia.round(4).to_dict(orient="records"),
    }
    (destino / "metricas.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    res.equidade.to_csv(destino / "equidade.csv", index=False)
    return resumo


def carregar_modelo(destino: Path = MODELOS_DIR) -> ModeloCalibrado:
    return joblib.load(destino / "reincidencia_boosting.joblib")
