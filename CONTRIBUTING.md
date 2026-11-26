# Contributing

The most useful contribution is keeping the charts correct. Airlines change them a few times a year.

## Ground rules for data

1. **Only published charts.** Use what the airline or program publishes on its own site (page or PDF). Do not take numbers from a booking engine search, a scraper, or memory.
2. **Cite every chart.** Each chart needs at least one entry in `sources` with `url`, `title`, `retrieved` (the date you checked, `YYYY-MM-DD`) and `quality`:
   - `official`: the airline's or program's own page or PDF.
   - `secondary`: a blog or news site quoting the chart. Only when no official copy exists, and then set `"verified": false` on the chart.
3. **Copy numbers exactly.** Keep the airline's band bounds, cabin names and round-trip/one-way basis. If something is unclear on the source, say so in `notes` rather than guessing.
4. **Dynamic programs** (no fixed chart) get `"pricing": "dynamic"` and no rows, with a source showing that prices vary.
5. **Mappings you add** (city to airport, "Oceania" to country codes) go in `notes`, so readers can tell what the airline said from what we inferred.

## Updating a chart

1. Edit the file in `src/open_award_charts/data/programs/<program>.json`.
2. Update `effective` if the airline gives a date, and the source's `retrieved` date.
3. Add or adjust a test in `tests/test_calculator.py` for a route whose price changed.
4. Run:

   ```sh
   python scripts/format_data.py
   pytest
   ```

5. Open a pull request. Please include a screenshot or a quote of the changed rows from the source.

## Adding a program

Start from an existing file with a similar shape:

| Chart shape | Example |
| --- | --- |
| Distance bands within regions | `alaska.json` (partner) |
| Zone to zone | `ana.json` (partner), `eva.json` |
| City list | `jal.json` (jal-international) |
| Whole-journey total distance | `jal.json` (oneworld) |
| Availability tiers | `china-airlines.json` |
| Seasons | `ana.json` (ana-international) |

Key fields:

- `regions`: each region lists `countries` (ISO 3166-1 alpha-2), `airports` (IATA), `subdivisions` (`["US", "Hawaii"]`, matching the subdivision names in [airportsdata](https://github.com/mborsetti/airportsdata)) and optional `exclude_*`.
- `rows`: `between` (two region ids, either order), optional `distance` (`[min, max]`, inclusive, `null` for open-ended), `award`, `season`, and `miles` per cabin (`null` = not offered). **Rows are matched top to bottom and the first match wins**, so put specific rows above general ones.
- `trip`: `one_way`, `round_trip` (add `one_way_ratio` only if the program states it) or `journey` (one price for the whole itinerary by total distance).
- `price_kind`: `starting_at` when the airline labels prices as minimums.

`tests/test_data.py` validates every file against `program.schema.json`, checks country and airport codes, sources, region references and that distance bands don't overlap.

## Help wanted

- Aeroplan: an official list of countries in the North America / Atlantic / Pacific / South America zones.
- American AAdvantage partner chart.
- EVA Air Star Alliance partner chart (downloadable table on evaair.com).
- ANA partner awards: Zone 9 rows and the one-way partner chart.
- An official Cathay Pacific Asia Miles chart to replace the secondary source.
- Singapore KrisFlyer, Korean Air SKYPASS, British Airways Avios, Qatar Privilege Club, Turkish Miles&Smiles.

## Code

```sh
uv venv && uv pip install -e ".[dev]"
pytest
ruff check src tests && ruff format --check src tests
```
