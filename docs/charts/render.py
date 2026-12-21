"""Regenerate the historical charts using only Python's standard library."""

import csv
from decimal import Decimal
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
LABELS = {
    "reference": "Rust reference",
    "verdict": "Rattle · checked",
    "rattle": "Rattle · O3 unproved",
    "control": "Rust · same design",
}
COLORS = ("#91a9c8", "#5ee1bc")


def load(file, labels):
    with (ROOT.parent / "data" / file).open(newline="") as f:
        data = list(csv.DictReader(f))
    keys = {
        (mode, variant, i)
        for mode in ("full", "endpoints")
        for variant in labels
        for i in range(1, 13)
    }
    if len(data) != len(keys) or keys != {
        (r["mode"], r["variant"], int(r["round"])) for r in data
    }:
        raise ValueError(f"{file} needs 12 observations for each series")
    return data


def chart(name, title, panels, unit, metric, optimized=False):
    labels = LABELS
    files = ("verdict.csv", "verdict-repeat.csv")
    if optimized:
        labels = {
            "reference": "Rust reference",
            "verdict": "Rattle · default",
            "checked_o3": "Rattle · checked O3",
            "control": "Rust · same design",
        }
        files = ("checked-o3.csv", "checked-o3-repeat.csv")
    samples = [load(f, labels) for f in files]
    visible = list(labels.items())[1:] if optimized else list(labels.items())
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 680" width="1040" height="680" role="img">',
        f"<title>{title}</title><desc>Each row shows first and repeat medians across twelve trials. Lower is better.</desc>",
        '<rect width="1040" height="680" rx="16" fill="#0e1929"/>',
        '<g font-family="DejaVu Sans,Arial,sans-serif" fill="#f1f6fc">',
    ]

    def label(x, y, value, size=17, color="#f1f6fc", anchor="start", weight=400):
        lines.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{value}</text>'
        )

    label(34, 43, title, 26, weight=700)
    label(
        34,
        74,
        "BTC   /   313 blocks   /   12 trials per series   /   Lower is better",
        16,
        "#b5c6da",
    )
    for x, color, tag in zip([748, 875], COLORS, ["First", "Repeat"], strict=True):
        lines.append(
            f'<rect x="{x}" y="32" width="15" height="15" rx="3" fill="{color}"/>'
        )
        label(x + 23, 46, tag, 16, color)
    for idx, (mode, heading, limit) in enumerate(panels):
        top = 113 + idx * 276
        label(34, top, heading, 19, weight=700)
        label(885, top, "First", 15, COLORS[0], "end")
        label(1003, top, "Repeat", 15, COLORS[1], "end")
        for tick in range(5):
            x = 265 + 122 * tick
            lines.append(f'<path stroke="#31445e" d="M{x} {top + 18}v184"/>')
            label(x, top + 225, f"{limit * tick / 4:g}", 14, "#b5c6da", "middle")
        label(793, top + 225, unit, 14, "#b5c6da")
        for j, (variant, text) in enumerate(visible):
            y = top + (50 + 60 * j if optimized else 40 + 46 * j)
            label(34, y + 6, text, 17)
            for k, data in enumerate(samples):
                v = median(
                    Decimal(r[metric])
                    for r in data
                    if r["variant"] == variant and r["mode"] == mode
                )
                if metric == "peak_KiB":
                    v /= 1024
                if not 0 < v <= limit:
                    raise ValueError("Check axis limits")
                lines.append(
                    f'<rect x="265" y="{y - 13 + 15 * k}" width="{v * 488 / limit:.2f}" height="11" rx="2" fill="{COLORS[k]}"/>'
                )
                label([885, 1003][k], y + 6, f"{v:,.2f}", 16, COLORS[k], "end")
    label(
        34,
        655,
        "Shared Xeon Gold 6136   /   Replay includes startup, seeding and output",
        15,
        "#91a9c8",
    )
    lines.extend(["</g>", "</svg>"])
    (ROOT / f"{name}.svg").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    chart(
        "replay",
        "Median replay time · original comparison",
        [
            ("full", "All 314 snapshots", 4000),
            ("endpoints", "Opening and closing snapshots only", 120),
        ],
        "ms",
        "ms",
    )
    chart(
        "memory",
        "Median peak resident memory",
        [
            ("full", "All 314 snapshots", 36),
            ("endpoints", "Opening and closing snapshots only", 36),
        ],
        "MiB",
        "peak_KiB",
    )
    chart(
        "same-design",
        "Same order book design · median replay time",
        [
            ("full", "All 314 snapshots", 1000),
            ("endpoints", "Opening and closing snapshots only", 32),
        ],
        "ms",
        "ms",
        optimized=True,
    )
