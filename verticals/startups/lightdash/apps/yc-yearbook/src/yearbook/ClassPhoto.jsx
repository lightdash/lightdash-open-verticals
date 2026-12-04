import { groupByStatus, matches, people, tileSize } from './logic';

/** The class, one card per company, grouped by what became of it. Bigger cards are bigger teams. */
export function ClassPhoto({ companies, highlight, selected, onSelect }) {
    const groups = groupByStatus(companies);
    return (
        <div className="yb-photo">
            {groups.map((g) => {
                const lit = highlight ? g.companies.filter((c) => matches(c, highlight)).length : null;
                return (
                    <section key={g.key} className="yb-group">
                        <h3>
                            <i className={`yb-swatch yb-${g.key}`} />
                            {g.label}
                            <span>{g.companies.length.toLocaleString('en-US')}{lit != null ? `, ${lit} highlighted` : ''}</span>
                        </h3>
                        <ul className="yb-tiles">
                            {g.companies.map((c) => {
                                const dim = highlight && !matches(c, highlight);
                                const isSelected = selected === c.name;
                                return (
                                    <li key={c.id} className={`yb-tile yb-${c.status} yb-size-${tileSize(c.teamSize)}${dim ? ' is-dim' : ''}${isSelected ? ' is-selected' : ''}`}>
                                        <button type="button" onClick={() => onSelect(isSelected ? null : c.name)} aria-pressed={isSelected}
                                            title={`${c.name}: ${c.oneLiner}`}>
                                            <span className="yb-name">{c.name}</span>
                                            <span className="yb-meta">
                                                {c.teamSize != null ? people(c.teamSize) : ''}
                                                {c.isTop && <b className="yb-star" aria-label="YC top company">★</b>}
                                            </span>
                                        </button>
                                    </li>
                                );
                            })}
                        </ul>
                    </section>
                );
            })}
        </div>
    );
}
