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


def snapshot_chart():
    """Compare all checked before/after runs. Follow-up used a different timer."""
    labels = {
        "prior_checked_o3": "Rattle O3 before",
        "new_checked_o3": "Rattle O3 now",
        "new_rust": "Rust now",
    }
    runs = []
    for name in ("a", "b", "followup"):
        with (ROOT.parent / "data" / f"snapshot-{name}.csv").open(newline="") as f:
            data = list(csv.DictReader(f))
        values = []
        for key in labels:
            rows = [
                row for row in data if row["mode"] == "full" and row["variant"] == key
            ]
            if sorted(int(r["round"]) for r in rows) != list(
                range(1, 16 if name == "followup" else 13)
            ):
                raise ValueError(f"Unexpected observations for {key} in {name}")
            values.append(median(Decimal(r["ms"]) for r in rows))
        runs.append(values)
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 480" width="1040" height="480" role="img">',
        "<title>Full snapshot replay time before and after buffer reuse</title>",
        "<desc>In three comparisons Rattle took 59 to 63 percent less time. Rust compiled from the new algorithm was still fastest.</desc>",
        '<rect width="1040" height="480" rx="16" fill="#0e1929"/>',
        '<g font-family="DejaVu Sans,Arial,sans-serif" fill="#f1f6fc">',
    ]

    def text(x, y, s, size=17, color="#f1f6fc", weight=400, anchor="start"):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{s}</text>'
        )

    text(33, 43, "Full snapshot replay   /   314 BTC states", 27, weight=700)
    text(
        33,
        75,
        "Median elapsed time in milliseconds   ·   Lower is better",
        17,
        "#b5c6da",
    )
    colors = ("#91a9c8", "#5ee1bc", "#ffbd80")
    for i, label in enumerate(labels.values()):
        x = 33 + 238 * i
        svg.append(
            f'<rect x="{x}" y="101" width="15" height="15" rx="3" fill="{colors[i]}"/>'
        )
        text(x + 24, 115, label, 17, colors[i])
    for k in range(6):
        x = 218 + k * 124
        svg.append(f'<path stroke="#31445e" d="M{x} 143v274"/>')
        text(x, 442, str(100 * k), 15, "#b5c6da", anchor="middle")
    for i, values in enumerate(runs):
        y = 156 + i * 92
        text(33, y + 26, ["Series A", "Series B", "Follow-up"][i], 19, weight=700)
        text(33, y + 49, "15 trials" if i == 2 else "12 trials", 15, "#91a9c8")
        for j, v in enumerate(values):
            if v <= 0 or v > 500:
                raise ValueError("Revisit scale")
            width = float(v) * 1.24
            svg.append(
                f'<rect x="218" y="{y + j * 24}" width="{width:.2f}" height="17" rx="3" fill="{colors[j]}"/>'
            )
            text(228 + width, y + 15 + j * 24, f"{v:.1f}", 16, colors[j], 700)
        text(
            1006,
            y + 31,
            f"{100 * (1 - values[1] / values[0]):.0f}% less",
            20,
            colors[1],
            700,
            "end",
        )
        text(1006, y + 54, "Rattle time", 15, "#b5c6da", anchor="end")
    svg.extend(["</g>", "</svg>"])
    (ROOT / "snapshot.svg").write_text("\n".join(svg) + "\n")


if __name__ == "__main__":
    snapshot_chart()
