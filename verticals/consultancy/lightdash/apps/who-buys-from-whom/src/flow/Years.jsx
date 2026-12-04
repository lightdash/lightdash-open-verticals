import { INDUSTRIES, money } from './logic';

/** Play button and one stacked bar per federal year, coloured by industry. Click a bar to pick its year. */
export function Years({ years, index, playing, onPick, onToggle }) {
    const max = Math.max(...years.map((y) => y.total), 1);
    const onKey = (e) => {
        if (e.key === 'ArrowLeft') { e.preventDefault(); onPick(Math.max(0, index - 1)); }
        if (e.key === 'ArrowRight') { e.preventDefault(); onPick(Math.min(years.length - 1, index + 1)); }
    };
    return (
        <div className="wb-years">
            <button type="button" className="wb-play" onClick={onToggle} aria-label={playing ? 'Pause' : 'Play every year'}>
                {playing ? (
                    <svg viewBox="0 0 20 20" aria-hidden="true"><rect x="5" y="4" width="3.5" height="12" rx="1" /><rect x="11.5" y="4" width="3.5" height="12" rx="1" /></svg>
                ) : (
                    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M6 3.8v12.4a.8.8 0 0 0 1.2.7l10-6.2a.8.8 0 0 0 0-1.4l-10-6.2A.8.8 0 0 0 6 3.8Z" /></svg>
                )}
                <span>{playing ? 'Pause' : 'Play'}</span>
            </button>
            <div className="wb-bars" role="slider" tabIndex={0} aria-label="Federal year" aria-valuemin={years[0]?.year}
                aria-valuemax={years[years.length - 1]?.year} aria-valuenow={years[index]?.year} onKeyDown={onKey}>
                {years.map((y, i) => (
                    <button type="button" key={y.year} tabIndex={-1} className={`wb-bar ${i === index ? 'is-on' : ''}`}
                        onClick={() => onPick(i)} title={`Fiscal ${y.year}: ${money(y.total)}`}>
                        <span className="wb-bar-stack" style={{ height: `${(100 * y.total) / max}%` }}>
                            {INDUSTRIES.map((ind) => (
                                <span key={ind.naics} style={{ flexGrow: y.byIndustry[ind.naics] ?? 0, background: ind.colour }} />
                            ))}
                        </span>
                        <span className="wb-bar-year">{i === index || i % 3 === 0 || i === years.length - 1 ? `'${String(y.year).slice(2)}` : ''}</span>
                    </button>
                ))}
            </div>
            <ul className="wb-key" aria-label="Industries">
                {INDUSTRIES.map((ind) => (
                    <li key={ind.naics}><span style={{ background: ind.colour }} />{ind.name}</li>
                ))}
            </ul>
        </div>
    );
}
