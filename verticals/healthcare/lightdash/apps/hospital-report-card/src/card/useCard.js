import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { bestAndWorst, bool, buildPeers, conditionsFromRows, num } from './logic';

const LATEST = { field: 'is_latest_year', operator: 'equals', value: true };
const byHospital = (id) => ({ field: 'facility_id', operator: 'equals', value: id });

// Every hospital in the newest year of each programme (about 3,000 rows each), so peers can be ranked in the browser.
const rosterQuery = query('fct_readmission_penalties')
    .label('Readmission penalty for every hospital, newest fiscal year')
    .dimensions(['facility_id', 'hospital', 'state', 'fiscal_year', 'penalty_pct', 'overall_rating', 'peer_group', 'conditions_penalised'])
    .filters([LATEST])
    .sorts([{ field: 'hospital', direction: 'asc' }])
    .limit(5000);
const hacQuery = query('fct_hac_program')
    .label('Hospital-acquired condition scores, newest fiscal year')
    .dimensions(['facility_id', 'fiscal_year', 'total_hac_score', 'is_penalised', 'psi_90', 'clabsi_sir', 'cauti_sir', 'ssi_sir', 'cdi_sir', 'mrsa_sir'])
    .filters([LATEST])
    .limit(5000);
const vbpQuery = query('fct_value_based_purchasing')
    .label('Value-based purchasing scores, newest fiscal year')
    .dimensions(['facility_id', 'fiscal_year', 'total_performance_score', 'clinical_outcomes_score', 'patient_experience_score', 'safety_score', 'efficiency_score', 'score_quarter'])
    .filters([LATEST])
    .limit(5000);
const sizeQuery = query('fct_inpatient_hospital_years')
    .label('Medicare inpatient stays at every hospital, newest calendar year')
    .dimensions(['facility_id', 'year', 'discharges'])
    .filters([LATEST])
    .limit(5000);

const detailsBase = query('dim_hospitals')
    .label('The hospital on Care Compare')
    .dimensions(['facility_id', 'city', 'county', 'hospital_type', 'hospital_ownership', 'has_emergency_services', 'years_penalised', 'years_in_programme'])
    .limit(1);
const conditionsBase = query('fct_readmission_conditions')
    .label("The hospital's six readmission conditions, newest fiscal year")
    .dimensions(['condition_code', 'condition', 'eligible_discharges', 'has_enough_cases', 'excess_readmission_ratio', 'peer_group_median_ratio', 'is_penalised', 'share_of_payments_pct', 'predicted_readmission_rate', 'expected_readmission_rate'])
    .limit(20);
const historyBase = query('fct_readmission_penalties')
    .label("The hospital's readmission penalty each fiscal year, against the national and state averages")
    .dimensions(['fiscal_year', 'penalty_pct'])
    .metrics(['national_average_penalty', 'state_average_penalty'])
    .sorts([{ field: 'fiscal_year', direction: 'asc' }])
    .limit(50);
const measuresBase = query('fct_hospital_measures')
    .label("The hospital's Care Compare quality measures")
    .dimensions(['measure_id', 'measure', 'measure_group', 'unit', 'better_when', 'score', 'better_than_pct_of_hospitals'])
    .limit(100);

export function useProgramme() {
    const roster = useLightdash(rosterQuery);
    const hac = useLightdash(hacQuery);
    const vbp = useLightdash(vbpQuery);
    const size = useLightdash(sizeQuery);
    const peers = useMemo(
        () => buildPeers({ roster: roster.data, hac: hac.data, vbp: vbp.data, size: size.data }),
        [roster.data, hac.data, vbp.data, size.data],
    );
    const programmes = useMemo(() => ({
        hac: new Map((hac.data ?? []).map((r) => [String(r.facility_id), r])),
        vbp: new Map((vbp.data ?? []).map((r) => [String(r.facility_id), r])),
        hacYear: num(hac.data?.[0]?.fiscal_year),
        vbpYear: num(vbp.data?.[0]?.fiscal_year),
        sizeYear: num(size.data?.[0]?.year),
    }), [hac.data, vbp.data, size.data]);
    return {
        ...peers,
        programmes,
        loading: roster.loading || hac.loading || vbp.loading || size.loading,
        error: roster.error || hac.error || vbp.error || size.error,
        lineage: { roster: roster.lineage, hac: hac.lineage, vbp: vbp.lineage, size: size.lineage },
    };
}

export function useHospital(facilityId) {
    const filtered = (base, latest) => base.filters(latest ? [byHospital(facilityId), LATEST] : [byHospital(facilityId)]);
    const queries = useMemo(() => ({
        details: filtered(detailsBase, false),
        conditions: filtered(conditionsBase, true),
        history: filtered(historyBase, false),
        measures: filtered(measuresBase, false),
    }), [facilityId]); // eslint-disable-line react-hooks/exhaustive-deps
    const details = useLightdash(queries.details);
    const conditions = useLightdash(queries.conditions);
    const history = useLightdash(queries.history);
    const measures = useLightdash(queries.measures);

    const detail = useMemo(() => {
        const row = details.data?.[0];
        if (!row) return null;
        return {
            city: row.city,
            county: row.county,
            type: row.hospital_type,
            ownership: row.hospital_ownership,
            emergency: bool(row.has_emergency_services),
            yearsPenalised: num(row.years_penalised),
            yearsInProgramme: num(row.years_in_programme),
        };
    }, [details.data]);

    return {
        detail,
        conditions: useMemo(() => conditionsFromRows(conditions.data), [conditions.data]),
        history: useMemo(() => (history.data ?? []).map((r) => ({
            year: num(r.fiscal_year),
            penalty: num(r.penalty_pct),
            national: num(r.national_average_penalty),
            state: num(r.state_average_penalty),
        })), [history.data]),
        measures: useMemo(() => bestAndWorst(measures.data), [measures.data]),
        loading: { details: details.loading, conditions: conditions.loading, history: history.loading, measures: measures.loading },
        error: details.error || conditions.error || history.error || measures.error,
        lineage: { details: details.lineage, conditions: conditions.lineage, history: history.lineage, measures: measures.lineage },
    };
}
