# Grid at night

Apps in this theme show the electricity grid as something alive at night: dark sky, glowing sources, power moving.

## Look

- The page is dark (`--background`). Panels are a shade lighter (`--card`), with soft edges and no heavy borders.
- Pink (`--primary`) is the one accent. Use it for the thing the person is holding or has selected, and nowhere else.
- Each electricity source has one colour, the `--source-*` variables. Nuclear is violet, wind pale blue, solar amber, hydro blue, gas and other burning plant orange, bioenergy green.
- Clean to dirty CO2 runs from `--co2-clean` (mint) to `--co2-dirty` (orange).
- Numbers use the `.numeric` class so digits line up. Big numbers are big: one hero figure per screen.
- Things that carry power glow: use soft outer glows and gentle motion, not hard outlines.

## Words

- Sentence case. Short sentences. No em dashes.
- Say what a number means in a sentence where there is room, for example "Charging from 02:30 saves 61% of the CO2 of plugging in at 18:00."
- Megawatts as "MW", gigawatt hours as "GWh", CO2 as "g CO2 per kWh".
- Times are French local time, 24-hour clock.

## Never

- A dashboard: KPI strip, grid of charts, tabs.
- Money, prices or tariffs. The data has none.
- A regional CO2 figure without the word "estimate".
