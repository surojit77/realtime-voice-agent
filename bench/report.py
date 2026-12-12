"""Charts for a benchmark results folder (static PNGs for the written report).

    python -m bench.report bench/results/<timestamp>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, TEXT, MUTED, GRID = "#257de0", "#191919", "#666666", "#e6e6e6"


def _style(ax, title: str, xlabel: str = "", ylabel: str = "", grid: str = "y") -> None:
    ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=10)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(axis=grid, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def make_charts(folder: Path) -> list[Path]:
    folder = Path(folder)
    made: list[Path] = []
    data = {p.stem.replace("results_", ""): json.loads(p.read_text()) for p in folder.glob("results_*.json")}
    main = data.get("main") or next(iter(data.values()), None)
    if main:
        res = main["results"]
        tt = [r["ttfab_ms"] for r in res if "ttfab_ms" in r]
        if tt:
            fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
            ax.hist(tt, bins=min(20, max(5, len(tt) // 2)), color=BLUE, edgecolor="white", linewidth=2)
            ax.axvline(500, color=TEXT, linewidth=1, linestyle="--")
            ax.text(500, ax.get_ylim()[1] * 0.95, " 500 ms target", color=TEXT, fontsize=9, va="top")
            _style(ax, f"Time to first audio byte, client-measured (n={len(tt)})", "TTFAB (ms)", "turns")
            fig.tight_layout()
            made.append(folder / "ttfab_hist.png")
            fig.savefig(made[-1])
            plt.close(fig)

        stages = main["summary"]["stages_ms"]
        order = [("asr_final_ms", "ASR final transcript"), ("run_start_ms", "Response started"),
                 ("eou_commit_ms", "End of turn confirmed"), ("first_phrase_ms", "First phrase from VLM"),
                 ("ttfab_server_ms", "First audio sent (server)")]
        rows = [(label, stages[k]["p50"]) for k, label in order if stages.get(k, {}).get("n")]
        p = main["summary"]["ttfab_ms"]
        if p.get("n"):
            rows.append(("First audio at client", p["p50"]))
        if rows:
            fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
            labels, vals = zip(*rows)
            y = range(len(rows))[::-1]
            ax.barh(list(y), vals, color=BLUE, height=0.55)
            ax.set_yticks(list(y), labels)
            for yi, v in zip(y, vals):
                ax.text(v + 6, yi, f"{v:.0f}", va="center", fontsize=9, color=TEXT)
            _style(ax, "Median milestone after the user stops speaking", "ms after the user's last word", grid="x")
            fig.tight_layout()
            made.append(folder / "stage_timeline.png")
            fig.savefig(made[-1])
            plt.close(fig)

    variants = {k: v for k, v in data.items() if k != "main"}
    vision_names = {"adaptive", "latest", "uniform"}
    if variants and not set(variants) <= vision_names:
        fig, ax = plt.subplots(figsize=(6, 3), dpi=150)
        names = list(variants)
        p50 = [variants[n]["summary"]["ttfab_ms"].get("p50") or 0 for n in names]
        p95 = [variants[n]["summary"]["ttfab_ms"].get("p95") or 0 for n in names]
        ax.bar(names, p50, color=BLUE, width=0.5)
        ax.errorbar(names, p50, yerr=[[0] * len(names), [b - a for a, b in zip(p50, p95)]], fmt="none",
                    ecolor=TEXT, capsize=4, linewidth=1)
        for i, (a, b) in enumerate(zip(p50, p95)):
            ax.text(i + 0.28, a, f"p50 {a:.0f} ms\np95 {b:.0f} ms", va="center", fontsize=9, color=TEXT)
        ax.axhline(500, color=TEXT, linewidth=1, linestyle="--")
        _style(ax, "Time to first audio byte by configuration (p50, whisker to p95)", "", "TTFAB (ms)")
        fig.tight_layout()
        made.append(folder / f"compare_{'_'.join(names)}.png")
        fig.savefig(made[-1])
        plt.close(fig)
        return made
    strategies = variants
    if len(strategies) > 1:
        fig, ax = plt.subplots(figsize=(6, 3), dpi=150)
        names = list(strategies)
        acc = [(strategies[n]["summary"].get("accuracy") or 0) * 100 for n in names]
        imgs = [strategies[n]["summary"]["stages_ms"].get("images", {}).get("mean") for n in names]
        ax.bar(names, acc, color=BLUE, width=0.5)
        for i, (a, im) in enumerate(zip(acc, imgs)):
            ax.text(i, a + 1.5, f"{a:.0f}%  ({im} img/turn)", ha="center", fontsize=9, color=TEXT)
        ax.set_ylim(0, 110)
        _style(ax, "Visual answer accuracy by frame-selection strategy", "", "correct answers (%)")
        fig.tight_layout()
        made.append(folder / "vision_strategies.png")
        fig.savefig(made[-1])
        plt.close(fig)
    return made


if __name__ == "__main__":
    for p in make_charts(Path(sys.argv[1])):
        print(p)
