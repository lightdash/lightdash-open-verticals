import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { buildYears } from './logic';

const SPLIT = 2018; // two halves keep each agency query well under the row limit
const complete = { field: 'is_current_fiscal_year', operator: 'equals', value: false };

const agencies = query('fct_federal_agencies')
    .dimensions(['fiscal_year', 'agency', 'naics'])
    .metrics(['federal_obligations']);

const earlyAgencies = agencies
    .label('Federal consulting spending by agency and industry, to 2017')
    .filters([complete, { field: 'fiscal_year', operator: 'lessThan', value: SPLIT }])
    .limit(5000);

const lateAgencies = agencies
    .label('Federal consulting spending by agency and industry, from 2018')
    .filters([complete, { field: 'fiscal_year', operator: 'greaterThanOrEqual', value: SPLIT }])
    .limit(5000);

// The 30 largest contractors in each industry each year are plenty to find the eight largest overall.
const recipients = query('fct_federal_recipients')
    .label('Largest federal consulting contractors by industry and year')
    .dimensions(['fiscal_year', 'naics', 'recipient', 'dim_firms.firm'])
    .metrics(['federal_obligations'])
    .filters([complete, { field: 'rank', operator: 'lessThanOrEqual', value: 30 }])
    .limit(5000);

export function useYears() {
    const early = useLightdash(earlyAgencies);
    const late = useLightdash(lateAgencies);
    const firms = useLightdash(recipients);
    const all = [early, late, firms];
    const loading = all.some((r) => r.loading);
    const error = all.find((r) => r.error)?.error ?? null;
    const years = useMemo(
        () => (loading ? [] : buildYears({ agencies: [...(early.data ?? []), ...(late.data ?? [])], recipients: firms.data ?? [] })),
        [loading, early.data, late.data, firms.data],
    );
    return { years, loading, error, lineage: late.lineage };
}
