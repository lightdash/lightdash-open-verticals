import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { fillWeeks, num, summarise, titleCase } from './logic';

// Every Christmas product, season and week in one go (about 3,600 rows), so changing product is instant.
const bookQuery = query('fct_product_run_up')
    .label('Christmas products by week of the run-up')
    .dimensions(['stock_code', 'description', 'year', 'run_up_week'])
    .metrics(['total_units', 'total_revenue', 'total_orders', 'total_first_time_buyers'])
    .sorts([{ field: 'stock_code', direction: 'asc' }])
    .limit(5000);

export const YEARS = [2011, 2010];

export function useBook() {
    const result = useLightdash(bookQuery);
    const products = useMemo(() => {
        const byCode = new Map();
        (result.data ?? []).forEach((row) => {
            const code = String(row.stock_code);
            if (!byCode.has(code)) byCode.set(code, { code, name: titleCase(row.description), rows: { 2010: [], 2011: [] } });
            const year = num(row.year);
            byCode.get(code).rows[year]?.push({
                run_up_week: row.run_up_week,
                units: row.total_units,
                revenue: row.total_revenue,
                orders: row.total_orders,
                buyers: row.total_first_time_buyers,
            });
        });
        return [...byCode.values()]
            .map((product) => {
                const seasons = Object.fromEntries(YEARS.map((year) => [year, fillWeeks(product.rows[year])]));
                const totals = Object.fromEntries(YEARS.map((year) => [year, summarise(seasons[year], 1)]));
                return { code: product.code, name: product.name, seasons, totals };
            })
            .sort((a, b) => b.totals[2011].totalUnits - a.totals[2011].totalUnits || a.name.localeCompare(b.name));
    }, [result.data]);
    return { products, loading: result.loading, error: result.error };
}
