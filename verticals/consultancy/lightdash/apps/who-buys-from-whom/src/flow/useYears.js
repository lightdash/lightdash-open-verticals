import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { buildYears } from './logic';

const complete = { field: 'is_current_fiscal_year', operator: 'equals', value: false };
const atLeast = (dollars) => ({ field: 'federal_obligations', operator: 'greaterThanOrEqual', value: dollars });

// The year's whole bill by industry, so both sides of the flow add up exactly.
const totals = query('fct_federal_agencies')
    .label('Federal consulting spending by industry and year')
    .dimensions(['fiscal_year', 'naics'])
    .metrics(['federal_obligations'])
    .filters([complete])
    .limit(500);

// What each agency spends on each industry. Slices under $10m are too thin to draw, and leaving them out
// halves the rows; they are counted in "every other agency".
const agencies = query('fct_federal_agencies')
    .label('Federal consulting spending by agency, industry and year')
    .dimensions(['fiscal_year', 'agency', 'naics'])
    .metrics(['federal_obligations'])
    .filters([complete])
    .metricFilters([atLeast(10_000_000)])
    .limit(5000);

// The 20 largest contractors in each industry each year are plenty to find the eight largest overall.
const recipients = query('fct_federal_recipients')
    .label('Largest federal consulting contractors by industry and year')
    .dimensions(['fiscal_year', 'naics', 'recipient', 'dim_firms.firm'])
    .metrics(['federal_obligations'])
    .filters([complete, { field: 'rank', operator: 'lessThanOrEqual', value: 20 }])
    .limit(5000);

export function useYears() {
    const t = useLightdash(totals);
    const a = useLightdash(agencies);
    const r = useLightdash(recipients);
    const all = [t, a, r];
    const loading = all.some((x) => x.loading);
    const error = all.find((x) => x.error)?.error ?? null;
    const years = useMemo(
        () => (loading ? [] : buildYears({ totals: t.data ?? [], agencies: a.data ?? [], recipients: r.data ?? [] })),
        [loading, t.data, a.data, r.data],
    );
    return { years, loading, error, lineage: a.lineage };
}
