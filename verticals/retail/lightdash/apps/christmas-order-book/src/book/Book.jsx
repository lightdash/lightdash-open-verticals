import { useMemo, useState } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { useBook, YEARS } from './useBook';
import { percent, shortDate, summarise, verdict, weeksToChristmas, weekStart, WEEKS, whole } from './logic';
import './book.css';

const clampWeek = (value) => (Number.isInteger(value) && value >= 1 && value <= WEEKS ? value : 8);

function Spark({ weeks }) {
    const top = Math.max(1, ...weeks.map((w) => w.units));
    return (
        <svg className="book-spark" viewBox={`0 0 ${WEEKS * 5} 18`} aria-hidden="true">
            {weeks.map((w) => {
                const h = Math.max(1, (w.units / top) * 17);
                return <rect key={w.week} x={(w.week - 1) * 5} y={18 - h} width="3.6" height={h} />;
            })}
        </svg>
    );
}

function Shelf({ products, year, selected, onPick }) {
    const [search, setSearch] = useState('');
    const shown = useMemo(() => {
        const words = search.toLowerCase().split(/\s+/).filter(Boolean);
        return products
            .filter((p) => p.totals[year].totalUnits > 0)
            .filter((p) => words.every((word) => p.name.toLowerCase().includes(word)))
            .sort((a, b) => b.totals[year].totalUnits - a.totals[year].totalUnits);
    }, [products, search, year]);
    return (
        <aside className="book-shelf" aria-label="Products">
            <h2 className="book-label">The stockroom</h2>
            <input
                className="book-search" type="search" value={search} placeholder="Search products"
                aria-label="Search products" onChange={(event) => setSearch(event.target.value)}
            />
            <ul className="book-list">
                {shown.map((product) => (
                    <li key={product.code}>
                        <button
                            type="button" className="book-item" aria-pressed={product.code === selected}
                            onClick={() => onPick(product.code)}
                        >
                            <span className="book-item-name">{product.name}</span>
                            <span className="book-item-meta">
                                <Spark weeks={product.seasons[year]} />
                                <span>{whole(product.totals[year].totalUnits)} sold</span>
                            </span>
                        </button>
                    </li>
                ))}
                {!shown.length && <li className="book-empty">No products match that search.</li>}
            </ul>
        </aside>
    );
}

function Calendar({ weeks, ghost, year, otherYear, chosen, onChoose }) {
    const top = Math.max(1, ...weeks.map((w) => w.units), ...ghost.map((w) => w.units));
    return (
        <div className="book-calendar" role="group" aria-label="Weeks before Christmas">
            {weeks.map((w) => {
                const start = weekStart(year, w.week);
                const state = w.week < chosen ? 'gone' : w.week === chosen ? 'chosen' : 'ahead';
                return (
                    <button
                        key={w.week} type="button" className="book-week" data-state={state}
                        aria-pressed={w.week === chosen}
                        aria-label={`Order in the week of ${shortDate(start)}, ${weeksToChristmas(w.week)} weeks before Christmas. ${whole(w.units)} sold that week.`}
                        onClick={() => onChoose(w.week)}
                    >
                        <span className="book-week-units">{w.units ? whole(w.units) : ''}</span>
                        <span className="book-week-bars">
                            <span className="book-bar-ghost" style={{ height: `${(ghost[w.week - 1].units / top) * 100}%` }} title={`${otherYear}: ${whole(ghost[w.week - 1].units)} sold`} />
                            <span className="book-bar" style={{ height: `${(w.units / top) * 100}%` }} />
                        </span>
                        <span className="book-week-date">{shortDate(start)}</span>
                        <span className="book-week-count">{weeksToChristmas(w.week)} wks</span>
                        {w.week === chosen && <span className="book-flag">Your order</span>}
                    </button>
                );
            })}
        </div>
    );
}

function Receipt({ product, year, chosen }) {
    const weeks = product.seasons[year];
    const s = summarise(weeks, chosen);
    const stamp = verdict(s.buyerShareBefore);
    const start = weekStart(year, chosen);
    const peak = s.peakWeek ? weekStart(year, s.peakWeek) : null;
    return (
        <section className="book-receipt" aria-live="polite">
            <div className="book-stamp" data-tone={stamp.tone}>{stamp.label}</div>
            <p className="book-receipt-lead">
                You order <strong>{product.name}</strong> in the week of <strong>{shortDate(start)} {year}</strong>,{' '}
                {weeksToChristmas(chosen)} weeks before Christmas.
            </p>
            <dl className="book-facts">
                <div>
                    <dt>Shops that got there first</dt>
                    <dd>{whole(s.buyersBefore)} <small>of {whole(s.totalBuyers)}</small></dd>
                    <p>{percent(s.buyerShareBefore)} of the customers who bought it that season had already placed their first order.</p>
                </div>
                <div>
                    <dt>Already out of the door</dt>
                    <dd>{percent(s.shareBefore)}</dd>
                    <p>{whole(s.unitsBefore)} of the season's {whole(s.totalUnits)} units had been sold before your week.</p>
                </div>
                <div>
                    <dt>Still to sell</dt>
                    <dd>{whole(s.unitsFromHere)}</dd>
                    <p>Units sold from your week to 9 December, where the records stop.</p>
                </div>
                <div>
                    <dt>Busiest week</dt>
                    <dd>{peak ? shortDate(peak) : 'None'}</dd>
                    <p>{peak ? `${weeksToChristmas(s.peakWeek)} weeks before Christmas, with ${whole(weeks[s.peakWeek - 1].units)} units sold.` : 'It did not sell in this season.'}</p>
                </div>
            </dl>
        </section>
    );
}

export function Book() {
    const { products, loading, error } = useBook();
    // The product, season and week are in the link, so an order can be shared by copying the address.
    const [savedCode, setCode] = useAppState('product', null, { scope: 'url' });
    const [savedYear, setYear] = useAppState('season', 2011, { scope: 'url' });
    const [savedWeek, setWeek] = useAppState('week', 8, { scope: 'url' });

    const year = YEARS.includes(Number(savedYear)) ? Number(savedYear) : 2011;
    const otherYear = year === 2011 ? 2010 : 2011;
    const chosen = clampWeek(Number(savedWeek));
    const sellers = products.filter((p) => p.totals[year].totalUnits > 0);
    const product = sellers.find((p) => p.code === savedCode) ?? [...sellers].sort((a, b) => b.totals[year].totalUnits - a.totals[year].totalUnits)[0];

    if (error) return <p role="alert" className="book-message">Could not load the order book: {error.message}</p>;
    if (loading && !products.length) return <p className="book-message">Opening the order book…</p>;
    if (!product) return <p className="book-message">No Christmas products were sold in this season.</p>;

    return (
        <div className="book-layout">
            <Shelf products={products} year={year} selected={product.code} onPick={setCode} />
            <main className="book-page">
                <div className="book-page-head">
                    <div>
                        <p className="book-label">Stock code {product.code}</p>
                        <h2 className="book-product">{product.name}</h2>
                    </div>
                    <div className="book-seasons" role="group" aria-label="Season">
                        {YEARS.map((y) => (
                            <button key={y} type="button" aria-pressed={y === year} onClick={() => setYear(y)}>Christmas {y}</button>
                        ))}
                    </div>
                </div>
                <p className="book-hint">
                    Each column is a week and its bar is the units sold. Pick the week you would place your order.
                    The outline shows Christmas {otherYear}.
                </p>
                <Calendar
                    weeks={product.seasons[year]} ghost={product.seasons[otherYear]} year={year} otherYear={otherYear}
                    chosen={chosen} onChoose={setWeek}
                />
                <input
                    className="book-slider" type="range" min="1" max={WEEKS} step="1" value={chosen}
                    aria-label="Week you place your order" onChange={(event) => setWeek(Number(event.target.value))}
                />
                <Receipt product={product} year={year} chosen={chosen} />
            </main>
        </div>
    );
}
