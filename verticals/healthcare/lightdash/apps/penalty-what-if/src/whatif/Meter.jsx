import { CAP, money, pct, pointsChange } from './logic';

/** The output: the cut this scenario gives against CMS's actual cut, on a scale with the 3% cap marked. */
export function Meter({ scenario, actual, fiscalYear, payments, moved, onReset, onMedian }) {
    // No figures until the hospital's conditions have loaded: worked out from none, the cut would read a false 0%.
    if (!scenario || !actual) {
        return (
            <section className="wi-meter" aria-busy="true">
                <p className="wi-kicker">Medicare payment cut, fiscal year {fiscalYear}</p>
                <p className="wi-message">Working out the cut from its six conditions…</p>
            </section>
        );
    }
    const top = Math.max(0.04, Math.ceil((scenario.uncapped + 0.002) * 100) / 100);
    const x = (v) => `${(Math.min(v, top) / top) * 100}%`;
    const ticks = [];
    for (let t = 0; t <= top + 1e-9; t += top > 0.06 ? 0.02 : 0.01) ticks.push(Math.round(t * 100) / 100);
    const dollars = payments?.amount ? scenario.penalty * payments.amount : null;
    const actualDollars = payments?.amount ? actual.penalty * payments.amount : null;

    return (
        <section className="wi-meter" aria-live="polite">
            <p className="wi-kicker">Medicare payment cut, fiscal year {fiscalYear}</p>
            <div className="wi-readout">
                <p className={`wi-big${scenario.capBites ? ' wi-big-cap' : ''}`}>{pct(scenario.penalty)}</p>
                <div className="wi-readout-side">
                    <p><span className="wi-swatch wi-swatch-actual" />CMS's actual cut <b>{pct(actual.penalty)}</b></p>
                    <p className={moved ? 'wi-delta wi-delta-on' : 'wi-delta'}>{moved ? `${pointsChange(scenario.penalty, actual.penalty)} on CMS's figure` : 'Move a fader to start'}</p>
                </div>
            </div>

            <div className="wi-scale" role="img" aria-label={`A cut of ${pct(scenario.penalty)} on a scale to ${pct(top, 0)}, with the 3% cap marked`}>
                <div className="wi-scale-bar" style={{ width: x(Math.min(scenario.uncapped, CAP)) }} />
                {scenario.capBites && (
                    <div className="wi-scale-over" style={{ left: x(CAP), width: `calc(${x(scenario.uncapped)} - ${x(CAP)})` }} />
                )}
                <div className="wi-scale-cap" style={{ left: x(CAP) }}><span>3% cap</span></div>
                <div className="wi-scale-actual" style={{ left: x(actual.penalty) }} />
                <div className="wi-scale-ticks">
                    {ticks.map((t) => <span key={t} style={{ left: x(t) }}>{(t * 100).toFixed(0)}%</span>)}
                </div>
            </div>

            {scenario.capBites ? (
                <p className="wi-capnote">
                    <b>The cap bites.</b> The formula comes to {pct(scenario.uncapped)}, but the law lets Medicare cut no more
                    than 3%, so {pct(scenario.uncapped - CAP)} of it is never charged.
                </p>
            ) : (
                <p className="wi-capnote wi-capnote-quiet">
                    {scenario.penalty === 0
                        ? 'No condition is above its peer median, so Medicare pays this hospital in full.'
                        : `${pct(CAP - scenario.penalty)} of headroom before the 3% cap.`}
                </p>
            )}

            <dl className="wi-facts">
                <div>
                    <dt>Payment adjustment factor</dt>
                    <dd>{scenario.factor.toFixed(4)}<small>Medicare pays {(scenario.factor * 100).toFixed(2)} cents on each dollar</small></dd>
                </div>
                {dollars !== null && (
                    <div>
                        <dt>In dollars, roughly</dt>
                        <dd>
                            {money(dollars)} a year
                            <small>
                                {moved ? `Against ${money(actualDollars)} at CMS's figures. ` : ''}A share of the {money(payments.amount)} Medicare
                                paid for its inpatient stays in {payments.year}. An upper estimate: the cut applies to base payments only.
                            </small>
                        </dd>
                    </div>
                )}
            </dl>

            <div className="wi-buttons">
                <button type="button" onClick={onReset} disabled={!moved}>Back to CMS's figures</button>
                <button type="button" onClick={onMedian}>Every condition at its peer median</button>
            </div>
        </section>
    );
}
