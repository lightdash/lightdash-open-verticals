import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { buildTimeline } from './logic';

// Every data centre in every quarter (about 3,000 rows), loaded once so playing and scrubbing are instant.
const centresQuery = query('fct_data_centre_quarters')
    .label('Largest AI data centres, each quarter, with location and notes')
    .dimensions([
        'data_centre', 'quarter_quarter', 'is_plan', 'owner', 'users', 'country', 'address', 'latitude', 'longitude', 'located_by',
        'figures_as_of_day', 'construction_status', 'buildings_operational', 'h100_equivalents', 'capital_cost_usd',
    ])
    .metrics(['total_data_centre_power_mw'])
    .sorts([{ field: 'quarter_quarter', direction: 'asc' }])
    .limit(5000);

// Date dimensions are queried at their grain (`quarter_quarter`, `figures_as_of_day`); the shaping code reads plain names.
const withPlainNames = (rows) => (rows ?? []).map((row) => ({ ...row, quarter: row.quarter_quarter, figures_as_of: row.figures_as_of_day }));

export function useTimeline() {
    const result = useLightdash(centresQuery);
    const timeline = useMemo(() => (result.loading ? null : buildTimeline(withPlainNames(result.data))), [result.loading, result.data]);
    return { timeline, loading: result.loading, error: result.error, lineage: result.lineage };
}
