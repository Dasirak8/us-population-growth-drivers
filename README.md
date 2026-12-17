# U.S. Population Growth Drivers

**What explains the drop in U.S. population growth, and which states still grew fastest?** This case study uses the Census Bureau's Vintage 2026 estimates to separate changes in natural growth and net migration, then ranks 50 states and D.C. by both people added and growth rate.[1][3]

![Waterfall of U.S. annual population growth: 1,782,878 in 2025, plus 9,732 in natural change, minus 1,284,729 in international migration, to 507,881 in 2026. Texas led by count and Idaho by rate.](results/population-growth.svg)

## What the estimates show

- **U.S. growth slowed from 1,782,878 to 507,881** between the years ending July 1, 2025 and July 1, 2026. The growth rate fell from **0.52% to 0.15%**. The population still increased.[5]
- **Net international migration fell by 1,284,729**, from +1,256,385 to −28,344. That decline more than accounts for the slowdown; natural change (births minus deaths) rose by 9,732 and partly offset it. National net domestic migration and the residual contributed zero to the change.[5]
- **Texas added the most people (+188,429); Idaho grew fastest (+1.40%).** California had the largest headcount decline (−128,853), and 17 states plus D.C. lost population. Use counts to size changes in demand and rates to compare the pace across differently sized markets.[5]

| U.S. component (people) | Year ending July 1, 2025 | Year ending July 1, 2026 | Difference |
| --- | ---: | ---: | ---: |
| Births minus deaths | +526,493 | +536,225 | +9,732 |
| Net international migration | +1,256,385 | −28,344 | −1,284,729 |
| Net domestic migration | 0 | 0 | 0 |
| Residual | 0 | 0 | 0 |
| **Total population growth** | **+1,782,878** | **+507,881** | **−1,274,997** |

Table: own calculations from the locked Census CSV.[5]

## Method and checks

- **Grain:** one geography per full July-to-July interval ending 2021–2026. There are 312 rows: the published U.S. total plus 50 states and D.C. Puerto Rico and published region/division aggregates are outside scope. July 1, 2020 supplies the first opening balance; the partial April–July 2020 interval is excluded.[1][2][5]
- **Accounting:** Python verifies `closing − opening = growth` and `births − deaths = natural change`. It also reconciles `natural change + domestic migration + international migration + residual = growth` for every row and checks the state/D.C. sums against the separate national row for each input measure and year. The residual is retained, not attributed to migration.[2][5]
- **SQL:** window functions calculate differences from each geography's prior annual change and rank growth by count and percentage. The rate is `100 × growth / opening population`, not the Census per-1,000 component rate. Rank is calculated before rounding; exact equal values share rank.[2]
- **Limitations:** this is a descriptive accounting bridge, not a causal model or a forecast. Net migration is a balance, not the number of arrivals or moves. Population estimates can be revised; all periods use the same vintage.[1][2][3]

## Reproduce

Python 3.10+ (standard library only). Run from the repository root:

```sh
python -m unittest discover -s tests -v
python analyze.py --output build
```

The default build is offline. It verifies the committed normalized snapshot against the SHA-256 in [the source lock](data/source-lock.json). For a full replay, start with a new cache directory:

```sh
python analyze.py --from-source --cache .cache/fresh --output build/from-source
```

The source path verifies the raw byte count and SHA-256, then normalizes and verifies the snapshot digest before running the same SQL. A changed source or damaged cache fails instead of silently updating the study. Census data is credited and reused under the publisher's public-use guidance.[4][5]

| Artifact | What it contains |
| --- | --- |
| [National bridge CSV](results/national_bridge.csv) | Annual national counts, component values and changes from the prior year |
| [State rankings CSV](results/state_rankings.csv) | All state/D.C. ranks and component changes for the year ending July 1, 2026 |
| [SQLite queries](sql/population.sql) | The typed table and reusable `annual_change`, `national_bridge` and `state_rankings` views |
| `build/population.sqlite` | Generated locally; query with Python's `sqlite3` or a SQLite client |

## Sources

[1] https://www.census.gov/data/datasets/time-series/demo/popest/2020s-state-total.html — U.S. Census Bureau, State Population Totals and Components of Change: 2020–2026
[2] https://www2.census.gov/programs-surveys/popest/technical-documentation/file-layouts/2020-2026/NST-EST2026-ALLDATA.pdf — U.S. Census Bureau, NST-EST2026-ALLDATA file layout
[3] https://www.census.gov/newsroom/press-releases/2026/net-international-migration-historic-low.html — U.S. Census Bureau, December 17, 2026 release (CB26-206)
[4] https://www.census.gov/about/policies/citation.html — U.S. Census Bureau public-use and citation guidance
[5] https://www2.census.gov/programs-surveys/popest/datasets/2020-2026/state/totals/NST-EST2026-ALLDATA.csv — U.S. Census Bureau, Vintage 2026 source CSV
