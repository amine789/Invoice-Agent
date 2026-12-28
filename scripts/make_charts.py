"""Draw the README charts from measured numbers. No GPU, no dataset needed.

Every number below is copied from a measured run; the source is next to it.

    .venv/bin/pip install matplotlib
    .venv/bin/python scripts/make_charts.py     # writes docs/images/*.png
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"

BLUE, ORANGE = "#257de0", "#f47230"  # categorical slots 1 and 2
GRAY = "#9c9c9c"
TEXT, TEXT_2 = "#191919", "#666666"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "text.color": TEXT,
    "axes.labelcolor": TEXT_2,
    "axes.edgecolor": "#d0d0d0",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": "#ececec",
    "grid.linewidth": 1,
    "xtick.color": TEXT_2,
    "ytick.color": TEXT_2,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "figure.facecolor": "white",
})


def finish(fig, name, note):
    fig.text(0.01, 0.01, note, fontsize=9, color=TEXT_2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(OUT / name, dpi=200)
    plt.close(fig)
    print("wrote", OUT / name)


def batching():
    # docs/gpu_maths.md, Run 2 (20 Dec): 100 SROIE receipts, one RTX 4090.
    at_once = ["1", "4", "16", "64"]
    throughput = [0.53, 2.02, 4.39, 3.96]
    p95 = [3.0, 3.5, 5.7, 16.8]

    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.8))
    left.plot(at_once, throughput, color=BLUE, lw=2, marker="o", ms=8)
    for x, y in zip(at_once, throughput, strict=True):
        left.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, 9),
                      ha="center", fontsize=10)
    left.set_title("Throughput: 8× from batching")
    left.set_xlabel("documents sent at the same time")
    left.set_ylabel("documents per second")
    left.set_ylim(0, 5.2)

    right.plot(at_once, p95, color=BLUE, lw=2, marker="o", ms=8)
    for x, y in zip(at_once, p95, strict=True):
        right.annotate(f"{y:.1f} s", (x, y), textcoords="offset points", xytext=(0, 9),
                       ha="center", fontsize=10)
    right.set_title("Latency p95: flat until 16, then waiting")
    right.set_xlabel("documents sent at the same time")
    right.set_ylabel("seconds")
    right.set_ylim(0, 19.5)
    finish(fig, "batching.png",
           "Measured 20 Dec 2026: 100 SROIE receipts, Qwen2.5-VL-7B-AWQ on vLLM, one RTX 4090.")


def picture_size():
    # docs/gpu_maths.md, Run 3 (21 Dec): SROIE development documents 0-99, 16 at once.
    sizes = ["1,600 px\n(full)", "800 px\n(half)", "400 px\n(quarter)"]
    throughput = [2.89, 4.83, 3.06]
    total = [96, 95, 62]
    address = [87, 60, 4]

    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.8))
    bars = left.bar(sizes, throughput, color=BLUE, width=0.55)
    left.bar_label(bars, labels=[f"{v:.2f}" for v in throughput], padding=3, fontsize=10)
    left.set_title("Throughput: half size is fastest")
    left.set_ylabel("documents per second")
    left.set_ylim(0, 5.8)

    x = range(len(sizes))
    width = 0.36
    b1 = right.bar([i - width / 2 - 0.01 for i in x], total, width, color=BLUE, label="total")
    b2 = right.bar([i + width / 2 + 0.01 for i in x], address, width, color=ORANGE, label="address")
    right.bar_label(b1, padding=3, fontsize=10)
    right.bar_label(b2, padding=3, fontsize=10)
    right.set_xticks(list(x), sizes)
    right.set_title("Accuracy: but the address collapses")
    right.set_ylabel("correct, out of 100")
    right.set_ylim(0, 118)
    right.legend(frameon=False, loc="upper right", ncols=2)
    finish(fig, "picture_size.png",
           "Measured 21 Dec 2026: 100 SROIE receipts (development set), 16 at once. "
           "Quarter size is slower: the model misses more, so OCR runs on 51 instead of 23.")


def load_test():
    # handbook ADR-010: open-loop load test through Docker, 60 s per rate.
    # Pod 1 without load shedding; pod B with at most 32 in progress (another pod, same image).
    offered = [1, 2, 2.5, 3, 4, 5]
    served = [0.98, 1.88, 2.38, 2.79, 3.57, 3.21]
    p95 = [4.45, 5.80, 6.25, 7.36, 12.38, 49.83]
    shed_offered, shed_served, shed_p95 = [3, 6], [2.82, 4.00], [9.35, 19.28]

    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.8))
    left.plot([0, 6.5], [0, 6.5], color=GRAY, lw=1, ls="--")
    left.text(5.2, 5.75, "served = sent", color=TEXT_2, fontsize=9, rotation=31)
    left.plot(offered, served, color=BLUE, lw=2, marker="o", ms=8, label="no limit")
    left.plot(shed_offered, shed_served, color=ORANGE, lw=0, marker="s", ms=8,
              label="at most 32 in progress")
    left.annotate("6/s: container died", (6, 0.05), xytext=(4.1, 0.9), fontsize=10,
                  color=TEXT, arrowprops={"arrowstyle": "->", "color": TEXT_2})
    left.scatter([6], [0.05], marker="x", s=70, color=TEXT, zorder=3, clip_on=False)
    left.set_title("Without a limit the service fell over")
    left.set_xlabel("requests sent per second")
    left.set_ylabel("documents served per second")
    left.set_xlim(0, 6.6)
    left.set_ylim(0, 6.6)
    left.legend(frameon=False, loc="upper left")

    right.plot(offered, p95, color=BLUE, lw=2, marker="o", ms=8, label="no limit")
    right.plot(shed_offered, shed_p95, color=ORANGE, lw=0, marker="s", ms=8,
               label="at most 32 in progress")
    right.annotate("49.8 s", (5, 49.83), textcoords="offset points", xytext=(-38, -4), fontsize=10)
    right.annotate("19.3 s, and 87 requests\nrefused at once (503)", (6, 19.28), xytext=(4.3, 3),
                   fontsize=10, arrowprops={"arrowstyle": "->", "color": TEXT_2})
    right.set_title("Latency p95: the limit keeps it bounded")
    right.set_xlabel("requests sent per second")
    right.set_ylabel("seconds")
    right.set_xlim(0, 6.6)
    right.set_ylim(0, 56)
    right.legend(frameon=False, loc="upper left")
    finish(fig, "load_test.png",
           "Measured 23-24 Dec 2026 through Docker, 60 s per rate. "
           "The two series ran on different RTX 4090 pods.")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    batching()
    picture_size()
    load_test()
