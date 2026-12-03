import { MEASURES, ordinal } from './logic';

function Cell({ standing }) {
    if (!standing || standing.better === null) return <td className="rc-peer rc-quiet">Not enough to compare</td>;
    const pct = Math.round(standing.better * 100);
    const tone = pct >= 67 ? 'rc-good' : pct < 34 ? 'rc-bad' : '';
    return (
        <td className="rc-peer">
            <span className={`rc-peer-pct ${tone}`}>Better than {pct}%</span>
            <span className="rc-meter" aria-hidden="true">
                <span className="rc-meter-mid" />
                <span className={`rc-meter-dot ${tone}-bg`} style={{ left: `${pct}%` }} />
            </span>
            <span className="rc-peer-rank">{ordinal(standing.rank)} of {standing.n.toLocaleString('en-US')}</span>
        </td>
    );
}

/** The hospital against four sets of peers, on the four things Medicare grades it on. */
export function Peers({ me, sets, lineage }) {
    return (
        <div className="rc-peers" {...lineage}>
            <table>
                <thead>
                    <tr>
                        <th />
                        <th className="rc-num">This hospital</th>
                        {sets.map((s) => <th key={s.key} title={s.label}>{s.short}<small>{s.members.length.toLocaleString('en-US')} hospitals</small></th>)}
                    </tr>
                </thead>
                <tbody>
                    {MEASURES.map((m) => (
                        <tr key={m.key}>
                            <th scope="row">{m.label}<small>{m.higherIsBetter ? 'Higher is better' : 'Lower is better'}</small></th>
                            <td className="rc-num rc-own">{me[m.key] === null ? 'n/a' : m.format(me[m.key])}</td>
                            {sets.map((s) => <Cell key={s.key} standing={s.standings[m.key]} />)}
                        </tr>
                    ))}
                </tbody>
            </table>
            <p className="rc-caption">
                {sets.slice(1).map((s) => s.label).join('. ')}. CMS's peer groups sort hospitals into fifths by their share of
                patients on both Medicare and Medicaid, and judge readmissions within each. Size is Medicare inpatient stays. Ties count
                half, so a hospital level with everyone is better than 50%.
            </p>
        </div>
    );
}
