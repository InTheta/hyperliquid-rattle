"""Render matched replay and development comparisons with Pillow and DejaVu Sans."""
import csv
from pathlib import Path
from statistics import median
from decimal import Decimal, ROUND_HALF_UP
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
BG, PANEL, WHITE, DIM = '#0B1724', '#16283B', '#F6FAFF', '#C1D1E2'
TEAL, GOLD = '#53E5CB', '#FFB36A'
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans'


def data(name):
    with (HERE.parent / 'data' / name).open() as f:
        return list(csv.DictReader(f))


def label(x, y, s, size, color=WHITE, bold=False, align='l'):
    font = ImageFont.truetype(FONT + ('-Bold' if bold else '') + '.ttf', size)
    width = draw.textlength(s, font=font)
    assert (x + width <= 1410 if align == 'l' else x - width >= 30), s
    draw.text((x, y), s, font=font, fill=color, anchor=align+'m')


def page(title, sub):
    global image, draw
    image = Image.new('RGB', (1440, 880), BG)
    draw = ImageDraw.Draw(image)
    label(56, 56, 'HYPERLIQUID   /   BTC ORDER BOOK', 26, TEAL, True)
    label(1384, 56, 'InTheta   /   hyperliquid-rattle', 25, DIM, align='r')
    label(52, 139, title, 62, bold=True)
    label(56, 215, sub, 31, DIM)


def panel(i, title, detail, headline, values, units, caption):
    x = 48 + 684*i
    draw.rounded_rectangle((x, 275, x+660, 760), radius=24, fill=PANEL)
    x += 32
    label(x, 332, title, 36, bold=True)
    label(x, 389, detail, 27, DIM)
    label(x, 469, headline, 37, TEAL if values[0] < values[1] else GOLD, True)
    for j, (name, value, color) in enumerate(zip(['Rattle', 'Rust'], values, [TEAL, GOLD])):
        y = 557 + j*81
        label(x, y, name, 29, bold=True)
        draw.rectangle((x+121, y-15, x+121+int(269*value/max(values)), y+15), fill=color)
        label(x+595, y, f'{value} {units}', 29, bold=True, align='r')
    label(x, 713, caption, 26, DIM)


def fmt(v):
    return Decimal(str(v)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def replay():
    rows = data('snapshot-followup.csv')
    page('Is Rattle faster than Rust?', 'Same 12,234 changes. The result flips with the number of snapshots we save.')
    for i, mode in enumerate(['endpoints', 'full']):
        pairs = [{r['round']: Decimal(r['ms']) for r in rows
                  if r['mode'] == mode and r['variant'] == name}
                 for name in ('new_checked_o3', 'new_rust')]
        a, b = pairs
        assert a.keys() == b.keys() and len(a) == (60, 15)[i]
        v = [median(p.values()) for p in pairs]
        w = v.index(min(v))
        wins = sum(pairs[w][k] < pairs[1-w][k] for k in a)
        name = ['Rattle', 'Rust'][w]
        saving = 100*(1-min(v)/max(v))
        panel(i, ['First and last only', 'Every block'][i],
              ['2 snapshots   /   5.7 MB', '314 snapshots   /   891 MB'][i],
              f'{name} took {saving:.0f}% less time', [fmt(t) for t in v], 'ms',
              f'{name} won {wins} of {len(a)} paired runs')
    label(56, 822, 'Median batch time  •  Lower is better  •  Separate scales  •  Checked O3 vs optimized Rust', 27, DIM)
    image.save(HERE / 'btc-replay.png')


def costs():
    rows = data('builds.csv')
    page('Which trade-offs matter?', 'Rust rebuilt faster. Rattle produced a smaller executable, even after stripping both.')
    times = [fmt(median(Decimal(r[k]) for r in rows)) for k in ['rattle_s', 'rust_s']]
    panel(0, 'Rebuild time', 'Median of 3 comment-only edits', 'Rust builds faster', times, 's',
          'Bazel + proof checks vs direct rustc')
    sizes = [round(int(rows[0][k])/1024) for k in ['rattle_stripped', 'rust_stripped']]
    panel(1, 'Stripped executable', 'Linux x86-64   /   GNU strip', 'Rattle is smaller', sizes, 'KiB',
          'Static PIE vs dynamically linked Rust')
    label(56, 822, 'Toolchains already installed  •  Different build steps and linking  •  Lower is better', 28, DIM)
    image.save(HERE / 'build-costs.png')


if __name__ == '__main__':
    replay()
    costs()
