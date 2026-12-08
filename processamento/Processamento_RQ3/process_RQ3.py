#!/usr/bin/env python3
"""
Process RQ3 data

Use:
python3 process_RQ3.py --m1 rq3_maquina1.json --base-m1 rq1_maquina1.json --m2 rq3_maquina2.json --base-m2 
rq1_maquina2.json --out resultados_rq3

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
STRATEGY_ORDER = ["block", "cyclic", "dynamic16", "dynamic"]


def _find_secondary(sec, name):
    for k, v in sec.items():
        if k == name or k.endswith(":" + name) or k.endswith("." + name):
            return v.get("rawData")
    return None


def _parse_bool(val, default):
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() == "true"


def load_jmh_file(path, machine_label, default_optimized):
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
        opt = _parse_bool(params.get("optimized"), default_optimized)

        inst = params.get("instanceName", "unknown")
        strat = params.get("strategy", e["benchmark"].split(".")[-1])
        th = int(params.get("threads", 1))

        for fk, times in enumerate(raw):
            for i, t in enumerate(times):
                rows.append(
                    {
                        "machine": machine_label,
                        "source_file": os.path.basename(path),
                        "instanceName": inst,
                        "strategy": strat,
                        "optimized": opt,
                        "threads": th,
                        "fork": fk + 1,
                        "iter": i + 1,
                        "time_ms": float(t),
                        "unit": unit,
                        "finalCost": float(cost[fk][i]) if cost is not None else np.nan,
                        "iterations": int(round(its[fk][i])) if its is not None else np.nan,
                    }
                )
    return pd.DataFrame(rows)


def load_machine_files(patterns, machine_label, default_optimized, tag):
    paths = []
    for pat in patterns:
        matched = sorted(glob.glob(pat))
        if matched:
            paths.extend(matched)
        elif os.path.isfile(pat):
            paths.append(pat)

    paths = list(dict.fromkeys(paths))
    if not paths:
        sys.exit("Nenhum ficheiro encontrado (" + machine_label + " - " + tag + "): " + ", ".join(patterns))

    print("[" + machine_label + " | " + tag + "] A ler " + str(len(paths)) + " ficheiro(s): " + ", ".join(paths))
    df = pd.concat([load_jmh_file(p, machine_label, default_optimized) for p in paths], ignore_index=True)
    if (df["unit"] != "ms/op").any():
        print("AVISO [" + machine_label + "]: unidades diferentes de ms/op: " + str(df["unit"].unique()))
    return df


def ordered_instances(df):
    present = list(df["instanceName"].unique())
    ordered = [inst for inst in INSTANCE_ORDER if inst in present]
    extras = sorted([inst for inst in present if inst not in ordered])
    return ordered + extras


def ordered_strategies(df):
    present = list(df["strategy"].unique())
    ordered = [st for st in STRATEGY_ORDER if st in present]
    extras = sorted([st for st in present if st not in ordered])
    return ordered + extras


#Análise
def add_speedup(df):
    """Speedup relativo = mediana(T_1thread, mesma maquina, instancia, estrategia e modo) / T_N."""
    base = (
        df[df["threads"] == 1]
        .groupby(["machine", "instanceName", "strategy", "optimized"])["time_ms"]
        .median()
        .rename("t1_median")
        .reset_index()
    )
    if base.empty:
        sys.exit("Faltam dados com threads=1: nao e possivel calcular o speedup relativo.")

    out = df.merge(base, on=["machine", "instanceName", "strategy", "optimized"], how="left")
    if out["t1_median"].isna().any():
        missing = out[out["t1_median"].isna()][["machine", "instanceName", "strategy", "optimized"]].drop_duplicates()
        sys.exit("Faltam execucoes com threads=1 para:\n" + missing.to_string(index=False))

    out["speedup"] = out["t1_median"] / out["time_ms"]
    out["efficiency"] = out["speedup"] / out["threads"]
    return out


def holm_adjust(p):
    """P-values ajustados pelo metodo de Holm-Bonferroni (controla FWER)."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(np.argsort(p)):
        running = max(running, (m - rank) * p[idx])
        adj[idx] = min(1.0, running)
    return adj


def _mwu_and_delta(x, y):
    """Devolve (p_two_sided, p_x_less_y, p_x_greater_y, cliffs_delta_x_vs_y).
    Nota: cliffs_delta > 0 significa que x tende a ser MAIOR que y;
    cliffs_delta < 0 significa que x tende a ser MENOR que y.
    """
    x_arr = np.asarray(x, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    if len(x_arr) < 2 or len(y_arr) < 2:
        return (1.0, 1.0, 1.0, 0.0)
    try:
        _, p_two = mannwhitneyu(x_arr, y_arr, alternative="two-sided")
        _, p_less = mannwhitneyu(x_arr, y_arr, alternative="less")
        _, p_greater = mannwhitneyu(x_arr, y_arr, alternative="greater")
        n_gt = np.sum(x_arr[:, None] > y_arr[None, :])
        n_eq = np.sum(x_arr[:, None] == y_arr[None, :])
        cles_gt = float(n_gt + 0.5 * n_eq) / float(len(x_arr) * len(y_arr))
        delta = 2.0 * cles_gt - 1.0
        return (float(p_two), float(p_less), float(p_greater), float(delta))
    except ValueError:
        return (1.0, 1.0, 1.0, 0.0)


def comparison_table_rq3(df, alpha=0.025):
    """Compara lado a lado Base (sem podas) vs Otimizado (com podas) por estrategia via Mann-Whitney U.

    Os p-values unilaterais sao ajustados por Holm dentro de cada familia (tempo; speedup opt<base;
    speedup opt>base), usando apenas as linhas com threads > 1. As flags de significancia usam o p
    ajustado e o nivel alpha (por afirmacao).
    """
    rows = []
    for (mach, inst, strat, th), g in df.groupby(["machine", "instanceName", "strategy", "threads"]):
        g_base = g[~g["optimized"]]
        g_opt = g[g["optimized"]]
        if g_base.empty or g_opt.empty:
            continue

        t_base = g_base["time_ms"].to_numpy(dtype=float)
        t_opt = g_opt["time_ms"].to_numpy(dtype=float)
        s_base = g_base["speedup"].to_numpy(dtype=float)
        s_opt = g_opt["speedup"].to_numpy(dtype=float)

        med_t_base = float(np.median(t_base))
        iqr_t_base = float(np.percentile(t_base, 75) - np.percentile(t_base, 25))
        med_t_opt = float(np.median(t_opt))
        iqr_t_opt = float(np.percentile(t_opt, 75) - np.percentile(t_opt, 25))

        med_s_base = float(np.median(s_base))
        iqr_s_base = float(np.percentile(s_base, 75) - np.percentile(s_base, 25))
        med_s_opt = float(np.median(s_opt))
        iqr_s_opt = float(np.percentile(s_opt, 75) - np.percentile(s_opt, 25))

        gain_x = (med_t_base / med_t_opt) if med_t_opt > 0 else np.nan
        speedup_diff = med_s_opt - med_s_base
        speedup_ratio = (med_s_opt / med_s_base) if med_s_base > 0 else np.nan

        p_t_two, p_t_opt_less, _, delta_t = _mwu_and_delta(t_opt, t_base)
        p_s_two, p_s_opt_less, p_s_opt_gt, delta_s = _mwu_and_delta(s_opt, s_base)

        rows.append(
            {
                "machine": mach,
                "instanceName": inst,
                "strategy": strat,
                "threads": th,
                "n_base": len(t_base),
                "n_opt": len(t_opt),
                "median_ms_base": round(med_t_base, 2),
                "iqr_ms_base": round(iqr_t_base, 2),
                "median_ms_opt": round(med_t_opt, 2),
                "iqr_ms_opt": round(iqr_t_opt, 2),
                "wallclock_gain_x": round(gain_x, 2),
                "p_mwu_time_two": p_t_two,
                "p_mwu_time_opt_faster": p_t_opt_less,
                "cliffs_delta_time": round(delta_t, 3),
                "median_speedup_base": round(med_s_base, 3),
                "iqr_speedup_base": round(iqr_s_base, 3),
                "median_speedup_opt": round(med_s_opt, 3),
                "iqr_speedup_opt": round(iqr_s_opt, 3),
                "speedup_diff_opt_minus_base": round(speedup_diff, 3),
                "speedup_ratio_opt_over_base": round(speedup_ratio, 4),
                "p_mwu_speedup_two": p_s_two,
                "p_mwu_speedup_opt_less": p_s_opt_less,
                "p_mwu_speedup_opt_greater": p_s_opt_gt,
                "cliffs_delta_speedup": round(delta_s, 3),
            }
        )
    if not rows:
        return pd.DataFrame()

    out = pd.DataFrame(rows).sort_values(["machine", "instanceName", "strategy", "threads"]).reset_index(drop=True)

    # Holm dentro de cada familia (apenas threads > 1: com 1 thread o speedup e 1 por construcao)
    mask = (out["threads"] > 1).to_numpy()
    for src in ["p_mwu_time_opt_faster", "p_mwu_speedup_opt_less", "p_mwu_speedup_opt_greater"]:
        dst = src + "_holm"
        out[dst] = np.nan
        if mask.any():
            out.loc[mask, dst] = holm_adjust(out.loc[mask, src].to_numpy(dtype=float))

    out["time_opt_faster_sig"] = (out["p_mwu_time_opt_faster_holm"] < alpha) & (out["median_ms_opt"] < out["median_ms_base"])
    out["speedup_degraded_sig"] = (out["p_mwu_speedup_opt_less_holm"] < alpha) & (out["median_speedup_opt"] < out["median_speedup_base"])
    # speedup com pruning significativamente maior
    out["speedup_improved_sig"] = (out["p_mwu_speedup_opt_greater_holm"] < alpha) & (out["median_speedup_opt"] > out["median_speedup_base"])
    return out




def sanity_quality(df):
    """Verifica determinismo intra-modo e calcula o gap percentual de custo da rota (opt vs base)."""
    if df["finalCost"].isna().all():
        return pd.DataFrame()

    s = (
        df.groupby(["machine", "instanceName", "strategy", "optimized"])[["finalCost", "iterations"]]
        .agg(
            distinct_cost=("finalCost", "nunique"),
            cost=("finalCost", "first"),
            distinct_iters=("iterations", "nunique"),
            iters=("iterations", "first"),
        )
        .reset_index()
    )

    base_map = {}
    for _, r in s[~s["optimized"]].iterrows():
        base_map[(r["machine"], r["instanceName"], r["strategy"])] = r["cost"]

    gaps = []
    for _, r in s.iterrows():
        key = (r["machine"], r["instanceName"], r["strategy"])
        if r["optimized"] and key in base_map and base_map[key] > 0:
            gap = 100.0 * (r["cost"] - base_map[key]) / base_map[key]
            gaps.append(round(float(gap), 3))
        else:
            gaps.append(0.0)
    s["cost_gap_vs_base_pct"] = gaps
    return s.sort_values(["machine", "instanceName", "strategy", "optimized"]).reset_index(drop=True)


#gráficos
def _compute_row_ylim_linear(df_inst, col, include_ideal=False):
    vals = df_inst[col].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return (0.0, 10.0)
    ymax = float(np.max(vals)) * 1.12
    if include_ideal:
        max_th = float(df_inst["threads"].max())
        ymax = max(ymax, max_th * 1.05)
    return (0.0, ymax)


def _compute_row_ylim_log(df_inst, col):
    vals = df_inst[col].to_numpy(dtype=float)
    pos = vals[vals > 0]
    if len(pos) == 0:
        return (1.0, 1000.0)
    return (max(0.1, float(np.min(pos)) * 0.65), float(np.max(pos)) * 1.45)


def plot_grid_metric(df, metric_col, ylabel, out_prefix, outdir, ideal=False, logy=False):
    """Grelha 4x2 (4 instancias x 2 maquinas) comparando Base vs Opt para block, cyclic e dynamic16."""
    instances = ordered_instances(df)
    strategies = ordered_strategies(df)
    machines = ["Machine 1", "Machine 2"]
    n_rows = len(instances)

    fig, axes = plt.subplots(n_rows, 2, figsize=(10.0, 1.65 * n_rows), squeeze=False)
    palette = {
        "block": "#1f77b4",
        "cyclic": "#ff7f0e",
        "dynamic16": "#2ca02c",
        "dynamic": "#2ca02c",
    }

    for r_idx, inst in enumerate(instances):
        df_inst = df[df["instanceName"] == inst]
        ylim = _compute_row_ylim_log(df_inst, metric_col) if logy else _compute_row_ylim_linear(df_inst, metric_col, include_ideal=ideal)
        n_cities = "".join(c for c in inst if c.isdigit())

        for c_idx, mach in enumerate(machines):
            ax = axes[r_idx][c_idx]
            gm = df_inst[df_inst["machine"] == mach]
            threads_list = sorted(gm["threads"].unique())

            for strat in strategies:
                col = palette.get(strat, "#333333")
                for opt in [False, True]:
                    gs = gm[(gm["strategy"] == strat) & (gm["optimized"] == opt)]
                    if gs.empty:
                        continue
                    s = gs.groupby("threads")[metric_col]
                    med = s.median()
                    lo, hi = s.quantile(0.25), s.quantile(0.75)

                    mode_lbl = "Opt" if opt else "Base"
                    ls = "-" if opt else "--"
                    mk = "o" if opt else "s"
                    lw = 1.6 if opt else 1.2
                    lbl = strat + " (" + mode_lbl + ")"

                    ax.plot(
                        med.index,
                        med.values,
                        linestyle=ls,
                        marker=mk,
                        markersize=3.6,
                        linewidth=lw,
                        color=col,
                        label=lbl,
                    )
                    ax.fill_between(med.index, lo.values, hi.values, color=col, alpha=0.10 if not opt else 0.16)

            if ideal and len(threads_list) > 0:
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

    handles, leg_labels = axes[0][0].get_legend_handles_labels()
    ncol_leg = 4 if len(handles) > 6 else 3
    fig.legend(handles, leg_labels, loc="upper center", ncol=ncol_leg, frameon=False, fontsize=8.2, bbox_to_anchor=(0.5, 0.998))
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.915], h_pad=0.55, w_pad=0.35)

    base = outdir + "/" + out_prefix
    fig.savefig(base + ".pdf")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m1", nargs="+", required=True, help="ficheiro(s) JSON do RQ3 para Machine 1")
    ap.add_argument("--m2", nargs="+", required=True, help="ficheiro(s) JSON do RQ3 para Machine 2")
    ap.add_argument("--base-m1", nargs="+", default=None, help="ficheiro(s) JSON RQ1 (sem podas) para Machine 1, se nao estiverem no JSON RQ3")
    ap.add_argument("--base-m2", nargs="+", default=None, help="ficheiro(s) JSON RQ1 (sem podas) para Machine 2, se nao estiverem no JSON RQ3")
    ap.add_argument(
        "--strategies",
        nargs="+",
        default=["block", "cyclic", "dynamic16", "dynamic"],
        help="estrategias a incluir (default: block cyclic dynamic16 dynamic; usa 'all' para nao filtrar)",
    )
    ap.add_argument(
        "--threads",
        nargs="+",
        type=int,
        default=[2, 4, 8, 16],
        help="threads a incluir nos resultados e graficos (default: 2 4 8 16)",
    )
    ap.add_argument("--out", default="resultados_rq3_comparativo", help="pasta de saida")
    ap.add_argument(
        "--alpha",
        type=float,
        default=0.025,
        help="nivel de significancia POR AFIRMACAO da H3 (0.05/2: tempo e speedup); aplicado aos p-values ajustados por Holm (default: 0.025)",
    )
    ap.add_argument("--small-n", type=int, default=3000, help="limiar de n cidades abaixo do qual a instancia e 'pequena' (default: 3000)")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 40)

    has_sep_base = (args.base_m1 is not None) or (args.base_m2 is not None)
    df_m1 = load_machine_files(args.m1, "Machine 1", default_optimized=has_sep_base, tag="RQ3")
    if args.base_m1:
        b1 = load_machine_files(args.base_m1, "Machine 1", default_optimized=False, tag="Baseline")
        df_m1 = pd.concat([b1, df_m1], ignore_index=True)

    df_m2 = load_machine_files(args.m2, "Machine 2", default_optimized=has_sep_base, tag="RQ3")
    if args.base_m2:
        b2 = load_machine_files(args.base_m2, "Machine 2", default_optimized=False, tag="Baseline")
        df_m2 = pd.concat([b2, df_m2], ignore_index=True)

    df = pd.concat([df_m1, df_m2], ignore_index=True)

    avail_strats = sorted(df["strategy"].unique())
    if "all" not in [s.lower() for s in args.strategies]:
        df = df[df["strategy"].isin(args.strategies)].copy()
        if df.empty:
            sys.exit("Nenhuma das estrategias " + str(args.strategies) + " encontrada. Disponiveis: " + str(avail_strats))

    if df["optimized"].nunique() < 2:
        sys.exit("Faltam dados sem podas (optimized=false). Passa --base-m1 e --base-m2 com os ficheiros JSON da RQ1.")

    # Calcula o speedup usando threads=1 como referencia antes de filtrar threads 2..16
    df = add_speedup(df)
    if args.threads:
        df = df[df["threads"].isin(args.threads)].copy()
        if df.empty:
            sys.exit("Nenhuma amostra encontrada para threads=" + str(args.threads))

    comp = comparison_table_rq3(df, alpha=args.alpha)
    print("\n== Comparacao Base vs Otimizado por Estrategia (MWU unilateral, Holm, Cliff's delta) ==")
    print(comp.to_string(index=False))

    h3 = comp[comp["threads"] > 1].copy()
    h3.to_csv(args.out + "/teste_h3_m1_m2.csv", index=False)

    if not h3.empty:
        n = len(h3)
        print("\n== H3: contagens (alpha = " + str(args.alpha) + " por afirmacao, Holm sobre " + str(n) + " configuracoes) ==")
        print("(1) pruning reduz o tempo (sig.):            " + str(int(h3["time_opt_faster_sig"].sum())) + "/" + str(n))
        print("(2) pruning degrada o speedup (sig.):        " + str(int(h3["speedup_degraded_sig"].sum())) + "/" + str(n))
        print("    pruning MELHORA o speedup (sig.) [falsifica]: " + str(int(h3["speedup_improved_sig"].sum())) + "/" + str(n))
        inconc = n - int(h3["speedup_degraded_sig"].sum()) - int(h3["speedup_improved_sig"].sum())
        print("    inconclusivas:                           " + str(inconc) + "/" + str(n))


    san = sanity_quality(df)
    if not san.empty:
        san.to_csv(args.out + "/sanidade_qualidade_m1_m2.csv", index=False)
        print("\n== Sanidade e Trade-off de Qualidade (finalCost & iterations) ==")
        print(san.to_string(index=False))

    plot_grid_metric(df, "speedup", "Speedup", "rq3_speedup_m1_m2", args.out, ideal=False, logy=False)
    plot_grid_metric(df, "time_ms", "Time (ms)", "rq3_wallclock_m1_m2", args.out, ideal=False, logy=True)

    print("\nGraficos e CSVs criados em: " + args.out + "/")


if __name__ == "__main__":
    main()