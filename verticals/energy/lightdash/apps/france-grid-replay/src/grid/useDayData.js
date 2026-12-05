import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { DAY_LIMIT, NATIONAL_SOURCES, REGIONAL_SOURCES } from './constants';
import { isoDay, num } from './format';

const nationalBase = query('fct_fr_grid')
    .label('France through the day')
    .dimensions(['local_date', 'slot', 'local_time'])
    .metrics([
        'avg_demand_mw', 'avg_forecast_mw', 'avg_nuclear_mw', 'avg_hydro_mw', 'avg_wind_mw', 'avg_solar_mw',
        'avg_bioenergy_mw', 'avg_gas_mw', 'avg_coal_mw', 'avg_oil_mw', 'avg_net_import_mw', 'avg_co2_g_per_kwh',
    ])
    .sorts([{ field: 'slot', direction: 'asc' }])
    .limit(60);

const regionalBase = query('fct_fr_grid_regional')
    .label('Regions through the day')
    .dimensions(['slot', 'region_code'])
    .metrics([
        'avg_demand_mw', 'avg_nuclear_mw', 'avg_hydro_mw', 'avg_wind_mw', 'avg_solar_mw', 'avg_bioenergy_mw',
        'avg_thermal_mw', 'avg_net_inflow_mw', 'avg_co2_g_per_kwh_estimate',
    ])
    .sorts([{ field: 'slot', direction: 'asc' }])
    .limit(700);

const flowsBase = query('fct_fr_border_flows')
    .label('Border flows through the day')
    .dimensions(['slot', 'border'])
    .metrics(['avg_flow_mw'])
    .sorts([{ field: 'slot', direction: 'asc' }])
    .limit(300);

const daysQuery = query('fct_fr_grid_daily')
    .label('Days worth watching')
    .dimensions(['local_date'])
    .metrics(['total_sent_out_gwh', 'total_brought_in_gwh', 'max_peak_demand_mw', 'max_co2_spread', 'wind_share', 'solar_share'])
    .filters([
        { field: 'region_code', operator: 'equals', value: 'FR' },
        { field: 'is_complete_day', operator: 'equals', value: true },
    ])
    .sorts([{ field: 'local_date', direction: 'desc' }])
    .limit(DAY_LIMIT);

// With no day chosen, ask for the newest complete day directly, so the first load does not wait to learn its date.
const onDay = (base, day) => base.filters([
    day ? { field: 'local_date', operator: 'equals', value: day } : { field: 'is_latest_day', operator: 'equals', value: true },
]);

const mix = (row, sources) => Object.fromEntries(sources.map((key) => [key, Math.max(0, num(row[`avg_${key}_mw`]))]));

// One day of the grid, shaped for the replay: rows in time order, plus regions and borders keyed by slot.
export function useDay(day) {
    const national = useLightdash(useMemo(() => onDay(nationalBase, day), [day]));
    const regional = useLightdash(useMemo(() => onDay(regionalBase, day), [day]));
    const flows = useLightdash(useMemo(() => onDay(flowsBase, day), [day]));

    const rows = useMemo(
        () => (national.data ?? [])
            .map((row) => {
                const sources = mix(row, NATIONAL_SOURCES);
                const production = Object.values(sources).reduce((a, b) => a + b, 0);
                const lowCarbon = production - sources.gas - sources.coal - sources.oil;
                return {
                    raw: row,
                    slot: num(row.slot),
                    local_time: String(row.local_time),
                    demand: num(row.avg_demand_mw),
                    netImport: num(row.avg_net_import_mw),
                    co2: num(row.avg_co2_g_per_kwh),
                    sources,
                    production,
                    lowCarbonShare: production ? lowCarbon / production : 0,
                };
            })
            .sort((a, b) => a.slot - b.slot),
        [national.data],
    );

    const regionsBySlot = useMemo(() => {
        const bySlot = new Map();
        (regional.data ?? []).forEach((row) => {
            const slot = num(row.slot);
            const sources = mix(row, REGIONAL_SOURCES);
            const production = Object.values(sources).reduce((a, b) => a + b, 0);
            if (!bySlot.has(slot)) bySlot.set(slot, new Map());
            bySlot.get(slot).set(String(row.region_code), {
                raw: row,
                demand: num(row.avg_demand_mw),
                netInflow: num(row.avg_net_inflow_mw),
                co2: row.avg_co2_g_per_kwh_estimate == null ? null : num(row.avg_co2_g_per_kwh_estimate),
                sources,
                production,
            });
        });
        return bySlot;
    }, [regional.data]);

    const flowsBySlot = useMemo(() => {
        const bySlot = new Map();
        (flows.data ?? []).forEach((row) => {
            const slot = num(row.slot);
            if (!bySlot.has(slot)) bySlot.set(slot, {});
            bySlot.get(slot)[String(row.border)] = num(row.avg_flow_mw);
        });
        return bySlot;
    }, [flows.data]);

    // The biggest region output and border flow of the day, so sizes stay steady while it plays.
    const scale = useMemo(() => {
        let production = 1;
        let flow = 1;
        regionsBySlot.forEach((regions) => regions.forEach((r) => { production = Math.max(production, r.production, r.demand); }));
        flowsBySlot.forEach((borders) => Object.values(borders).forEach((mw) => { flow = Math.max(flow, Math.abs(mw)); }));
        return { production, flow };
    }, [regionsBySlot, flowsBySlot]);

    return {
        day: day ?? isoDay(national.data?.[0]?.local_date),
        rows,
        regionsBySlot,
        flowsBySlot,
        scale,
        loading: national.loading || regional.loading || flows.loading,
        error: national.error || regional.error || flows.error,
        results: { national, regional, flows },
    };
}

const best = (rows, field) => rows.reduce((top, row) => (num(row[field]) > num(top?.[field] ?? -Infinity) ? row : top), null);

// The newest complete day, and a handful of days picked because something happens on them.
export function useDays() {
    const result = useLightdash(daysQuery);
    return useMemo(() => {
        const rows = (result.data ?? []).filter((row) => isoDay(row.local_date));
        const pick = (label, why, row) => (row ? { label, why, day: isoDay(row.local_date) } : null);
        const picks = [
            pick('Latest day', 'The newest full day of data', rows[0]),
            pick('Windiest', 'Wind made its biggest share of the power', best(rows, 'wind_share')),
            pick('Sunniest', 'Solar made its biggest share of the power', best(rows, 'solar_share')),
            pick('Peak demand', 'The highest demand since 2023', best(rows, 'max_peak_demand_mw')),
            pick('Biggest export', 'France sent the most power abroad', best(rows, 'total_sent_out_gwh')),
            pick('Leaning on neighbours', 'France brought in the most power', best(rows, 'total_brought_in_gwh')),
            pick('Widest CO2 swing', 'The cleanest and dirtiest half hours were furthest apart', best(rows, 'max_co2_spread')),
        ].filter(Boolean);
        const days = rows.map((row) => isoDay(row.local_date));
        return {
            picks,
            latest: days[0] ?? null,
            earliest: days[days.length - 1] ?? null,
            known: new Set(days),
            truncated: (result.data ?? []).length >= DAY_LIMIT,
            loading: result.loading,
            error: result.error,
            lineage: result.lineage,
        };
    }, [result.data, result.loading, result.error, result.lineage]);
}
