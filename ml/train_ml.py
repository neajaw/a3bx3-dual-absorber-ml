"""
A3BX3 dual-absorber screen: ML on SCAPS results.

Usage:
    python ml/train_ml.py [data/results.csv]
Reads data/absorbers.csv and data/transport_layers.csv for the descriptors.
Writes into results/ml/: metrics.csv, metrics_per_fold.csv, importance.csv, top50_simulated.csv, figures.

The model sees physical descriptors only, never material names, so it can be
asked about a material it was not trained on. Each model is tested five ways:
  random      5-fold random split (interpolation)
  absorber    leave one absorber out (all devices containing it, top or bottom)
  ETL         leave one ETL out
  HTL         leave one HTL out
  halide      leave one halide out (all devices with a Cl, Br or I absorber)
"""
import os, sys
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import RidgeCV
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import KFold
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, r2_score
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HERE = str(ROOT / "data")
OUT = str(ROOT / "results" / "ml")
TARGET = "PCE_pct"
SEED = 0


def load(results_csv):
    df = pd.read_csv(results_csv)
    df = df[df["status"] == "ok"].copy()
    ab = pd.read_csv(os.path.join(HERE, "absorbers.csv")).set_index("absorber")
    tl = pd.read_csv(os.path.join(HERE, "transport_layers.csv")).set_index("layer")

    feats = pd.DataFrame(index=df.index)
    for pos in ["top", "bottom"]:
        a = ab.loc[df[f"{pos}_absorber"]].reset_index(drop=True)
        a.index = df.index
        feats[f"{pos}_Eg"] = a["Eg_eV"]
        feats[f"{pos}_chi"] = a["chi_eV"]
        feats[f"{pos}_me"] = a["me"]
        feats[f"{pos}_mh"] = a["mh"]
        feats[f"{pos}_logNc"] = np.log10(a["Nc_cm-3"])
        feats[f"{pos}_logNv"] = np.log10(a["Nv_cm-3"])
    for role in ["ETL", "HTL"]:
        t = tl.loc[df[role]].reset_index(drop=True)
        t.index = df.index
        feats[f"{role}_Eg"] = t["Eg_eV"]
        feats[f"{role}_chi"] = t["chi_eV"]
        feats[f"{role}_eps"] = t["eps"]
        feats[f"{role}_logNc"] = np.log10(t["Nc_cm-3"])
        feats[f"{role}_logNv"] = np.log10(t["Nv_cm-3"])
        feats[f"{role}_logmun"] = np.log10(t["mu_n_cm2Vs"])
        feats[f"{role}_logmup"] = np.log10(t["mu_p_cm2Vs"])
        feats[f"{role}_logdop"] = np.log10(t["doping_cm-3"])
    for c in ["CBO_ETL_top_eV", "CBO_top_bottom_eV", "VBO_top_bottom_eV", "VBO_bottom_HTL_eV"]:
        feats[c] = df[c]
    feats["dEg"] = feats["top_Eg"] - feats["bottom_Eg"]

    groups = {
        "absorber": None,  # handled specially: device belongs to two absorbers
        "ETL": df["ETL"].values,
        "HTL": df["HTL"].values,
        "halide": None,
    }
    halide = {n: r["X"] for n, r in ab.iterrows()}
    df["top_X"] = df["top_absorber"].map(halide)
    df["bottom_X"] = df["bottom_absorber"].map(halide)
    return df, feats, groups


def splits(df, kind):
    """Yield (name, train_mask, test_mask)."""
    n = len(df)
    if kind == "random":
        for i, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=SEED).split(np.arange(n))):
            m_tr = np.zeros(n, bool); m_tr[tr] = True
            yield f"fold{i+1}", m_tr, ~m_tr
    elif kind == "absorber":
        for a in sorted(set(df["top_absorber"]) | set(df["bottom_absorber"])):
            te = ((df["top_absorber"] == a) | (df["bottom_absorber"] == a)).values
            yield a, ~te, te
    elif kind in ("ETL", "HTL"):
        for g in sorted(df[kind].unique()):
            te = (df[kind] == g).values
            yield g, ~te, te
    elif kind == "halide":
        for x in ["Cl", "Br", "I"]:
            te = ((df["top_X"] == x) | (df["bottom_X"] == x)).values
            yield x, ~te, te


def models():
    return {
        "linear_offsets": None,  # physics baseline, built per fold on a feature subset
        "random_forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=2, n_jobs=-1, random_state=SEED),
        "gradient_boosting": HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, random_state=SEED),
    }


BASELINE_COLS = ["bottom_Eg", "top_Eg", "CBO_ETL_top_eV", "CBO_top_bottom_eV",
                 "VBO_top_bottom_eV", "VBO_bottom_HTL_eV"]


def topk_hit(y_true, y_pred, k=20):
    k = min(k, len(y_true))
    if k == 0:
        return np.nan
    true_top = set(np.argsort(-y_true)[:k])
    pred_top = set(np.argsort(-y_pred)[:k])
    return len(true_top & pred_top) / k


def main(results_csv):
    os.makedirs(OUT, exist_ok=True)
    df, X, _ = load(results_csv)
    y = df[TARGET].values
    print(f"{len(df)} devices with results; target = {TARGET}")

    rows, preds = [], []
    for kind in ["random", "absorber", "ETL", "HTL", "halide"]:
        for mname, proto in models().items():
            yp_all = np.full(len(y), np.nan)
            for gname, tr, te in splits(df, kind):
                if tr.sum() < 20 or te.sum() == 0:
                    continue
                if mname == "linear_offsets":
                    cols = BASELINE_COLS
                    # quadratic terms let the baseline capture an optimum offset
                    Xtr = pd.concat([X.loc[tr, cols], X.loc[tr, cols] ** 2], axis=1).values
                    Xte = pd.concat([X.loc[te, cols], X.loc[te, cols] ** 2], axis=1).values
                    m = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-3, 3, 13)))
                else:
                    Xtr, Xte = X[tr].values, X[te].values
                    from sklearn.base import clone
                    m = clone(proto)
                m.fit(Xtr, y[tr])
                yp = m.predict(Xte)
                yp_all[te] = yp if kind == "random" else yp_all[te]
                rows.append(dict(split=kind, held_out=gname, model=mname, n_test=int(te.sum()),
                                 MAE=mean_absolute_error(y[te], yp),
                                 R2=r2_score(y[te], yp) if te.sum() > 1 else np.nan,
                                 spearman=spearmanr(y[te], yp)[0] if te.sum() > 2 else np.nan,
                                 top20_hit=topk_hit(y[te], yp)))
            if kind == "random":
                preds.append(pd.DataFrame({"file": df["file"].values, "model": mname,
                                           "true": y, "pred_random_cv": yp_all}))

    per_fold = pd.DataFrame(rows)
    per_fold.to_csv(f"{OUT}/metrics_per_fold.csv", index=False)
    summary = (per_fold.groupby(["split", "model"])[["MAE", "R2", "spearman", "top20_hit"]]
               .mean().round(3).reset_index())
    order = {"random": 0, "absorber": 1, "ETL": 2, "HTL": 3, "halide": 4}
    summary = summary.sort_values(["split", "model"], key=lambda s: s.map(order) if s.name == "split" else s)
    summary.to_csv(f"{OUT}/metrics.csv", index=False)
    pd.concat(preds).to_csv(f"{OUT}/predictions_random_cv.csv", index=False)
    print("\nMean over held-out groups:\n", summary.to_string(index=False))

    # importance on the full data with the best flexible model
    gb = HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, random_state=SEED).fit(X.values, y)
    pi = permutation_importance(gb, X.values, y, n_repeats=10, random_state=SEED, n_jobs=-1)
    imp = pd.DataFrame({"feature": X.columns, "importance": pi.importances_mean,
                        "std": pi.importances_std}).sort_values("importance", ascending=False)
    imp.to_csv(f"{OUT}/importance.csv", index=False)

    # ranked shortlist from the full model (for the fresh-SCAPS validation loop)
    df_out = df[["file", "top_absorber", "bottom_absorber", "ETL", "HTL", TARGET]].copy()
    df_out["predicted"] = gb.predict(X.values)
    df_out.sort_values(TARGET, ascending=False).head(50).to_csv(f"{OUT}/top50_simulated.csv", index=False)

    # figure 1: R2 by split and model
    fig, ax = plt.subplots(figsize=(7.5, 4))
    piv = summary.pivot(index="split", columns="model", values="R2").reindex(order.keys())
    piv.plot.bar(ax=ax, width=0.8)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_ylabel(f"R² for {TARGET} (mean over held-out groups)")
    ax.set_xlabel("What is held out")
    ax.set_title("Prediction accuracy by what is held out of training")
    ax.legend(frameon=False, fontsize=8)
    plt.xticks(rotation=0)
    fig.tight_layout(); fig.savefig(f"{OUT}/r2_by_split.png", dpi=200)

    # figure 2: permutation importance (top 12)
    top = imp.head(12)[::-1]
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.barh(top["feature"], top["importance"], xerr=top["std"], color="#4C72B0")
    ax.set_xlabel(f"Drop in R² when shuffled ({TARGET})")
    ax.set_title("Which descriptors the model relies on")
    fig.tight_layout(); fig.savefig(f"{OUT}/importance.png", dpi=200)
    print(f"\nWrote results to {OUT}/")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "data" / "results.csv"))
