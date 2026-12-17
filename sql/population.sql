-- Annual periods end on July 1. 2020 is an opening balance, not a full period.
CREATE TABLE population (
    fips TEXT NOT NULL,
    name TEXT NOT NULL,
    year INTEGER NOT NULL,
    opening INTEGER NOT NULL CHECK (opening > 0),
    closing INTEGER NOT NULL CHECK (closing > 0),
    growth INTEGER NOT NULL CHECK (growth = closing - opening),
    births INTEGER NOT NULL CHECK (births >= 0),
    deaths INTEGER NOT NULL CHECK (deaths >= 0),
    natural INTEGER NOT NULL CHECK (natural = births - deaths),
    domestic INTEGER NOT NULL,
    international INTEGER NOT NULL,
    net_mig INTEGER NOT NULL CHECK (net_mig = domestic + international),
    residual INTEGER NOT NULL CHECK (growth = natural + net_mig + residual),
    PRIMARY KEY (fips, year)
) WITHOUT ROWID;

-- Difference in annual growth, not the difference in the population level.
CREATE VIEW annual_change AS
SELECT *,
    100.0 * growth / opening AS growth_pct,
    growth - LAG(growth) OVER geo AS delta_growth,
    natural - LAG(natural) OVER geo AS delta_natural,
    domestic - LAG(domestic) OVER geo AS delta_domestic,
    international - LAG(international) OVER geo AS delta_international,
    residual - LAG(residual) OVER geo AS delta_residual
FROM population
WINDOW geo AS (PARTITION BY fips ORDER BY year);

CREATE VIEW national_bridge AS
SELECT year, opening, closing, growth, growth_pct,
       natural, domestic, international, residual, delta_growth,
       delta_natural, delta_domestic, delta_international, delta_residual
FROM annual_change
WHERE fips = '00';

-- Rank before display rounding; equal values share rank.
CREATE VIEW state_rankings AS
SELECT *,
    RANK() OVER (PARTITION BY year ORDER BY growth DESC) AS count_rank,
    RANK() OVER (PARTITION BY year ORDER BY growth_pct DESC) AS rate_rank
FROM annual_change
WHERE fips <> '00';
