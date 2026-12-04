import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { batchesFromRows, companiesFromRows } from './logic';

const STARTED = { field: 'is_upcoming', operator: 'equals', value: false };

// About 50 rows: every batch that has started, with its companies counted by status today.
const classesQuery = query('fct_yc_companies')
    .label('Companies in every YC batch, by status today')
    .dimensions(['batch', 'batch_year', 'season'])
    .metrics(['total_companies', 'active_companies', 'acquired_companies', 'public_companies', 'inactive_companies', 'ai_companies'])
    .filters([STARTED])
    .limit(200);

const classBase = query('fct_yc_companies')
    .label('Every company in the batch')
    .dimensions(['company', 'one_liner', 'status', 'industry', 'subindustry', 'team_size', 'location', 'is_ai', 'is_top_company',
        'has_launched_on_hn', 'has_filed_form_d', 'form_d_amount_sold', 'tags'])
    .sorts([{ field: 'team_size', direction: 'desc' }])
    .limit(1000);

export function useClasses() {
    const result = useLightdash(classesQuery);
    const batches = useMemo(() => batchesFromRows(result.data), [result.data]);
    return { batches, loading: result.loading, error: result.error };
}

export function useClass(batchName) {
    const q = useMemo(() => classBase.filters([{ field: 'batch', operator: 'equals', value: batchName ?? '' }]), [batchName]);
    const result = useLightdash(q);
    const companies = useMemo(() => companiesFromRows(result.data), [result.data]);
    return { companies, loading: result.loading, error: result.error };
}
