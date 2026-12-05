import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { conditionsFromRows, conditionsStatus, num, rosterFromRows } from './logic';

const PENALTIES = 'fct_readmission_penalties';
const CONDITIONS = 'fct_readmission_conditions';
const PAYMENTS = 'fct_inpatient_hospital_years';
const LATEST = { field: 'is_latest_year', operator: 'equals', value: true };

// Every hospital in the newest year of the programme (about 2,900), for the picker and the year's neutrality modifier.
const rosterQuery = query(PENALTIES)
    .label('Hospitals in the newest year of the readmissions programme')
    .dimensions(['facility_id', 'hospital', 'state', 'fiscal_year', 'penalty_pct', 'payment_adjustment_factor', 'neutrality_modifier', 'conditions_penalised'])
    .filters([LATEST])
    .sorts([{ field: 'hospital', direction: 'asc' }])
    .limit(5000);

const conditionsBase = query(CONDITIONS)
    .label("The hospital's six conditions, newest fiscal year")
    .dimensions(['facility_id', 'condition_code', 'eligible_discharges', 'has_enough_cases', 'excess_readmission_ratio', 'peer_group_median_ratio', 'is_penalised', 'share_of_payments_pct'])
    .limit(20);

const paymentsBase = query(PAYMENTS)
    .label("What Medicare paid the hospital for inpatient stays, newest calendar year")
    .dimensions(['facility_id', 'year', 'medicare_payments'])
    .limit(5);

export function useRoster() {
    const result = useLightdash(rosterQuery);
    const roster = useMemo(() => rosterFromRows(result.data), [result.data]);
    return { roster, loading: result.loading, error: result.error, lineage: result.lineage };
}

export function useHospital(facilityId) {
    const conditionsQuery = useMemo(
        () => conditionsBase.filters([{ field: 'facility_id', operator: 'equals', value: facilityId }, LATEST]),
        [facilityId],
    );
    const paymentsQuery = useMemo(
        () => paymentsBase.filters([{ field: 'facility_id', operator: 'equals', value: facilityId }, LATEST]),
        [facilityId],
    );
    const conditionsResult = useLightdash(conditionsQuery);
    const paymentsResult = useLightdash(paymentsQuery);
    const conditions = useMemo(() => conditionsFromRows(conditionsResult.data), [conditionsResult.data]);
    const payments = useMemo(() => {
        const row = paymentsResult.loading ? null : paymentsResult.data?.[0];
        return row && String(row.facility_id) === String(facilityId) ? { year: num(row.year), amount: num(row.medicare_payments) } : null;
    }, [paymentsResult.data, paymentsResult.loading, facilityId]);
    // The query result keeps the last hospital's rows until the new ones arrive, so readiness checks whose rows they are.
    const status = conditionsStatus({
        facilityId,
        rows: conditionsResult.data,
        loading: conditionsResult.loading,
        error: conditionsResult.error,
    });
    return {
        conditions,
        payments,
        status,
        error: conditionsResult.error,
        lineage: conditionsResult.lineage,
        paymentsLineage: paymentsResult.lineage,
    };
}
