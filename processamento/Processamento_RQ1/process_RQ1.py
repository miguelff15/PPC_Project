#!/usr/bin/env python3
"""
Process RQ1 data

Use: 

python3 process_RQ1.py --m1 rq1_maquina1.json --m2 rq1_maquina2.json --out resultados_rq1   (with 2 complete files)

or

python3 process_RQ1.py --m1 rq1_maquina1.json rq1_maquina1_restante.json --m2 rq1_maquina2.json rq1_maquina2_restante.json 
        --out resultados_rq1   (with 4 files separated (2 with the first group and two with the other))

"""
import argparse
import glob
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

INSTANCE_ORDER = ["pr1002", "pr2392", "fnl4461", "rl5934"]
STRATEGY_ORDER = ["block", "cyclic", "dynamic16", "dynamic32", "dynamic64"]
MACHINES = ["Machine 1", "Machine 2"]
PALETTE = {
    "block": "#1f77b4",
    "cyclic": "#ff7f0e",
    "dynamic16": "#2ca02c",
    "dynamic32": "#d62728",
    "dynamic64": "#9467bd",
}
KEYS = ["machine", "instanceName", "strategy", "threads"]



def _find_secondary(sec, name):
    """Procura a metrica secundaria pelo nome (tolera prefixos do JMH)."""
    for k, v in sec.items():
        if k == name or k.endswith(":" + name) or k.endswith("." + name):
            return v.get("rawData")
    return None


def normalize_strategy(s):
    return "dynamic16" if s == "dynamic" else s


def load_jmh_file(path, machine_label):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    rows = []
    for e in data:
        params = e.get("params", {})
        raw = e["primaryMetric"]["rawData"]  # [fork][iteracao]
        unit = e["primaryMetric"]["scoreUnit"]
        sec = e.get("secondaryMetrics", {})
        cost = _find_secondary(sec, "finalCost")
        its = _find_secondary(sec, "iterations")

        inst = params.get("instanceName", "unknown")
        strat = normalize_strategy(params.get("strategy", e["benchmark"].split(".")[-1]))
        th = int(params.get("threads", 1))

        for fk, times in enumerate(raw):
            for i, t in enumerate(times):
                rows.append(
                    {
                        "machine": machine_label,
                        "source_file": os.path.basename(path),
                        "instanceName": inst,
                        "strategy": strat,
                        "threads": th,
                        "fork": fk + 1,
                        "iter": i + 1,
                        "time_ms": float(t),
                        "unit": unit,
                        "finalCost": float(cost[fk][i]) if cost is not None else np.nan,
                        "iterations": float(its[fk][i]) if its is not None else np.nan,
                    }
                )
    return pd.DataFrame(rows)


def load_machine_files(patterns, machine_label):
    paths = []
    for pat in patterns:
        matched = sorted(glob.glob(pat))
        if matched:
            paths.extend(matched)
        elif os.path.isfile(pat):
            paths.append(pat)

    paths = list(dict.fromkeys(paths))
    if not paths:
        sys.exit("Nenhum ficheiro encontrado (" + machine_label + "): " + ", ".join(patterns))

    print("[" + machine_label + "] A ler " + str(len(paths)) + " ficheiro(s): " + ", ".join(paths))
    df = pd.concat([load_jmh_file(p, machine_label) for p in paths], ignore_index=True)
    if (df["unit"] != "ms/op").any():
        print("AVISO [" + machine_label + "]: unidades diferentes de ms/op: " + str(df["unit"].unique()))
    return df


def ordered_instances(df):
    present = list(df["instanceName"].unique())
    ordered = [i for i in INSTANCE_ORDER if i in present]
    return ordered + sorted([i for i in present if i not in ordered])


def ordered_strategies(df):
    present = list(df["strategy"].unique())
    ordered = [s for s in STRATEGY_ORDER if s in present]
    return ordered + sorted([s for s in present if s not in ordered])


#analysis
def add_speedup(df, baseline):
    """Speedup por amostra = T_ref(1 thread) / T_N. Ver --baseline."""
    t1 = df[df["threads"] == 1]
    if t1.empty:
        sys.exit("Faltam dados com threads=1: nao e possivel calcular o speedup.")

    if baseline == "pooled":
        keys = ["machine", "instanceName"]
    else:
        keys = ["machine", "instanceName", "strategy"]

    base = t1.groupby(keys)["time_ms"].median().rename("t1_ref").reset_index()
    out = df.merge(base, on=keys, how="left")
    if out["t1_ref"].isna().any():
        missing = out[out["t1_ref"].isna()][keys].drop_duplicates()
        sys.exit("Faltam execucoes com threads=1 para:\n" + missing.to_string(index=False))

    out["speedup"] = out["t1_ref"] / out["time_ms"]
    out["efficiency"] = out["speedup"] / out["threads"]
    return out


def mwu_and_delta(x, y):
    """(p_two, p_x_less_y, p_x_greater_y, cliffs_delta). delta > 0: x tende a ser MAIOR que y."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) < 2 or len(y) < 2:
        return (1.0, 1.0, 1.0, 0.0)
    try:
        _, p_two = mannwhitneyu(x, y, alternative="two-sided")
        _, p_less = mannwhitneyu(x, y, alternative="less")
        _, p_greater = mannwhitneyu(x, y, alternative="greater")
    except ValueError:
        return (1.0, 1.0, 1.0, 0.0)
    n_gt = np.sum(x[:, None] > y[None, :])
    n_eq = np.sum(x[:, None] == y[None, :])
    delta = 2.0 * (n_gt + 0.5 * n_eq) / (len(x) * len(y)) - 1.0
    return (float(p_two), float(p_less), float(p_greater), float(delta))


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(np.argsort(p)):
        running = max(running, (m - rank) * p[idx])
        adj[idx] = min(1.0, running)
    return adj


def speedup_table(df):
    t = df.groupby(["machine", "instanceName", "threads", "strategy"])["speedup"].median().unstack("strategy")
    return t[ordered_strategies(df)].round(3)


def h1_tests(df, alpha, h1_dynamic, holm):
    """H1: alternativa (cyclic, dynamic*) vs block, Mann-Whitney unilateral sobre speedups por amostra."""
    others = [s for s in ordered_strategies(df) if s != "block"]
    rows = []
    for (mach, inst, th), g in df[df["threads"] > 1].groupby(["machine", "instanceName", "threads"]):
        block = g[g["strategy"] == "block"]["speedup"].to_numpy(dtype=float)
        if len(block) < 2:
            continue
        for other in others:
            x = g[g["strategy"] == other]["speedup"].to_numpy(dtype=float)
            if len(x) < 2:
                continue
            p_two, p_less, p_greater, delta = mwu_and_delta(x, block)
            rows.append(
                {
                    "machine": mach,
                    "instanceName": inst,
                    "threads": th,
                    "strategy": other,
                    "in_h1_family": other == "cyclic" or other == h1_dynamic,
                    "n_other": len(x),
                    "n_block": len(block),
                    "median_speedup_other": round(float(np.median(x)), 3),
                    "median_speedup_block": round(float(np.median(block)), 3),
                    "p_other_greater": p_greater,
                    "p_other_less": p_less,
                    "p_two_sided": p_two,
                    "cliffs_delta": round(delta, 3),
                }
            )
    res = pd.DataFrame(rows)
    if res.empty:
        return res

    fam = res["in_h1_family"].to_numpy()
    for src, dst in [("p_other_greater", "p_greater_holm"), ("p_other_less", "p_less_holm")]:
        res[dst] = np.nan
        if fam.any():
            res.loc[fam, dst] = holm_adjust(res.loc[fam, src].to_numpy())

    if holm:
        res["p_greater_used"] = res["p_greater_holm"].fillna(res["p_other_greater"])
        res["p_less_used"] = res["p_less_holm"].fillna(res["p_other_less"])
    else:
        res["p_greater_used"] = res["p_other_greater"]
        res["p_less_used"] = res["p_other_less"]

    faster = res["median_speedup_other"] >= res["median_speedup_block"]
    res["supports_H1"] = (res["p_greater_used"] < alpha) & faster
    res["falsifies_H1"] = (res["p_less_used"] < alpha) & ~faster
    res["verdict"] = np.where(res["supports_H1"], ">", np.where(res["falsifies_H1"], "<", "ns"))
    res["p_tail"] = np.where(faster, res["p_greater_used"], res["p_less_used"])

    res["_s"] = res["strategy"].map({s: i for i, s in enumerate(STRATEGY_ORDER)}).fillna(99)
    res = res.sort_values(["machine", "instanceName", "threads", "_s"]).drop(columns="_s")
    return res.reset_index(drop=True)


def print_h1_summary(res, alpha, holm):
    if res.empty:
        print("Sem dados suficientes (precisa de threads > 1 e da estrategia block).")
        return
    corr = "Holm na familia H1" if holm else "sem correcao"
    print("\n== Resumo H1 (alpha = " + str(alpha) + ", " + corr + ") ==")
    print("   '>' alternativa significativamente mais rapida que block | '<' block significativamente melhor | ns")
    for (mach, strat), g in res.groupby(["machine", "strategy"]):
        n = len(g)
        s = int(g["supports_H1"].sum())
        f = int(g["falsifies_H1"].sum())
        tag = " (familia H1)" if bool(g["in_h1_family"].iloc[0]) else " (sensibilidade)"
        print("   " + mach + " | " + strat.ljust(10) + " suporta " + str(s) + "/" + str(n) +
              " | block melhor " + str(f) + "/" + str(n) + " | n.s. " + str(n - s - f) + "/" + str(n) + tag)

    fam = res[res["in_h1_family"]]
    for mach, g in fam.groupby("machine"):
        n_f = int(g["falsifies_H1"].sum())
        if n_f == 0:
            print("   " + mach + ": block nunca significativamente melhor -> H1 NAO falsificada nesta maquina.")
        else:
            print("   " + mach + ": block significativamente melhor em " + str(n_f) + " celula(s) -> verifica-as:")
            print(g[g["falsifies_H1"]][["instanceName", "threads", "strategy", "median_speedup_other",
                                        "median_speedup_block", "p_less_used"]].to_string(index=False))


def sanity(df_all):
    """Para a mesma instancia, todas as execucoes (e todas as estrategias) dao o mesmo custo e iteracoes."""
    if df_all["finalCost"].isna().all():
        return pd.DataFrame()
    per = (
        df_all.groupby(["machine", "instanceName", "strategy"])[["finalCost", "iterations"]]
        .nunique()
        .rename(columns={"finalCost": "distinct_cost", "iterations": "distinct_iters"})
        .reset_index()
    )
    cross = (
        df_all.groupby(["machine", "instanceName"])[["finalCost", "iterations"]]
        .nunique()
        .rename(columns={"finalCost": "distinct_cost_all_strats", "iterations": "distinct_iters_all_strats"})
        .reset_index()
    )
    return per.merge(cross, on=["machine", "instanceName"])


# plots
def _ylim_linear(df_inst, col, include_ideal):
    vals = df_inst[col].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return (0.0, 10.0)
    ymax = float(np.max(vals)) * 1.12
    if include_ideal:
        ymax = max(ymax, float(df_inst["threads"].max()) * 1.05)
    return (0.0, ymax)


def _ylim_log(df_inst, col):
    vals = df_inst[col].to_numpy(dtype=float)
    pos = vals[vals > 0]
    if len(pos) == 0:
        return (1.0, 1000.0)
    return (max(0.1, float(np.min(pos)) * 0.65), float(np.max(pos)) * 1.45)


def plot_grid_metric(df, metric_col, ylabel, out_prefix, outdir, ideal=False, logy=False):
    instances = ordered_instances(df)
    strategies = ordered_strategies(df)
    n_rows = len(instances)

    fig, axes = plt.subplots(n_rows, 2, figsize=(10.0, 2.0 * n_rows), squeeze=False)

    for r_idx, inst in enumerate(instances):
        df_inst = df[df["instanceName"] == inst]
        ylim = _ylim_log(df_inst, metric_col) if logy else _ylim_linear(df_inst, metric_col, ideal)
        n_cities = "".join(c for c in inst if c.isdigit())

        for c_idx, mach in enumerate(MACHINES):
            ax = axes[r_idx][c_idx]
            gm = df_inst[df_inst["machine"] == mach]
            threads_list = sorted(gm["threads"].unique())
            if not threads_list:
                ax.axis("off")
                continue

            for strat in strategies:
                gs = gm[gm["strategy"] == strat]
                if gs.empty:
                    continue
                s = gs.groupby("threads")[metric_col]
                med = s.median()
                lo, hi = s.quantile(0.25), s.quantile(0.75)
                col = PALETTE.get(strat, "#333333")
                ax.plot(med.index, med.values, marker="o", markersize=3.6, linewidth=1.4, color=col, label=strat)
                ax.fill_between(med.index, lo.values, hi.values, color=col, alpha=0.14)

            if ideal:
                ax.plot(threads_list, threads_list, color="black", linestyle=":", linewidth=1.0, label="Ideal (y=x)")

            ax.set_xscale("log", base=2)
            ax.set_xticks(threads_list)
            ax.get_xaxis().set_major_formatter(ticker.ScalarFormatter())
            if logy:
                ax.set_yscale("log")
            ax.set_ylim(ylim)
            ax.tick_params(axis="both", labelsize=8)
            ax.grid(True, which="major", alpha=0.3)

            if r_idx == 0:
                ax.set_title(mach, fontsize=10, fontweight="bold", pad=6)
            if c_idx == 0:
                ax.set_ylabel(inst + " (n=" + n_cities + ")\n" + ylabel, fontsize=8.5, fontweight="bold")
            else:
                ax.set_yticklabels([])
            if r_idx == n_rows - 1:
                ax.set_xlabel("Threads (N)", fontsize=9)

    handles, labels = [], []
    for row in axes:
        for ax in row:
            h, l = ax.get_legend_handles_labels()
            if h:
                handles, labels = h, l
                break
        if handles:
            break
    fig.legend(handles, labels, loc="upper center", ncol=min(len(handles), 6), frameon=False,
               fontsize=8.5, bbox_to_anchor=(0.5, 0.998))
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.93], h_pad=0.6, w_pad=0.35)

    base = outdir + "/" + out_prefix
    fig.savefig(base + ".pdf")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m1", nargs="+", required=True, help="ficheiro(s) JSON do RQ1 para Machine 1 (principal e restante)")
    ap.add_argument("--m2", nargs="+", required=True, help="ficheiro(s) JSON do RQ1 para Machine 2 (principal e restante)")
    ap.add_argument("--out", default="resultados_rq1_comparativo", help="pasta de saida")
    ap.add_argument("--alpha", type=float, default=0.025, help="nivel de significancia (default: 0.025)")
    ap.add_argument("--threads", nargs="+", type=int, default=[2, 4, 8, 16],
                    help="threads a incluir nos resultados e graficos (default: 2 4 8 16)")
    ap.add_argument("--strategies", nargs="+", default=None,
                    help="estrategias a incluir (default: todas as presentes; block e obrigatoria)")
    ap.add_argument("--baseline", choices=["pooled", "own"], default="pooled",
                    help="referencia do speedup: pooled = mediana de T(1 thread) de todas as estrategias (default); own = da propria estrategia")
    ap.add_argument("--h1-dynamic", default="dynamic16",
                    help="variante de dynamic que entra na familia H1 junto com cyclic (default: dynamic16)")
    ap.add_argument("--holm", action="store_true", help="correcao de Holm na familia H1 (por direcao)")
    ap.add_argument("--ideal", action="store_true", help="desenhar a linha de speedup ideal (y=x) nos graficos")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 30)

    df = pd.concat(
        [load_machine_files(args.m1, "Machine 1"), load_machine_files(args.m2, "Machine 2")],
        ignore_index=True,
    )

    if args.strategies:
        wanted = [normalize_strategy(s) for s in args.strategies]
        df = df[df["strategy"].isin(wanted)].copy()
    if df.empty:
        sys.exit("Sem dados depois do filtro de estrategias.")
    if "block" not in set(df["strategy"]):
        sys.exit("A estrategia block e necessaria (e a referencia do H1).")

    # Verificacoes dos dados carregados
    dup = df.groupby(KEYS)["source_file"].nunique()
    if (dup > 1).any():
        print("AVISO: combinacoes presentes em mais de um ficheiro (amostras duplicadas?):")
        print(dup[dup > 1].to_string())
    counts = df.groupby(KEYS).size()
    print("\n== Amostras por combinacao (esperado: 30) ==")
    print(counts.value_counts().rename("n de combinacoes").to_string())

    # Speedup com threads=1 presente, so depois se filtra por threads
    df_all = add_speedup(df, args.baseline)
    san = sanity(df_all)
    df = df_all[df_all["threads"].isin(args.threads)].copy()
    if df.empty:
        sys.exit("Nenhuma amostra para threads=" + str(args.threads))

    sp = speedup_table(df)
    sp.to_csv(args.out + "/speedup_mediana_rq1_m1_m2.csv")
    print("\n== Speedup mediano (baseline: " + args.baseline + ") ==")
    print(sp.to_string())

    h1 = h1_tests(df, args.alpha, args.h1_dynamic, args.holm)
    h1.to_csv(args.out + "/teste_h1_m1_m2.csv", index=False)
    print("\n== Teste H1 (Mann-Whitney U unilateral, alternativa vs block) ==")
    if not h1.empty:
        show = h1[["machine", "instanceName", "threads", "strategy", "in_h1_family",
                   "median_speedup_other", "median_speedup_block", "p_other_greater", "p_other_less",
                   "cliffs_delta", "verdict"]]
        print(show.round(5).to_string(index=False))
    print_h1_summary(h1, args.alpha, args.holm)

    if not san.empty:
        san.to_csv(args.out + "/sanidade_rq1_m1_m2.csv", index=False)
        print("\n== Sanidade: nr de valores distintos de finalCost/iterations (tem de ser 1) ==")
        print(san.to_string(index=False))
        cols = ["distinct_cost", "distinct_iters", "distinct_cost_all_strats", "distinct_iters_all_strats"]
        if (san[cols] > 1).any().any():
            print("AVISO: custo/iteracoes variam entre execucoes ou estrategias. Verifica o desempate no merge.")

    plot_grid_metric(df, "speedup", "Speedup", "rq1_speedup_m1_m2", args.out, ideal=args.ideal, logy=False)
    plot_grid_metric(df, "time_ms", "Time (ms)", "rq1_wallclock_m1_m2", args.out, ideal=False, logy=True)

    print("\nGraficos (.pdf) e CSVs gerados em: " + args.out + "/")


if __name__ == "__main__":
    main()