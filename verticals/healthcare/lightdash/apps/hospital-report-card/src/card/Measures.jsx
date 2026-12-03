import { scoreText } from './logic';

function List({ title, rows, tone }) {
    return (
        <div className="rc-measure-list">
            <h3>{title}</h3>
            {rows.length === 0 ? <p className="rc-quiet">Not enough measures.</p> : (
                <ol>
                    {rows.map((r) => (
                        <li key={r.id}>
                            <span className="rc-measure-name">{r.measure}<small>{r.group} · {scoreText(r.score, r.unit)}</small></span>
                            <span className={`rc-measure-pct ${tone}`}>{Math.round(r.better)}%</span>
                        </li>
                    ))}
                </ol>
            )}
        </div>
    );
}

/** Its strongest and weakest Care Compare measures, by the share of measured hospitals it does better than. */
export function Measures({ measures, lineage }) {
    return (
        <div className="rc-measures" {...lineage}>
            <List title="Where it does best" rows={measures.best} tone="rc-good" />
            <List title="Where it does worst" rows={measures.worst} tone="rc-bad" />
            <p className="rc-caption">
                The figure is the share of hospitals measured that this one does better than, out of the {measures.measured} of 34
                Care Compare measures it has a score on: deaths, readmissions, safety, the emergency department, timely care, the
                patient survey and spending.
            </p>
        </div>
    );
}
