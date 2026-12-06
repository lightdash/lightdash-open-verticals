import { useEffect, useMemo, useState } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { useAfford } from './useAfford';
import { UkMap } from './UkMap';
import { CouncilCard } from './CouncilCard';
import {
    BANDS, DEPOSIT, HOME_TYPES, INCOME, LENDING_MULTIPLE, NO_FIGURE, budgetFor, fromLink, homeTypeOf, money, monthLabel, summarise,
} from './logic';

/** A slider whose value lives in the link, written a moment after the hand stops so dragging stays smooth. */
function useLinkedNumber(key, range) {
    const [saved, setSaved] = useAppState(key, range.initial, { scope: 'url' });
    const [value, setValue] = useState(() => fromLink(saved, range));
    useEffect(() => {
        const safe = fromLink(saved, range);
        setValue((v) => (v === safe ? v : safe));
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [saved]);
    useEffect(() => {
        if (value === fromLink(saved, range)) return undefined;
        const timer = setTimeout(() => setSaved(value), 300);
        return () => clearTimeout(timer);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [value]);
    return [value, setValue];
}

function Slider({ id, label, value, range, onChange, hint }) {
    const pct = ((value - range.min) / (range.max - range.min)) * 100;
    return (
        <div className="af-slider">
            <label htmlFor={id}>
                <span>{label}</span>
                <output htmlFor={id}>{money(value)}</output>
            </label>
            <input
                id={id}
                type="range"
                min={range.min}
                max={range.max}
                step={range.step}
                value={value}
                style={{ '--af-fill': `${pct}%` }}
                onChange={(e) => onChange(Number(e.target.value))}
            />
            {hint && <p className="af-hint">{hint}</p>}
        </div>
    );
}

export function Afford() {
    const { councils, month, rate, loading, error, lineage } = useAfford();
    const [income, setIncome] = useLinkedNumber('income', INCOME);
    const [deposit, setDeposit] = useLinkedNumber('deposit', DEPOSIT);
    const [savedType, setType] = useAppState('home', 'all', { scope: 'url' });
    const [savedCouncil, setCouncil] = useAppState('council', null, { scope: 'url' });
    const type = homeTypeOf(savedType);
    const budget = budgetFor(income, deposit);

    const summary = useMemo(() => (councils ? summarise(councils, type.key, budget) : null), [councils, type.key, budget]);
    const selected = summary && typeof savedCouncil === 'string' ? summary.byCode.get(savedCouncil) ?? null : null;

    if (error) return <p className="af-message">The data did not load: {error.message}</p>;
    if (loading || !summary) return <p className="af-message af-loading">Fetching every council's prices…</p>;

    const share = summary.priced ? summary.within / summary.priced : 0;
    return (
        <div className="af-body" {...lineage}>
            <section className="af-panel">
                <p className="af-kicker">House prices against pay, {monthLabel(month)}</p>
                <h1>Could you afford it?</h1>
                <p className="af-lede">
                    Banks will usually lend up to {LENDING_MULTIPLE} times a household's income. Set your income and deposit, pick a
                    kind of home, and the map shows every council where the average one is in reach.
                </p>

                <Slider id="af-income" label="Household income, a year" value={income} range={INCOME} onChange={setIncome} />
                <Slider id="af-deposit" label="Deposit saved" value={deposit} range={DEPOSIT} onChange={setDeposit} />

                <div className="af-types" role="group" aria-label="Kind of home">
                    {HOME_TYPES.map((t) => (
                        <button key={t.key} type="button" className={t.key === type.key ? 'is-on' : ''} aria-pressed={t.key === type.key}
                            onClick={() => setType(t.key)}>
                            {t.label}
                        </button>
                    ))}
                </div>

                <div className="af-result" aria-live="polite">
                    <p className="af-result-lead">You could buy {type.noun} in</p>
                    <p className="af-result-big">
                        <span>{summary.within}</span>
                        <span className="af-result-of">of {summary.priced} councils</span>
                    </p>
                    <div className="af-bar" aria-hidden="true"><i style={{ width: `${share * 100}%` }} /></div>
                    <p className="af-budget">
                        Your budget is <b>{money(budget)}</b>: a {money(income * LENDING_MULTIPLE)} mortgage plus your {money(deposit)} deposit.
                    </p>
                    <p className="af-fact">
                        It leaves out stamp duty, legal fees and moving costs, which come out of the same savings.
                    </p>
                    {summary.dearestInReach && (
                        <p className="af-fact">
                            Dearest place in reach: <b>{summary.dearestInReach.name}</b>, {money(summary.dearestInReach.v.price)}
                        </p>
                    )}
                    {summary.cheapestOutOfReach && (
                        <p className="af-fact">
                            Cheapest place out of reach: <b>{summary.cheapestOutOfReach.name}</b>, {money(summary.cheapestOutOfReach.v.price)}
                        </p>
                    )}
                </div>

                <p className="af-credits">
                    UK House Price Index, HM Land Registry and ONS; pay from ONS; mortgage rate from the Bank of England (all Open
                    Government Licence). Boundaries: ONS, contains OS data © Crown copyright and database right 2025, and LPS
                    Intellectual Property © Crown copyright. <span className="af-ld">Live from the Lightdash semantic layer</span>
                </p>
            </section>

            <section className="af-stage">
                <UkMap summary={summary} selected={selected?.code ?? null} onSelect={setCouncil} />
                {selected && (
                    <CouncilCard council={selected} type={type} income={income} deposit={deposit} budget={budget} rate={rate}
                        onClose={() => setCouncil(null)} />
                )}
                <div className="af-legend">
                    <p className="af-legend-title">The average price against your budget</p>
                    <ul>
                        {BANDS.map((b) => (
                            <li key={b.label}><i style={{ background: b.colour }} />{b.label}</li>
                        ))}
                        {summary.missing > 0 && <li><i style={{ background: NO_FIGURE }} />No figure for this kind of home</li>}
                    </ul>
                    <p className="af-prompt">Click a council to see what it would take to buy there.</p>
                </div>
            </section>
        </div>
    );
}
