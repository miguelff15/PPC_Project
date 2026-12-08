#!/usr/bin/env python3
"""
Creates figure 2 of the report. This only can be run after running process_RQ2.py 


Use: python3 tabela_rq2.py resultados_rq2/comparacao_h2_m1_m2.csv
"""
import csv
import sys

INSTANCE_ORDER = ["pr1002", "pr2392", "fnl4461", "rl5934"]
MACHINES = ["Machine 1", "Machine 2"]


def format_int(val):
    s = str(int(round(val)))
    neg = ""
    if s.startswith("-"):
        neg = "-"
        s = s[1:]
    parts = []
    while len(s) > 3:
        parts.append(s[-3:])
        s = s[:-3]
    parts.append(s)
    parts.reverse()
    return neg + ",".join(parts)


def format_1d(val):
    rounded = round(val, 1)
    int_part = int(rounded)
    dec_part = int(round((rounded - int_part) * 10))
    if dec_part == 10:
        int_part += 1
        dec_part = 0
    return format_int(int_part) + "." + str(dec_part)


def format_med_iqr(med, iqr, note_tag=""):
    if med < 1000.0:
        m_str = format_1d(med)
        i_str = format_1d(iqr)
    else:
        m_str = format_int(med)
        i_str = format_int(iqr)
    return m_str + note_tag + " (" + i_str + ")"


def format_p(p):
    if p < 0.001:
        return "$<$0.001"
    s = str(round(p, 3))
    while len(s) < 5:
        s = s + "0"
    return s


def format_delta(d):
    rounded = round(d, 2)
    if rounded == 0.0:
        return "0.00"
    neg = "-" if rounded < 0 else ""
    abs_val = abs(rounded)
    int_part = int(abs_val)
    dec_part = int(round((abs_val - int_part) * 100))
    if dec_part == 100:
        int_part += 1
        dec_part = 0
    dec_str = ("0" + str(dec_part)) if dec_part < 10 else str(dec_part)
    return neg + str(int_part) + "." + dec_str


def build_latex_table(csv_path):
    rows = {}
    instances_seen = []
    threads_by_inst = {}
    level = "p25"
    n_pairs = "30"

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            inst = r["instanceName"]
            mach = r["machine"]
            th = int(r["threads"])
            level = r["level"]
            n_pairs = r["n_pairs"]
            rows[(mach, inst, th)] = r
            if inst not in instances_seen:
                instances_seen.append(inst)
            if inst not in threads_by_inst:
                threads_by_inst[inst] = []
            if th not in threads_by_inst[inst]:
                threads_by_inst[inst].append(th)

    ordered_insts = [i for i in INSTANCE_ORDER if i in instances_seen] + sorted(
        [i for i in instances_seen if i not in INSTANCE_ORDER]
    )

    footnotes = []
    note_letters = "abcdefghijklmnopqrstuvwxyz"

    lines = []
    lines.append("\\begin{table*}[t]")
    lines.append("\\centering")
    lines.append(
        "\\caption{RQ2 Time-to-Target (\\texttt{"
        + level
        + "}, $n="
        + n_pairs
        + "$ paired seeds): median (IQR) in ms, paired Wilcoxon $p$-value, and Cliff's $\\delta$ ($\\delta > 0$ favors \\texttt{intra}). Bold values indicate statistically significant winners ($\\alpha = 0.025$). All runs achieved a 100\\% success rate within the 120\\,s timeout unless noted.}"
    )
    lines.append("\\label{tab:rq2_results}")
    lines.append("\\footnotesize")
    lines.append("\\setlength{\\tabcolsep}{3.6pt}")
    lines.append("\\begin{tabular}{lr|rrrr|rrrr}")
    lines.append("\\toprule")
    lines.append(" & & \\multicolumn{4}{c|}{\\textbf{Machine 1}} & \\multicolumn{4}{c}{\\textbf{Machine 2}} \\\\")
    lines.append("\\cmidrule(lr){3-6} \\cmidrule(lr){7-10}")
    lines.append(
        "\\textbf{Instance} & \\textbf{$N$} & \\textbf{Intra (ms)} & \\textbf{Inter (ms)} & \\textbf{$p$-val} & \\textbf{$\\delta$} & \\textbf{Intra (ms)} & \\textbf{Inter (ms)} & \\textbf{$p$-val} & \\textbf{$\\delta$} \\\\"
    )

    for inst in ordered_insts:
        lines.append("\\midrule")
        th_list = sorted(threads_by_inst[inst])
        for idx, th in enumerate(th_list):
            inst_cell = ("\\multirow{" + str(len(th_list)) + "}{*}{\\texttt{" + inst + "}}") if idx == 0 else ""
            cells = [inst_cell, str(th)]

            for mach in MACHINES:
                r = rows.get((mach, inst, th))
                if r is None:
                    cells.extend(["-", "-", "-", "-"])
                    continue

                succ_in = float(r["succ_intra_pct"])
                succ_out = float(r["succ_inter_pct"])
                note_tag = ""
                if succ_in < 100.0 or succ_out < 100.0:
                    letter = note_letters[len(footnotes)]
                    note_tag = "\\textsuperscript{" + letter + "}"
                    footnotes.append(
                        "\\textsuperscript{"
                        + letter
                        + "}Success rate: "
                        + str(int(round(succ_in)))
                        + "\\% (\\texttt{intra}) vs.\\ "
                        + str(int(round(succ_out)))
                        + "\\% (\\texttt{inter})."
                    )

                med_in = float(r["median_intra_ms"])
                iqr_in = float(r["iqr_intra_ms"])
                med_out = float(r["median_inter_ms"])
                iqr_out = float(r["iqr_inter_ms"])
                winner = r["vencedor"]

                in_str = format_med_iqr(med_in, iqr_in, note_tag)
                out_str = format_med_iqr(med_out, iqr_out, note_tag)
                if winner == "intra":
                    in_str = "\\textbf{" + in_str + "}"
                elif winner == "inter":
                    out_str = "\\textbf{" + out_str + "}"

                p_str = format_p(float(r["p_wilcoxon"]))
                d_str = format_delta(float(r["cliffs_delta_intra"]))
                cells.extend([in_str, out_str, p_str, d_str])

            lines.append(" & ".join(cells) + " \\\\")

    lines.append("\\bottomrule")
    if footnotes:
        lines.append("\\multicolumn{10}{l}{\\scriptsize " + " \\quad ".join(footnotes) + "}")
    lines.append("\\end{tabular}")
    lines.append("\\end{table*}")

    return "\n".join(lines)


def main():
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "comparacao_h2_m1_m2.csv"
    out_tex = sys.argv[2] if len(sys.argv) > 2 else "tabela_rq2.tex"

    latex_code = build_latex_table(csv_path)
    print(latex_code)

    with open(out_tex, "w", encoding="utf-8") as f:
        f.write(latex_code + "\n")


if __name__ == "__main__":
    main()