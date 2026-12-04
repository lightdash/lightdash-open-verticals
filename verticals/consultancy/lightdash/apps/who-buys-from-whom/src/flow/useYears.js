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

// Contractors: every federal company of a firm in the showcase (Booz Allen, Deloitte, Leidos and the rest), so
// their totals are whole, and the 20 largest other contractors in each industry each year, plenty to find the
// eight largest overall.
const recipients = query('fct_federal_recipients')
    .dimensions(['fiscal_year', 'naics', 'recipient', 'dim_firms.firm'])
    .metrics(['federal_obligations'])
    .limit(5000);

const showcaseFirms = recipients
    .label('Federal consulting contracts of the showcase firms by industry and year')
    .filters([complete, { field: 'dim_firms.firm', operator: 'notNull' }]);

const otherContractors = recipients
    .label('Largest other federal consulting contractors by industry and year')
    .filters([complete, { field: 'dim_firms.firm', operator: 'isNull' }, { field: 'rank', operator: 'lessThanOrEqual', value: 20 }]);

export function useYears() {
    const t = useLightdash(totals);
    const a = useLightdash(agencies);
    const f = useLightdash(showcaseFirms);
    const o = useLightdash(otherContractors);
    const all = [t, a, f, o];
    const loading = all.some((x) => x.loading);
    const error = all.find((x) => x.error)?.error ?? null;
    const years = useMemo(
        () => (loading ? [] : buildYears({ totals: t.data ?? [], agencies: a.data ?? [], recipients: [...(f.data ?? []), ...(o.data ?? [])] })),
        [loading, t.data, a.data, f.data, o.data],
    );
    return { years, loading, error, lineage: a.lineage };
}
