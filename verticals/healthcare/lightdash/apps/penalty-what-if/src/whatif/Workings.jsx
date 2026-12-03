import { CAP, pct } from './logic';

/** How CMS works the penalty out, in plain words, beside the same sum done live on the faders' values. */
export function Workings({ scenario, neutralityModifier, fiscalYear }) {
    const counted = scenario.terms.filter((t) => t.counted);
    return (
        <section className="wi-workings">
            <div className="wi-method">
                <h2>How Medicare works it out</h2>
                <ol>
                    <li>
                        <b>Six conditions.</b> For heart attack, heart failure, pneumonia, COPD, heart bypass surgery and hip or
                        knee replacement, CMS divides the hospital's readmissions within 30 days by the number expected of an
                        average hospital with the same patients. That is the <i>excess readmission ratio</i>: above 1 means more
                        readmissions than expected.
                    </li>
                    <li>
                        <b>Judged against its peers.</b> Hospitals are sorted into five peer groups by their share of patients on both
                        Medicare and Medicaid. A condition counts against a hospital only when its ratio is above its peer group's
                        median, and only when it had at least 25 cases.
                    </li>
                    <li>
                        <b>Weighted by money.</b> Each counted condition adds how far it is above the median, times that condition's
                        share of the hospital's base Medicare inpatient payments. A big gap on a condition the hospital rarely treats
                        costs little.
                    </li>
                    <li>
                        <b>Scaled and capped.</b> CMS multiplies the total by a neutrality modifier ({neutralityModifier?.toFixed(4)} for
                        fiscal year {fiscalYear}) so the programme takes the same total as the method it replaced, rounds it to four
                        decimals, and caps it at 3%. The cut then applies to every Medicare inpatient stay for the year.
                    </li>
                </ol>
            </div>
            <div className="wi-sum">
                <h2>The sum, with the faders' values</h2>
                <table>
                    <thead>
                        <tr><th>Condition</th><th>Above median</th><th>Share of pay</th><th>Adds</th></tr>
                    </thead>
                    <tbody>
                        {counted.length === 0 && (
                            <tr><td colSpan={4} className="wi-sum-empty">No condition is above its peer median.</td></tr>
                        )}
                        {counted.map((t) => (
                            <tr key={t.code}>
                                <td>{t.name}</td>
                                <td>{t.ratio.toFixed(3)} − {t.median.toFixed(3)} = {t.excess.toFixed(3)}</td>
                                <td>× {(t.share * 100).toFixed(2)}%</td>
                                <td>{pct(t.contribution, 3)}</td>
                            </tr>
                        ))}
                    </tbody>
                    <tfoot>
                        <tr><td colSpan={3}>Total</td><td>{pct(scenario.sum, 3)}</td></tr>
                        <tr><td colSpan={3}>× neutrality modifier {neutralityModifier?.toFixed(4)}, rounded</td><td>{pct(scenario.uncapped)}</td></tr>
                        <tr className="wi-sum-final">
                            <td colSpan={3}>{scenario.capBites ? 'Capped at 3%' : 'Under the 3% cap, so the cut is'}</td>
                            <td>{pct(Math.min(scenario.uncapped, CAP))}</td>
                        </tr>
                    </tfoot>
                </table>
            </div>
        </section>
    );
}
