# When to plug in: the prompts

The exact prompts used to build "When to plug in" in the Lightdash data app builder, in order. Use them to rebuild it live.

Project: this one, deployed to your Lightdash. New > Data app.

## Before the first prompt

- Template: **From scratch**
- Theme: **Grid at night**
- Model: **Opus**
- **Attach > Dashboard > French grid**. (The Queries picker lists only charts saved straight into a space. This project's charts are saved inside dashboards, so attach the dashboard.)

## Prompt 1: the app

```
Build a small tool called "When to plug in" that helps someone in France pick the cleanest time of day to use electricity. It is something to play with, not a dashboard: no KPI strip, no grid of charts, no tabs.

Data: use fct_fr_grid for France as a whole (avg_co2_g_per_kwh by local_time and slot, filtered to one local_date) and fct_fr_grid_regional for a single region (avg_co2_g_per_kwh_estimate, same shape, filtered by region_name). Use fct_fr_grid_daily (region_code 'FR' for France, is_complete_day true) for the list of days and for greenest_four_hours_start_hour and avg_co2_at_18h. Each day has up to 48 half hours (slot 0 to 47, local_time like "18:30"); some days have fewer, so draw the half hours that exist.

The screen, top to bottom:
1. Two pickers: where (France, or one of the 12 regions) and which day (default: the newest complete day, is_latest_day true). And a "what are you plugging in" picker with four choices: EV top-up (4 hours at 7 kW), full EV charge (8 hours at 7 kW), wash cycle (2 hours at 1 kW), dishwasher (1.5 hours at 1.2 kW).
2. The centrepiece: one wide curve of CO2 per kWh through the day, with a soft glow, coloured from mint where it is cleanest to orange where it is dirtiest. On top of it sits a block as wide as the chosen appliance's run time. The person drags the block left and right along the day with the mouse or with the arrow keys. It snaps to half hours and cannot leave the day.
3. A live readout that follows the block: the grams of CO2 that run would cause starting at that time, and the same run starting at 18:00, and the difference as a percentage.
4. A "Find the cleanest window" button that slides the block, with an animation, to the start time with the lowest total CO2 for that run.

CO2 for a run = the sum over its half hours of (kW x 0.5 hours x grams per kWh). Regional figures are estimates: say "estimate" next to any regional number.
```

### If it asks clarifying questions

- Who is it for? "People at a French energy supplier showing customers why flexible tariffs matter."
- Which metric matters most? "CO2 saved against plugging in at 18:00."
- Anything to avoid? "Money, prices and tariffs. The data has none."

The first build took 1 minute 41 seconds and asked no questions, because the prompt is specific. A vaguer prompt gets clarifying questions first.

## Prompt 2: fix what you see, and make the readout the hero

Version 1 worked but came out white with a black curve: the generated app had not loaded the theme's stylesheet. That is a good thing to show, because the fix is one sentence. If your version 1 already has the dark theme, send only the second half.

```
The Grid at night theme is not showing: the page is white and the curve is black. Make the app use the theme: the dark night-sky background, light text, and the theme's colours. Draw the curve as a glowing line coloured along its length from mint (--co2-clean) where the day is cleanest to orange (--co2-dirty) where it is dirtiest, and make the draggable block and the main button the theme's pink. Then make the readout the hero of the page: one big number for the percentage saved against 18:00, and under it say it as a sentence, for example "Charging from 02:30 saves 61% of the CO2 of plugging in at 18:00." If the chosen window is worse than 18:00, say so plainly. Keep the kilograms as a smaller line.
```

To show the element picker instead, turn it on, click the readout, and send only the "make the readout the hero" half.

## Prompt 3: night against midday (attach a screenshot of the app first)

```
Under the curve add a strip for the last 90 days: one small mark per day placed at the hour of day the cleanest four hours began (greenest_four_hours_start_hour from fct_fr_grid_daily), so you can see at a glance whether the clean window falls at night or in the midday sun. Follow the place picker. Clicking a mark loads that day. Also add a "Reset" control that puts the place, appliance and day back to their defaults.
```

The builder had already made the app remember each person's place and appliance, and put the day in the link, without being asked.

## Prompt 4: show restore

Send something you will not keep:

```
Make everything orange.
```

Then click version 3 in the timeline and choose **Restore this version**.

## What the finished copy has on top

Versions 4 and 5 of the finished app were uploaded from code, not prompted: a fix for the "cleanest four hours began at" time (the generated code rounded 02:30 to 03:00) and moving the answer above the 90-day strip. See `lightdash/apps/when-to-plug-in`.

## After the build, to show

- **⋯ > View network**: the Queries tab lists every query the app ran. **Open in Explore** on one. **Save to Lightdash** on the day-curve query, into the French grid space.
- **⋯ > Capture thumbnail**.
- Move the app to the **French grid** space and share it.
- **Scheduled delivery**: weekly, Monday 08:00, CSV.
