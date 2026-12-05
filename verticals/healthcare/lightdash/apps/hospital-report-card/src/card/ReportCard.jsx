import { useMemo } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { HospitalPicker } from './HospitalPicker';
import { Masthead } from './Masthead';
import { Marks } from './Marks';
import { Measures } from './Measures';
import { Peers } from './Peers';
import { ConditionsTable, PenaltyHistory } from './Readmissions';
import { useHospital, useProgramme } from './useCard';
import { displayName, num, peerSets, standfirst } from './logic';
import './card.css';

// Cleveland Clinic, the hospital the Compare a hospital dashboard opens on.
const DEFAULT_HOSPITAL = '360180';

function Section({ number, title, children }) {
    return (
        <section className="rc-section">
            <h2><span>{number}</span>{title}</h2>
            {children}
        </section>
    );
}

export function ReportCard() {
    const programme = useProgramme();
    const [picked, setPicked] = useAppState('hospital', DEFAULT_HOSPITAL, { scope: 'url' });
    const { hospitals } = programme;
    const me = hospitals.find((h) => h.facilityId === String(picked))
        ?? hospitals.find((h) => h.facilityId === DEFAULT_HOSPITAL) ?? hospitals[0] ?? null;
    const facilityId = me?.facilityId ?? DEFAULT_HOSPITAL;
    const hospital = useHospital(facilityId);
    const sets = useMemo(() => (me ? peerSets(hospitals, me, programme.cuts) : []), [hospitals, me, programme.cuts]);

    if (programme.error) return <p className="rc-message">The hospitals did not load: {programme.error.message}</p>;
    if (programme.loading || !me) return <p className="rc-message">Setting the type for 2,900 hospitals…</p>;

    const hacRow = programme.programmes.hac.get(facilityId);
    const vbpRow = programme.programmes.vbp.get(facilityId);
    const name = displayName(me.hospital);
    const lede = standfirst({
        name,
        me,
        state: sets.find((s) => s.key === 'state'),
        hac: hacRow ? { penalised: hacRow.is_penalised === true || hacRow.is_penalised === 'true', fiscalYear: programme.programmes.hacYear } : null,
        vbp: vbpRow ? { score: num(vbpRow.total_performance_score), fiscalYear: programme.programmes.vbpYear } : null,
    });

    return (
        <>
            <div className="rc-desk">
                <HospitalPicker roster={hospitals} current={me} onPick={setPicked} />
                <p className="rc-desk-note">
                    The page address keeps the hospital you pick, so copying it shares this report card.
                </p>
            </div>

            <article className="rc-sheet" aria-label={`Report card for ${name}`}>
                <Masthead me={me} detail={hospital.detail} lineage={hospital.lineage.details} />
                <p className="rc-lede">{lede}</p>
                <ErrorBoundary>
                    <Marks
                        me={me}
                        hacRow={hacRow}
                        vbpRow={vbpRow}
                        hacYear={programme.programmes.hacYear}
                        vbpYear={programme.programmes.vbpYear}
                        detail={hospital.detail}
                        lineage={programme.lineage.roster}
                    />
                </ErrorBoundary>

                <Section number="I" title="Readmissions, condition by condition">
                    <div className="rc-two">
                        <ErrorBoundary>
                            {hospital.loading.conditions ? <p className="rc-quiet">Loading…</p>
                                : <ConditionsTable conditions={hospital.conditions} lineage={hospital.lineage.conditions} />}
                        </ErrorBoundary>
                        <div>
                            <h3 className="rc-sub">Penalty each fiscal year</h3>
                            <ErrorBoundary>
                                {hospital.loading.history ? <p className="rc-quiet">Loading…</p>
                                    : <PenaltyHistory history={hospital.history} stateCode={me.state} lineage={hospital.lineage.history} />}
                            </ErrorBoundary>
                        </div>
                    </div>
                </Section>

                <Section number="II" title="Against its peers">
                    <ErrorBoundary>
                        <Peers me={me} sets={sets} lineage={programme.lineage.vbp} />
                    </ErrorBoundary>
                </Section>

                <Section number="III" title="On Care Compare's quality measures">
                    <ErrorBoundary>
                        {hospital.loading.measures ? <p className="rc-quiet">Loading…</p>
                            : <Measures measures={hospital.measures} lineage={hospital.lineage.measures} />}
                    </ErrorBoundary>
                </Section>

                <footer className="rc-colophon">
                    <p>
                        <b>Sources.</b> CMS Hospital Readmissions Reduction Program supplemental data file (fiscal year {me.fiscalYear});
                        Hospital-Acquired Condition Reduction Program (fiscal year {programme.programmes.hacYear}); Hospital
                        Value-Based Purchasing Program (fiscal year {programme.programmes.vbpYear}); Care Compare hospital general information and quality measures; Medicare
                        Inpatient Hospitals by Provider ({programme.programmes.sizeYear}) for hospital size. All CMS data is in the
                        public domain. The star rating is today's. Maryland, critical access, children's and psychiatric hospitals are
                        not in the readmissions programme, so they are not listed here.
                    </p>
                    <p className="rc-made"><span className="rc-ld" aria-hidden="true" /> Set in Lightdash from the US Hospitals semantic layer</p>
                </footer>
            </article>
        </>
    );
}
