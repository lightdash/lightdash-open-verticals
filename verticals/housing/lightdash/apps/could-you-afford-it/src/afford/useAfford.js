import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { buildCouncils, num } from './logic';

// The newest month of the UK House Price Index for every council in the UK (about 360 rows), every home type at once,
// so moving a slider or picking a home type never waits for a query.
const pricesQuery = query('fct_house_price_index')
    .label('Average price of each kind of home in every UK council, newest month')
    .dimensions([
        'local_authority_code', 'area_name', 'month_month', 'average_price', 'first_time_buyer_price',
        'flat_price', 'terraced_price', 'semi_detached_price', 'detached_price',
    ])
    .filters([
        { field: 'is_latest_month', operator: 'equals', value: true },
        { field: 'area_type', operator: 'equals', value: 'Local authority' },
    ])
    .sorts([{ field: 'area_name', direction: 'asc' }])
    .limit(1000);

// Median pay of each council's residents for the last few years; the newest published year is picked per council.
const payQuery = query('fct_earnings')
    .label("Median annual pay of each council's residents, last three years")
    .dimensions(['local_authority_code', 'period_start_year', 'median_annual_pay_gbp', 'is_provisional'])
    .filters([
        { field: 'is_predecessor_area', operator: 'equals', value: false },
        { field: 'local_authority_code', operator: 'notNull' },
        { field: 'period_start_year', operator: 'inThePast', value: 3, unit: 'years' },
    ])
    .limit(3000);

// The Bank of England's newest quoted five-year fixed mortgage rate.
const rateQuery = query('fct_interest_rates')
    .label('Newest five-year fixed mortgage rate')
    .dimensions(['period_start_month', 'fixed_5yr_75ltv'])
    .filters([{ field: 'fixed_5yr_75ltv', operator: 'notNull' }])
    .sorts([{ field: 'period_start_month', direction: 'desc' }])
    .limit(1);

export function useAfford() {
    const prices = useLightdash(pricesQuery);
    const pay = useLightdash(payQuery);
    const rate = useLightdash(rateQuery);
    const councils = useMemo(
        () => (prices.loading || pay.loading ? null : buildCouncils(prices.data, pay.data)),
        [prices.loading, prices.data, pay.loading, pay.data],
    );
    const month = prices.data?.[0]?.month_month ?? null;
    const latestRate = rate.data?.[0] ? { pct: num(rate.data[0].fixed_5yr_75ltv), month: rate.data[0].period_start_month } : null;
    return {
        councils,
        month,
        rate: latestRate,
        loading: prices.loading || pay.loading,
        error: prices.error ?? pay.error ?? null,
        lineage: prices.lineage,
    };
}
