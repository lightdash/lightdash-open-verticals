import { useMemo } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { Fader } from './Fader';
import { HospitalPicker } from './HospitalPicker';
import { Meter } from './Meter';
import { Workings } from './Workings';
import { useHospital, useRoster } from './useWhatIf';
import { CAP, cleanOverrides, displayName, penaltyFor, placeOf, withOverrides } from './logic';
import './whatif.css';

/** The hospitals the app opens on and suggests: one just under the cap, and one the formula takes past it. */
function landmarks(roster) {
    const capped = roster.filter((h) => h.penalty >= CAP).sort((a, b) => (b.conditionsPenalised ?? 0) - (a.conditionsPenalised ?? 0))[0];
    const under = roster.filter((h) => h.penalty < CAP && (h.conditionsPenalised ?? 0) >= 3).sort((a, b) => b.penalty - a.penalty)[0];
    return { capped, under };
}

export function WhatIf() {
    const { roster, loading: rosterLoading, error: rosterError, lineage: rosterLineage } = useRoster();
    const [picked, setPicked] = useAppState('hospital', '', { scope: 'url' });
    const [rawOverrides, setOverrides] = useAppState('ratios', {}, { scope: 'url' });
    const overrides = cleanOverrides(rawOverrides);

    const marks = useMemo(() => landmarks(roster), [roster]);
    const current = roster.find((h) => h.facilityId === picked) ?? marks.under ?? roster[0] ?? null;
    const facilityId = current?.facilityId ?? '';
    const { conditions, payments, status, error, lineage, paymentsLineage } = useHospital(facilityId);
    const ready = status === 'ready';

    const nm = current?.neutralityModifier ?? null;
    const actual = useMemo(() => penaltyFor(conditions, nm), [conditions, nm]);
    const scenarioConditions = useMemo(() => withOverrides(conditions, overrides), [conditions, overrides]);
    const scenario = useMemo(() => penaltyFor(scenarioConditions, nm), [scenarioConditions, nm]);
    const moved = conditions.some((c, i) => Math.abs((scenarioConditions[i].ratio ?? 0) - (c.ratio ?? 0)) > 0.0005);

    const pick = (id) => { setPicked(id); setOverrides({}); };
    const setRatio = (code, value) => setOverrides((prev) => ({ ...cleanOverrides(prev), [code]: value }));
    const allAtMedian = () => setOverrides(Object.fromEntries(
        conditions.filter((c) => c.enoughCases && c.ratio !== null && c.median !== null).map((c) => [c.code, Math.round(c.median * 1000) / 1000]),
    ));

    if (rosterError) return <p className="wi-message">The hospital list did not load: {rosterError.message}</p>;
    if (rosterLoading || !current) return <p className="wi-message">Loading the hospitals in the readmissions programme…</p>;

    const suggestions = [
        marks.under && { facilityId: marks.under.facilityId, label: `${displayName(marks.under.hospital)} (just under the cap)` },
        marks.capped && { facilityId: marks.capped.facilityId, label: `${displayName(marks.capped.hospital)} (formula past the cap)` },
    ].filter((s) => s && s.facilityId !== facilityId);

    return (
        <>
            <div className="wi-top" {...rosterLineage}>
                <div className="wi-hospital">
                    <p className="wi-kicker">{placeOf(current.hospital)} · CMS number {current.facilityId}</p>
                    <h2>{displayName(current.hospital)}</h2>
                    <p className="wi-hospital-sub">
                        {ready ? (
                            <>
                                Penalised on {actual.terms.filter((t) => t.counted).length} of 6 conditions in fiscal year {current.fiscalYear}.
                                {' '}CMS cut its Medicare payments by {(actual.penalty * 100).toFixed(2)}%.
                            </>
                        ) : status === 'empty' ? (
                            `CMS published no condition figures for it in fiscal year ${current.fiscalYear}.`
                        ) : (
                            `Loading its penalty for fiscal year ${current.fiscalYear}…`
                        )}
                    </p>
                </div>
                <HospitalPicker roster={roster} current={current} onPick={pick} suggestions={suggestions} />
            </div>

            {status === 'error' ? (
                <p className="wi-message">This hospital's conditions did not load: {error.message}</p>
            ) : status === 'empty' ? (
                <p className="wi-message">
                    CMS published no condition figures for this hospital in fiscal year {current.fiscalYear}, so there is
                    nothing to move. Pick another hospital.
                </p>
            ) : (
                <div className="wi-desk">
                    <div className="wi-strips" {...lineage}>
                        {!ready ? (
                            <p className="wi-message">Loading its six conditions…</p>
                        ) : (
                            scenarioConditions.map((c, i) => (
                                <Fader key={c.code} condition={c} actual={conditions[i]} onChange={(v) => setRatio(c.code, v)} />
                            ))
                        )}
                        <p className="wi-strips-hint">
                            Drag a fader, or select it and use the arrow keys. The amber band is above the peer median, where a
                            condition starts to cost the hospital. Double-click a fader to put it back.
                        </p>
                    </div>
                    <div {...paymentsLineage}>
                        <Meter
                            scenario={ready ? scenario : null}
                            actual={ready ? actual : null}
                            fiscalYear={current.fiscalYear}
                            payments={payments}
                            moved={moved}
                            onReset={() => setOverrides({})}
                            onMedian={allAtMedian}
                        />
                    </div>
                </div>
            )}

            {ready && <Workings scenario={scenario} neutralityModifier={nm} fiscalYear={current.fiscalYear} />}
        </>
    );
}
