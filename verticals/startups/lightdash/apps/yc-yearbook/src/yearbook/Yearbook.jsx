import { useAppState } from '@lightdash/query-sdk';
import { ClassPhoto } from './ClassPhoto';
import { ClassStrip } from './ClassStrip';
import { CompanyCard } from './CompanyCard';
import { useClass, useClasses } from './useYearbook';
import { DEFAULT_BATCH, HIGHLIGHTS, neighbours, outcome, pickBatch, standfirst } from './logic';
import './yearbook.css';

function Stat({ value, label, tone }) {
    return (
        <div className={`yb-stat${tone ? ` yb-stat-${tone}` : ''}`}>
            <strong>{value}</strong>
            <span>{label}</span>
        </div>
    );
}

export function Yearbook() {
    const classes = useClasses();
    const [wanted, setWanted] = useAppState('batch', DEFAULT_BATCH, { scope: 'url' });
    const [selected, setSelected] = useAppState('company', null, { scope: 'url' });
    const [highlight, setHighlight] = useAppState('highlight', null, { scope: 'url' });
    const batch = pickBatch(classes.batches, typeof wanted === 'string' ? wanted : DEFAULT_BATCH);
    const batchName = batch?.name ?? (typeof wanted === 'string' ? wanted : DEFAULT_BATCH);
    const klass = useClass(batchName);
    const { previous, next } = neighbours(classes.batches, batch);
    const lit = HIGHLIGHTS.some((h) => h.key === highlight) ? highlight : null;
    const company = klass.companies.find((c) => c.name === selected) ?? null;

    const turnTo = (name) => { setWanted(name); setSelected(null); };

    if (classes.error) return <p className="yb-message">The classes did not load: {classes.error.message}</p>;

    const o = batch ? outcome(batch) : null;
    const aiPct = batch && batch.total ? Math.round((batch.ai / batch.total) * 100) : null;

    return (
        <div className="yb-page">
            <header className="yb-mast">
                <div className="yb-title">
                    <p className="yb-kicker">The Y Combinator yearbook</p>
                    <h1>Class of {batchName}</h1>
                    <p className="yb-standfirst">{batch ? standfirst(batch) : 'Opening the yearbook…'}</p>
                </div>
                <nav className="yb-turn" aria-label="Turn to another class">
                    <button type="button" disabled={!previous} onClick={() => previous && turnTo(previous.name)} aria-label="Previous class">‹</button>
                    <select value={batch?.name ?? ''} onChange={(e) => turnTo(e.target.value)} aria-label="Pick a class">
                        {[...classes.batches].reverse().map((b) => <option key={b.name} value={b.name}>{b.name}</option>)}
                    </select>
                    <button type="button" disabled={!next} onClick={() => next && turnTo(next.name)} aria-label="Next class">›</button>
                </nav>
            </header>

            <ClassStrip batches={classes.batches} current={batch} onPick={turnTo} />

            {o && (
                <div className="yb-stats">
                    <Stat value={batch.total.toLocaleString('en-US')} label="companies in the class" />
                    <Stat value={`${o.running.pct}%`} label="still running" tone="Active" />
                    <Stat value={`${o.sold.pct}%`} label="sold or listed" tone="Acquired" />
                    <Stat value={`${o.shut.pct}%`} label="shut down" tone="Inactive" />
                    <Stat value={`${aiPct}%`} label="work on AI" />
                </div>
            )}

            <div className="yb-highlights" role="group" aria-label="Highlight companies">
                <span>Highlight:</span>
                {HIGHLIGHTS.map((h) => (
                    <button key={h.key} type="button" aria-pressed={lit === h.key} className={lit === h.key ? 'is-on' : ''}
                        onClick={() => setHighlight(lit === h.key ? null : h.key)}>{h.label}</button>
                ))}
            </div>

            <div className="yb-body">
                <div className="yb-main">
                    {klass.error && <p className="yb-message">This class did not load: {klass.error.message}</p>}
                    {!klass.error && klass.loading && <p className="yb-message">Taking the class photo…</p>}
                    {!klass.error && !klass.loading && (
                        <ClassPhoto companies={klass.companies} highlight={lit} selected={company?.name ?? null} onSelect={setSelected} />
                    )}
                </div>
                <CompanyCard company={company} batch={batch} onClose={() => setSelected(null)} />
            </div>

            <footer className="yb-foot">
                Status is what Y Combinator's directory lists today. Only companies with a public page are in it, so older classes look smaller and more
                successful than they were. Form D raises are matched to companies by name and miss rounds that were never filed with the SEC.
            </footer>
        </div>
    );
}
