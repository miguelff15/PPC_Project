#!/usr/bin/env python3
"""
Process RQ2 data

Use: python3 process_RQ2_final.py --m1 rq2_maquina1.json --m2 rq2_maquina2.json --out resultados_rq2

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
from scipy.stats import mannwhitneyu, wilcoxon

INSTANCE_ORDER = ["pr1002", "pr2392", "fnl4461", "rl5934"]
APPROACH_LABELS = {
    "intraIteration": "intra",
    "interSearch": "inter",
}


def _find_secondary(sec, name):
    for k, v in sec.items():
        if k == name or k.endswith(":" + name) or k.endswith("." + name):
            return v.get("rawData")
    return None


def load_jmh_rq2(path, machine_label, timeout_ms):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    rows = []
    for e in data:
        params = e.get("params", {})
        bench_raw = e["benchmark"].split(".")[-1]
        approach = APPROACH_LABELS.get(bench_raw, bench_raw)

        raw_wall = e["primaryMetric"]["rawData"]
        unit = e["primaryMetric"]["scoreUnit"]
        sec = e.get("secondaryMetrics", {})

        raw_reached = _find_secondary(sec, "reached")
        raw_ttt = _find_secondary(sec, "timeToTargetMs")
        raw_restarts = _find_secondary(sec, "restarts")

        for fk, times in enumerate(raw_wall):
            for i, wall_t in enumerate(times):
                reached = int(round(raw_reached[fk][i])) if raw_reached else (1 if wall_t < timeout_ms else 0)
                ttt_t = float(raw_ttt[fk][i]) if raw_ttt else float(wall_t)
                restarts = int(round(raw_restarts[fk][i])) if raw_restarts else 0

                if reached == 0:
                    ttt_t = float(timeout_ms)

                par2_t = ttt_t if reached == 1 else 2.0 * float(timeout_ms)
                ms_per_restart = (ttt_t / restarts) if restarts > 0 else np.nan

                rows.append(
                    {
                        "machine": machine_label,
                        "source_file": os.path.basename(path),
                        "instanceName": params.get("instanceName", "unknown"),
                        "level": params.get("level", "p25"),
                        "threads": int(params.get("threads", 1)),
                        "approach": approach,
                        "fork": fk + 1,
                        "iter": i + 1,
                        "wall_ms": float(wall_t),
                        "ttt_ms": ttt_t,
                        "reached": reached,
                        "restarts": restarts,
                        "par2_ms": par2_t,
                        "ms_per_restart": ms_per_restart,
                        "unit": unit,
                    }
                )
    return pd.DataFrame(rows)


def load_machine_files(patterns, machine_label, timeout_ms):
    paths = []
    for pat in patterns:
        matched = sorted(glob.glob(pat))
        if matched:
            paths.extend(matched)
        elif os.path.isfile(pat):
            paths.append(pat)

    paths = list(dict.fromkeys(paths))
    if not paths:
        sys.exit("Nenhum ficheiro encontrado para " + machine_label + ": " + ", ".join(patterns))

    print("[" + machine_label + "] A ler " + str(len(paths)) + " ficheiro(s): " + ", ".join(paths))
    return pd.concat([load_jmh_rq2(p, machine_label, timeout_ms) for p in paths], ignore_index=True)


def ordered_instances(df):
    present = list(df["instanceName"].unique())
    ordered = [inst for inst in INSTANCE_ORDER if inst in present]
    extras = sorted([inst for inst in present if inst not in ordered])
    return ordered + extras


def _safe_wilcoxon(x, y):
    diff = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    if len(diff) < 2 or np.allclose(diff, 0.0):
        return 1.0
    try:
        _, p = wilcoxon(diff, alternative="two-sided")
        return float(p)
    except ValueError:
        return 1.0


def compare_h2(df, alpha=0.05):
    rows = []
    for (mach, inst, lvl, th), g in df.groupby(["machine", "instanceName", "level", "threads"]):
        g_intra = g[g["approach"] == "intra"].set_index(["fork", "iter"]).sort_index()
        g_inter = g[g["approach"] == "inter"].set_index(["fork", "iter"]).sort_index()

        if g_intra.empty or g_inter.empty:
            continue

        common_idx = g_intra.index.intersection(g_inter.index)
        p_intra = g_intra.loc[common_idx]
        p_inter = g_inter.loc[common_idx]

        t_intra = p_intra["ttt_ms"].to_numpy(dtype=float)
        t_inter = p_inter["ttt_ms"].to_numpy(dtype=float)
        r_intra = p_intra["reached"].to_numpy(dtype=int)
        r_inter = p_inter["reached"].to_numpy(dtype=int)

        med_intra = float(np.median(t_intra))
        iqr_intra = float(np.percentile(t_intra, 75) - np.percentile(t_intra, 25))
        med_inter = float(np.median(t_inter))
        iqr_inter = float(np.percentile(t_inter, 75) - np.percentile(t_inter, 25))

        ratio_intra_inter = (med_intra / med_inter) if med_inter > 0 else np.nan
        p_wilc = _safe_wilcoxon(t_intra, t_inter)

        try:
            _, p_mwu = mannwhitneyu(t_intra, t_inter, alternative="two-sided")
            cles_intra = float(
                (np.sum(t_intra[:, None] < t_inter[None, :]) + 0.5 * np.sum(t_intra[:, None] == t_inter[None, :]))
                / (len(t_intra) * len(t_inter))
            )
            cliffs_delta = 2.0 * cles_intra - 1.0
        except ValueError:
            p_mwu = 1.0
            cles_intra = 0.5
            cliffs_delta = 0.0

        if p_wilc < alpha and med_intra < med_inter:
            winner = "intra"
        elif p_wilc < alpha and med_inter < med_intra:
            winner = "inter"
        else:
            winner = "empate"

        rows.append(
            {
                "machine": mach,
                "instanceName": inst,
                "level": lvl,
                "threads": th,
                "n_pairs": len(common_idx),
                "succ_intra_pct": round(100.0 * r_intra.mean(), 1),
                "succ_inter_pct": round(100.0 * r_inter.mean(), 1),
                "median_intra_ms": round(med_intra, 2),
                "iqr_intra_ms": round(iqr_intra, 2),
                "median_inter_ms": round(med_inter, 2),
                "iqr_inter_ms": round(iqr_inter, 2),
                "ratio_intra_over_inter": round(ratio_intra_inter, 3),
                "p_wilcoxon": round(p_wilc, 5),
                "p_mwu": round(float(p_mwu), 5),
                "cliffs_delta_intra": round(cliffs_delta, 3),
                "vencedor": winner,
            }
        )

    return pd.DataFrame(rows)


def _compute_row_ylim(df_inst, timeout_ms):
    vals = df_inst["ttt_ms"].to_numpy(dtype=float)
    pos_vals = vals[vals > 0]
    if len(pos_vals) == 0:
        return (1.0, timeout_ms * 1.3)
    ymin = max(0.5, float(np.min(pos_vals)) * 0.65)
    ymax = max(float(np.max(pos_vals)) * 1.45, timeout_ms * 1.25 if np.any(vals >= timeout_ms) else float(np.max(pos_vals)) * 1.45)
    return (ymin, ymax)


def plot_grid_curves(df, lvl, timeout_ms, outdir):
    """Grelha 4x2 (4 instancias x 2 maquinas) com mediana e banda IQR."""
    sub = df[df["level"] == lvl]
    instances = ordered_instances(sub)
    machines = ["Machine 1", "Machine 2"]
    n_rows = len(instances)

    fig, axes = plt.subplots(n_rows, 2, figsize=(9.6, 2.0 * n_rows), squeeze=False)
    colors = {"intra": "#1f77b4", "inter": "#ff7f0e"}
    markers = {"intra": "o", "inter": "s"}
    labels = {"intra": "Intra-iteration (dynamic16)", "inter": "Inter-search (multi-start)"}

    for r_idx, inst in enumerate(instances):
        df_inst = sub[sub["instanceName"] == inst]
        ylim = _compute_row_ylim(df_inst, timeout_ms)
        n_cities = "".join(c for c in inst if c.isdigit())

        for c_idx, mach in enumerate(machines):
            ax = axes[r_idx][c_idx]
            gm = df_inst[df_inst["machine"] == mach]
            threads_list = sorted(gm["threads"].unique())

            for app in ["intra", "inter"]:
                ga = gm[gm["approach"] == app]
                if ga.empty:
                    continue
                s = ga.groupby("threads")["ttt_ms"]
                med = s.median()
                lo, hi = s.quantile(0.25), s.quantile(0.75)
                ax.plot(med.index, med.values, marker=markers[app], markersize=4.5, linewidth=1.6, color=colors[app], label=labels[app])
                ax.fill_between(med.index, lo.values, hi.values, color=colors[app], alpha=0.18)

            if np.any(gm["reached"] == 0):
                ax.axhline(timeout_ms, color="crimson", linestyle="--", linewidth=0.9, alpha=0.8)

            ax.set_xscale("log", base=2)
            ax.set_xticks(threads_list)
            ax.get_xaxis().set_major_formatter(ticker.ScalarFormatter())
            ax.set_yscale("log")
            ax.set_ylim(ylim)
            ax.tick_params(axis="both", labelsize=8)
            ax.grid(True, which="major", alpha=0.3)

            if r_idx == 0:
                ax.set_title(mach, fontsize=10, fontweight="bold", pad=6)
            if c_idx == 0:
                ax.set_ylabel(inst + " (n=" + n_cities + ")\nMedian TTT (ms)", fontsize=8.5, fontweight="bold")
            else:
                ax.set_yticklabels([])
            if r_idx == n_rows - 1:
                ax.set_xlabel("Threads (N)", fontsize=9)

    handles, leg_labels = axes[0][0].get_legend_handles_labels()
    handles.append(plt.Line2D([0], [0], color="crimson", linestyle="--", linewidth=1.0))
    leg_labels.append("Timeout (" + str(int(timeout_ms // 1000)) + " s)")
    fig.legend(handles, leg_labels, loc="upper center", ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.995))
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.955], h_pad=0.6, w_pad=0.4)

    base = outdir + "/rq2_curves_m1_m2_" + lvl
    fig.savefig(base + ".pdf")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m1", nargs="+", required=True, help="ficheiro(s) JSON do JMH para Machine 1")
    ap.add_argument("--m2", nargs="+", required=True, help="ficheiro(s) JSON do JMH para Machine 2")
    ap.add_argument("--out", default="resultados_rq2_comparativo", help="pasta de saida")
    ap.add_argument("--timeout", type=float, default=120000.0, help="TIMEOUT_MS usado no benchmark (default: 120000)")
    ap.add_argument("--min-threads", type=int, default=2, help="numero minimo de threads a incluir (default: 2, ignora threads=1)")
    ap.add_argument("--alpha", type=float, default=0.05, help="nivel de significancia estatistica (default: 0.05)")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 25)

    df_m1 = load_machine_files(args.m1, "Machine 1", args.timeout)
    df_m2 = load_machine_files(args.m2, "Machine 2", args.timeout)
    df = pd.concat([df_m1, df_m2], ignore_index=True)

    df = df[df["threads"] >= args.min_threads].copy()

    comp = compare_h2(df, alpha=args.alpha)
    comp.to_csv(args.out + "/comparacao_h2_m1_m2.csv", index=False)
    print("\n== Comparacao Emparelhada H2 (Machine 1 vs Machine 2) ==")
    print(comp.to_string(index=False))

    for lvl in sorted(df["level"].unique()):
        plot_grid_curves(df, lvl, args.timeout, args.out)

    print("\nGrafico (.pdf) e CSV da hipotese gerados em: " + args.out + "/")


if __name__ == "__main__":
    main()