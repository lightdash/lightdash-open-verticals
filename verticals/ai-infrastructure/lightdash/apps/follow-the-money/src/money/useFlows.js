import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { buildFlows, latestFiled } from './logic';

// Date dimensions are queried at quarter grain (`quarter_quarter`); the shaping code reads `quarter`.
const withQuarter = (rows) => (rows ?? []).map((row) => ({ ...row, quarter: row.quarter_quarter }));

// Four small queries, each against its own explore, all loaded once so moving between quarters is instant.
const companiesQuery = query('fct_company_quarters')
    .label('Cloud companies capital spending by quarter')
    .dimensions(['quarter_quarter', 'company', 'kind', 'all_big_five_reported'])
    .metrics(['total_capital_spending'])
    .filters([{ field: 'year', operator: 'greaterThanOrEqual', value: 2022 }])
    .sorts([{ field: 'quarter_quarter', direction: 'asc' }])
    .limit(1000);

const salesQuery = query('fct_chip_sales')
    .label('Value of AI chips sold by designer and quarter')
    .dimensions(['quarter_quarter', 'designer', 'is_reported_quarter'])
    .metrics(['value_of_chips_sold'])
    .sorts([{ field: 'quarter_quarter', direction: 'asc' }])
    .limit(1000);

const purchasesQuery = query('fct_chip_purchases')
    .label('AI computing power bought by owner, designer and quarter')
    .dimensions(['quarter_quarter', 'owner', 'designer', 'is_reported_quarter'])
    .metrics(['computing_power_bought'])
    .sorts([{ field: 'quarter_quarter', direction: 'asc' }])
    .limit(2000);

const taiwanQuery = query('fct_taiwan_monthly_revenue')
    .label("Taiwan's AI suppliers revenue by quarter")
    .dimensions(['quarter_quarter', 'kind', 'is_in_whole_quarter'])
    .metrics(['total_revenue_usd'])
    .filters([{ field: 'year', operator: 'greaterThanOrEqual', value: 2022 }])
    .sorts([{ field: 'quarter_quarter', direction: 'asc' }])
    .limit(1000);

export function useFlows() {
    const companies = useLightdash(companiesQuery);
    const sales = useLightdash(salesQuery);
    const purchases = useLightdash(purchasesQuery);
    const taiwan = useLightdash(taiwanQuery);
    const all = [companies, sales, purchases, taiwan];
    const loading = all.some((r) => r.loading);
    const error = all.find((r) => r.error)?.error ?? null;
    const flows = useMemo(
        () => (loading ? [] : buildFlows({ companies: withQuarter(companies.data), sales: withQuarter(sales.data), purchases: withQuarter(purchases.data), taiwan: withQuarter(taiwan.data) })),
        [loading, companies.data, sales.data, purchases.data, taiwan.data],
    );
    const filed = useMemo(() => (loading ? null : latestFiled(withQuarter(companies.data))), [loading, companies.data]);
    return { flows, filed, loading, error, lineage: companies.lineage };
}
