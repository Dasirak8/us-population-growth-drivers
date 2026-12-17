"""Build the SQLite database, CSV tables, and SVG from verified Census data."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

import census_input as ci

OUTPUTS = ('national_bridge.csv', 'state_rankings.csv', 'population-growth.svg')


def export_csv(rows, destination):
    data = [dict(row) for row in rows]
    for row in data:
        row['growth_pct'] = f"{row['growth_pct']:.6f}"
    destination.write_bytes(ci.csv_bytes(data, tuple(data[0])))


def chart(national, states):
    previous, latest = national[-2:]
    count = states[0]
    rate = next(row for row in states if row['rate_rank'] == 1)
    n_decline = sum(row['growth'] < 0 for row in states)
    year = latest['year']
    items = [
        (str(year - 1) + ' growth', 0, previous['growth'], '#746ffa'),
        ('Natural change', previous['growth'],
         previous['growth'] + latest['delta_natural'], '#63d2aa'),
        ('Intl. migration', previous['growth'] + latest['delta_natural'], latest['growth'], '#fb8977'),
        (str(year) + ' growth', 0, latest['growth'], '#746ffa'),
    ]
    # The chart omits zero contributions only; fail if this release does not support that.
    if latest['delta_domestic'] or latest['delta_residual']:
        raise ValueError('chart requires zero national domestic and residual contributions')
    h = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="546" viewBox="0 0 960 546" role="img" aria-labelledby="title desc">',
         '<title id="title">The U.S. added fewer people in 2026</title>',
         '<desc id="desc">A waterfall showing the change in annual population growth. A drop in net international migration more than accounts for the slowdown.</desc>',
         '<rect width="960" height="546" rx="18" fill="#101626"/>',
         '<g font-family="system-ui, sans-serif" fill="#f5f5ff">']

    def text(x, y, value, size=15, color='#f5f5ff', weight=400, anchor='start'):
        h.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def y(value):
        return round(380 - value / 2_000_000 * 224, 2)

    muted = '#aebbd3'
    text(36, 36, 'CENSUS VINTAGE 2026  /  POPULATION ESTIMATES', 13, '#a9a3ff', 700)
    text(36, 81, 'The U.S. added fewer people in 2026', 37, weight=750)
    text(36, 110, 'What changed in annual growth? July-to-July estimates, people', 17, muted)
    for level in (0, 500000, 1000000, 1500000, 2000000):
        py = y(level)
        h.append(f'<path d="M102 {py}H924" stroke="#30394e" stroke-dasharray="4 4"/>')
        text(90, py + 5, f'{level / 1_000_000:g}M' if level else '0', 13, muted, anchor='end')
    xs = (145, 345, 545, 745)
    for i, (label, start, end, color) in enumerate(items):
        x = xs[i]
        top, bottom = sorted((y(start), y(end)))
        h.append(f'<rect x="{x}" y="{top}" width="128" height="{max(1, bottom - top):.2f}" fill="{color}" rx="1"/>')
        if i < len(items) - 1:
            h.append(f'<path d="M{x + 128} {y(end)}H{xs[i + 1]}" stroke="#7e8ba4" stroke-dasharray="4 4"/>')
        value = end - start
        formatted = f'{value:+,}'.replace('-', '−') if i in (1, 2) else f'{value:,}'
        text(x + 64, top - 9, formatted, 19, weight=700, anchor='middle')
        text(x + 64, 404, label, 15, muted, anchor='middle')
    cards = [('MOST PEOPLE ADDED', count['name'], f"+{count['growth']:,} people"),
             ('FASTEST GROWTH RATE', rate['name'], f"+{rate['growth_pct']:.2f}%"),
             ('POPULATION DECLINED', f'{n_decline} places', 'of 50 states and D.C.')]
    for x, (label, headline, subtitle) in zip((36, 336, 636), cards):
        h.append(f'<rect x="{x}" y="425" width="288" height="82" rx="9" fill="#1c263b"/>')
        text(x + 13, 445, label, 12, '#a9a3ff', 700)
        text(x + 13, 473, headline, 23, weight=700)
        text(x + 13, 495, subtitle, 15, muted)
    text(36, 531, 'Source: U.S. Census Bureau, Vintage 2026. Domestic migration and residual contribute zero to the national bridge.', 12, muted)
    h.extend(('</g>', '</svg>'))
    return '\n'.join(h) + '\n'


def build(output, from_source=False, cache=Path('.cache')):
    if from_source:
        rows = ci.normalize(ci.acquire(cache))
        ci.lock_snapshot(ci.csv_bytes(rows, ci.FIELDS))
    else:
        rows = ci.load_snapshot(ci.SNAPSHOT)

    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as tmpdir:
        staging = Path(tmpdir)
        database = staging / 'population.sqlite'
        with closing(sqlite3.connect(database)) as conn:
            conn.row_factory = sqlite3.Row
            conn.executescript((ci.ROOT / 'sql/population.sql').read_text(encoding='utf-8'))
            conn.executemany('INSERT INTO population VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                             (tuple(row[field] for field in ci.FIELDS) for row in rows))
            national = conn.execute('SELECT * FROM national_bridge ORDER BY year').fetchall()
            states = conn.execute('SELECT * FROM state_rankings WHERE year = ? ORDER BY count_rank, fips',
                                  (max(ci.YEARS),)).fetchall()
            conn.commit()
        export_csv(national, staging / OUTPUTS[0])
        export_csv(states, staging / OUTPUTS[1])
        (staging / OUTPUTS[2]).write_bytes(chart(national, states).encode('utf-8'))
        for filename in (*OUTPUTS, database.name):
            (staging / filename).replace(output / filename)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('build'))
    parser.add_argument('--from-source', action='store_true', help='verify and replay the upstream CSV')
    parser.add_argument('--cache', type=Path, default=Path('.cache'))
    args = parser.parse_args()
    build(args.output, args.from_source, args.cache)
    print(f'Built {len(OUTPUTS)} report artifacts and population.sqlite in {args.output}')


if __name__ == '__main__':
    main()
