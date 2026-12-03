const LO = 0.7;
const HI = 1.3;
const at = (v) => `${((Math.min(HI, Math.max(LO, v)) - LO) / (HI - LO)) * 100}%`;

/** A ruler from 0.7 to 1.3: the tick is the peer group's median, the dot is the hospital. */
function RatioRule({ ratio, median, penalised }) {
    if (ratio === null || median === null) return <span className="rc-rule rc-rule-empty" />;
    const left = Math.min(ratio, median);
    const right = Math.max(ratio, median);
    return (
        <span className="rc-rule" role="img" aria-label={`Ratio ${ratio.toFixed(3)} against a peer median of ${median.toFixed(3)}`}>
            <span className="rc-rule-one" style={{ left: at(1) }} />
            <span className={`rc-rule-gap${penalised ? ' rc-bad-bg' : ' rc-good-bg'}`} style={{ left: at(left), width: `calc(${at(right)} - ${at(left)})` }} />
            <span className="rc-rule-median" style={{ left: at(median) }} />
            <span className={`rc-rule-dot${penalised ? ' rc-bad-bg' : ' rc-good-bg'}`} style={{ left: at(ratio) }} />
        </span>
    );
}

export function ConditionsTable({ conditions, lineage }) {
    return (
        <div className="rc-conditions" {...lineage}>
            <table>
                <thead>
                    <tr>
                        <th>Condition</th>
                        <th className="rc-num">Cases</th>
                        <th className="rc-num">Ratio</th>
                        <th className="rc-rule-head">Against its peers</th>
                        <th>Verdict</th>
                    </tr>
                </thead>
                <tbody>
                    {conditions.map((c) => (
                        <tr key={c.code}>
                            <td>{c.name}</td>
                            <td className="rc-num">{c.cases === null ? '–' : c.cases.toLocaleString('en-US')}</td>
                            <td className="rc-num">{c.ratio === null ? '–' : c.ratio.toFixed(3)}</td>
                            <td><RatioRule ratio={c.measured ? c.ratio : null} median={c.median} penalised={c.penalised} /></td>
                            <td className={c.penalised ? 'rc-bad' : c.measured ? 'rc-good' : 'rc-quiet'}>{c.verdict}</td>
                        </tr>
                    ))}
                </tbody>
            </table>
            <p className="rc-caption">
                The ratio is the hospital's readmissions within 30 days over the number expected for its patients. On each line,
                drawn from 0.7 to 1.3, the tick is the median of its peer group and the dot is the hospital: a dot right of the tick
                costs it money. CMS judges a condition only with at least 25 cases.
            </p>
        </div>
    );
}

const W = 420;
const H = 190;
const PAD = { top: 14, right: 10, bottom: 26, left: 34 };

/** The penalty each fiscal year since 2019 as bars, with the state and national averages as marks across them. */
export function PenaltyHistory({ history, stateCode, lineage }) {
    if (!history.length) return <p className="rc-quiet" {...lineage}>No penalty history.</p>;
    const max = Math.max(1, ...history.flatMap((h) => [h.penalty ?? 0, h.state ?? 0, h.national ?? 0]));
    const top = Math.ceil(max * 2) / 2;
    const band = (W - PAD.left - PAD.right) / history.length;
    const y = (v) => PAD.top + (1 - v / top) * (H - PAD.top - PAD.bottom);
    const grid = [];
    for (let v = 0; v <= top + 1e-9; v += top > 2 ? 1 : 0.5) grid.push(v);
    return (
        <figure className="rc-history" {...lineage}>
            <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Readmissions penalty each fiscal year since 2019, with the state and national averages">
                {grid.map((v) => (
                    <g key={v}>
                        <line x1={PAD.left} x2={W - PAD.right} y1={y(v)} y2={y(v)} className="rc-grid" />
                        <text x={PAD.left - 6} y={y(v) + 3.5} className="rc-axis" textAnchor="end">{v.toFixed(v % 1 ? 1 : 0)}%</text>
                    </g>
                ))}
                {history.map((h, i) => {
                    const x = PAD.left + i * band;
                    return (
                        <g key={h.year}>
                            {h.penalty !== null && (
                                <rect x={x + band * 0.2} width={band * 0.6} y={y(h.penalty)} height={Math.max(0, y(0) - y(h.penalty))} className="rc-bar" />
                            )}
                            {h.state !== null && <line x1={x + band * 0.08} x2={x + band * 0.92} y1={y(h.state)} y2={y(h.state)} className="rc-avg-state" />}
                            {h.national !== null && <circle cx={x + band / 2} cy={y(h.national)} r={2.6} className="rc-avg-national" />}
                            <text x={x + band / 2} y={H - 8} className="rc-axis" textAnchor="middle">{`'${String(h.year).slice(2)}`}</text>
                        </g>
                    );
                })}
            </svg>
            {(() => {
                const last = history[history.length - 1];
                if (!last || last.penalty === null) return null;
                return (
                    <p className="rc-history-note">
                        Fiscal year {last.year}: {last.penalty.toFixed(2)}%, against an average of {last.state?.toFixed(2)}% in {stateCode} and{' '}
                        {last.national?.toFixed(2)}% nationally.
                    </p>
                );
            })()}
            <figcaption className="rc-legend">
                <span><i className="rc-key rc-key-bar" />This hospital</span>
                <span><i className="rc-key rc-key-state" />Average in {stateCode}</span>
                <span><i className="rc-key rc-key-national" />National average</span>
            </figcaption>
        </figure>
    );
}
