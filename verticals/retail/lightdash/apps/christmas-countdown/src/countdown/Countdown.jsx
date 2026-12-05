import { useMemo } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { useCountdown } from './useCountdown';
import { FIRST_DAY, LAST_DAY, clampDay, countdownWords, currentSeason, dataNote, dateFor, dayName, newestDate, peakOf, times, todayIso } from './logic';
import './countdown.css';

const W = 900, H = 380, PAD = { top: 24, right: 20, bottom: 34, left: 46 };
const x = (days) => PAD.left + ((FIRST_DAY - days) / (FIRST_DAY - LAST_DAY)) * (W - PAD.left - PAD.right);
const TICKS = [54, 47, 40, 33, 26, 19, 12, 0, -7];

function colourOf(season, latest) {
    if (season === latest) return 'var(--red)';
    if (season === latest - 1) return 'var(--gold)';
    return 'var(--snow)';
}

function Chart({ series, day, latest, onDay }) {
    const values = series.seasons.flatMap((s) => [...s.byDay.values()].map((p) => p.value)).filter((v) => v !== null);
    const lo = Math.min(0.8, ...values), hi = Math.max(1.2, ...values);
    const y = (v) => PAD.top + (1 - (v - lo) / (hi - lo)) * (H - PAD.top - PAD.bottom);
    const gridLines = [];
    for (let v = Math.ceil(lo * 10) / 10; v <= hi; v += 0.1) gridLines.push(Math.round(v * 10) / 10);
    return (
        <svg className="cd-chart" viewBox={`0 0 ${W} ${H}`} role="img"
            aria-label={`${series.name}: spending against a normal October day, one line per Christmas since ${series.seasons[0].season}`}>
            {gridLines.map((v) => (
                <g key={v}>
                    <line x1={PAD.left} x2={W - PAD.right} y1={y(v)} y2={y(v)} className={v === 1 ? 'cd-grid cd-grid-one' : 'cd-grid'} />
                    <text x={PAD.left - 8} y={y(v) + 4} className="cd-axis" textAnchor="end">{v.toFixed(1)}×</text>
                </g>
            ))}
            {TICKS.map((d) => (
                <text key={d} x={x(d)} y={H - 10} className="cd-axis" textAnchor="middle">
                    {d === 0 ? 'Christmas' : dayName(dateFor(2025, d)).slice(4)}
                </text>
            ))}
            <line x1={x(0)} x2={x(0)} y1={PAD.top} y2={H - PAD.bottom} className="cd-christmas" />
            {series.seasons.map((s) => {
                const points = [...s.byDay.values()].filter((p) => p.value !== null).sort((a, b) => b.days - a.days);
                const path = points.map((p, i) => `${i ? 'L' : 'M'}${x(p.days).toFixed(1)},${y(p.value).toFixed(1)}`).join('');
                const bf = points.find((p) => p.date === s.blackFriday);
                const isLatest = s.season === latest;
                return (
                    <g key={s.season} className={isLatest ? 'cd-line cd-line-latest' : 'cd-line'} style={{ '--line': colourOf(s.season, latest), '--fade': s.season >= latest - 1 ? 1 : 0.22 + (s.season - (latest - 6)) * 0.08 }}>
                        <path d={path} />
                        {bf && <circle cx={x(bf.days)} cy={y(bf.value)} r={isLatest ? 4.5 : 3} />}
                    </g>
                );
            })}
            <line x1={x(day)} x2={x(day)} y1={PAD.top - 10} y2={H - PAD.bottom} className="cd-scrub" />
            <rect x={PAD.left} y={PAD.top} width={W - PAD.left - PAD.right} height={H - PAD.top - PAD.bottom} fill="transparent"
                onClick={(event) => {
                    const box = event.currentTarget.ownerSVGElement.getBoundingClientRect();
                    const px = ((event.clientX - box.left) / box.width) * W;
                    const days = Math.round(FIRST_DAY - ((px - PAD.left) / (W - PAD.left - PAD.right)) * (FIRST_DAY - LAST_DAY));
                    onDay(Math.max(LAST_DAY, Math.min(FIRST_DAY, days)));
                }} />
        </svg>
    );
}

function Receipt({ series, day, latest }) {
    const rows = [...series.seasons].reverse().map((s) => {
        const point = s.byDay.get(day);
        const peak = peakOf(s);
        return { season: s.season, date: dateFor(s.season, day), value: point?.value ?? null, peak, complete: s.complete, notYet: !point && s.season === latest };
    });
    const top = Math.max(...rows.map((r) => r.value ?? 0), ...rows.map((r) => r.peak?.value ?? 0));
    const complete = rows.filter((r) => r.complete && r.peak);
    const bfWins = complete.filter((r) => r.peak.week === 'Black Friday week').length;
    return (
        <section className="cd-receipt" aria-label="This day in each year">
            <p className="cd-lead">
                <strong>{dayName(dateFor(latest, day))}, {countdownWords(day)}.</strong>{' '}
                {complete.length > 0 && (bfWins === 0
                    ? `${series.name}: the run-up peaked in the week before Christmas every year.`
                    : `${series.name}: Black Friday week was the peak in ${bfWins} of the last ${complete.length} Christmases.`)}
            </p>
            <table className="cd-table">
                <thead>
                    <tr><th scope="col">Christmas</th><th scope="col">This day</th><th scope="col">Against October</th><th scope="col" className="cd-bar-col">This day <span className="cd-key">| the peak</span></th><th scope="col">The run-up peaked</th></tr>
                </thead>
                <tbody>
                    {rows.map((r) => (
                        <tr key={r.season} data-latest={r.season === latest || undefined}>
                            <th scope="row">{r.season}</th>
                            <td>{dayName(r.date)}</td>
                            <td className="cd-num">{r.notYet ? 'not yet' : times(r.value)}</td>
                            <td className="cd-bar-col">
                                <span className="cd-track">
                                    <span className="cd-bar" style={{ width: `${r.value ? (r.value / top) * 100 : 0}%` }} />
                                    {r.peak && r.complete && <span className="cd-peak-mark" style={{ left: `${(r.peak.value / top) * 100}%` }} title="The season's peak" />}
                                </span>
                            </td>
                            <td>{!r.complete ? (r.season === latest ? 'still to come' : 'no data to Christmas') : r.peak ? <>{dayName(r.peak.date)} at {times(r.peak.value)} <span className="cd-tag" data-week={r.peak.week}>{r.peak.week}</span></> : '–'}</td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </section>
    );
}

export function Countdown() {
    const { series, loading, error } = useCountdown();
    const [savedName, setName] = useAppState('spending', 'Shopping', { scope: 'url' });
    // "This Christmas" comes from today's date, not from the newest season in the data, so a year with no rows
    // yet is never drawn as last year's line relabelled.
    const latest = currentSeason(todayIso());
    const newest = useMemo(() => newestDate(series), [series]);
    const chosen = series.find((s) => s.name === savedName) ?? series.find((s) => s.name === 'Shopping') ?? series[0];
    const hasLatest = Boolean(chosen?.seasons.some((s) => s.season === latest));
    const newestDay = chosen?.seasons.find((s) => s.season === latest)?.lastDay ?? 24;
    const [savedDay, setDay] = useAppState('day', null, { scope: 'url' });
    const day = clampDay(savedDay, newestDay);

    if (error) return <p role="alert" className="cd-message">Could not load the spending data: {error.message}</p>;
    if (loading && !series.length) return <p className="cd-message">Counting down…</p>;
    if (!chosen) return <p className="cd-message">No spending data has been loaded yet.</p>;

    const groups = [['What people spend on', series.filter((s) => s.group === 'category')], ['Who is spending', series.filter((s) => s.group === 'age')]];
    return (
        <div className="cd-layout">
            <nav className="cd-picker" aria-label="Spending">
                {groups.map(([title, list]) => (
                    <div key={title}>
                        <h2 className="cd-label">{title}</h2>
                        <ul>
                            {list.map((s) => (
                                <li key={s.name}>
                                    <button type="button" aria-pressed={s.name === chosen.name} onClick={() => setName(s.name)}>{s.name}</button>
                                </li>
                            ))}
                        </ul>
                    </div>
                ))}
            </nav>
            <main className="cd-main">
                <div className="cd-head">
                    <h2 className="cd-series">{chosen.name}</h2>
                    <p className="cd-legend">
                        <span style={{ '--line': 'var(--red)' }}>{hasLatest ? latest : `${latest}, no data yet`}</span>
                        <span style={{ '--line': 'var(--gold)' }}>{latest - 1}</span>
                        <span style={{ '--line': 'var(--snow)' }}>earlier years</span>
                        <span className="cd-legend-dot">Black Friday</span>
                    </p>
                </div>
                <p className="cd-data-note">{dataNote(newest, latest, hasLatest)}</p>
                <p className="cd-hint">Each line is one Christmas, lined up on the days before it. 1.0× is a normal day in that year's October. Drag the slider or click the chart to pick a day.</p>
                <Chart series={chosen} day={day} latest={latest} onDay={setDay} />
                <input className="cd-slider" type="range" min={-FIRST_DAY} max={-LAST_DAY} step={1} value={-day}
                    aria-label="Day of the run-up" aria-valuetext={`${dayName(dateFor(latest, day))}, ${countdownWords(day)}`}
                    onChange={(event) => setDay(-Number(event.target.value))} />
                <Receipt series={chosen} day={day} latest={latest} />
            </main>
        </div>
    );
}
