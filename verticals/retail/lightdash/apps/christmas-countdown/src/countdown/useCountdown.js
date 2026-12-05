import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { buildSeries } from './logic';

// Every series, Christmas and day in one go (about 6,500 rows), so switching series or day is instant.
const countdownQuery = query('fct_christmas_spending')
    .label('Daily card spending around each Christmas')
    .dimensions(['series', 'series_group', 'series_order', 'season', 'spend_date', 'days_to_christmas', 'black_friday', 'is_complete_season'])
    .metrics(['average_against_october'])
    .sorts([{ field: 'spend_date', direction: 'asc' }])
    .limit(10000);

export function useCountdown() {
    const result = useLightdash(countdownQuery);
    const series = useMemo(() => buildSeries(result.data ?? []), [result.data]);
    return { series, loading: result.loading, error: result.error };
}
