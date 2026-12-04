import { money, people, place, statusLabel } from './logic';

/** The selected company's entry in the yearbook. */
export function CompanyCard({ company, batch, onClose }) {
    if (!company) {
        return (
            <aside className="yb-entry yb-entry-hint">
                <p className="yb-kicker">How to read the page</p>
                <p>Each card is one company in the class. The bigger cards are the biggest teams today.</p>
                <ul className="yb-legend">
                    <li><i className="yb-swatch yb-Public" /> Listed on a stock market</li>
                    <li><i className="yb-swatch yb-Acquired" /> Acquired</li>
                    <li><i className="yb-swatch yb-Active" /> Still running</li>
                    <li><i className="yb-swatch yb-Inactive" /> Shut down</li>
                </ul>
                <p className="yb-quiet">Pick any company for its entry. Pick a column in the chart above, or use the arrows, to turn to another class.</p>
            </aside>
        );
    }
    return (
        <aside className={`yb-entry yb-entry-${company.status}`} aria-live="polite">
            <div className="yb-entry-head">
                <p className="yb-kicker">{batch?.name}</p>
                <button type="button" className="yb-close" onClick={onClose} aria-label="Close the entry">×</button>
            </div>
            <h2>{company.name}</h2>
            {company.oneLiner && <p className="yb-oneliner">{company.oneLiner}</p>}
            <dl>
                <dt>Today</dt><dd><i className={`yb-swatch yb-${company.status}`} /> {statusLabel(company.status)}</dd>
                <dt>Team</dt><dd>{people(company.teamSize)}</dd>
                {company.location && <><dt>Based in</dt><dd>{place(company.location)}</dd></>}
                {company.industry && <><dt>Industry</dt><dd>{company.subindustry && company.subindustry !== company.industry ? `${company.industry}: ${company.subindustry}` : company.industry}</dd></>}
                <dt>Hacker News</dt><dd>{company.launchedOnHn ? 'Launched with a Launch HN post' : 'No Launch HN post found'}</dd>
                <dt>Form D</dt><dd>{company.formDRaised != null ? `${money(company.formDRaised)} raised on filings with the SEC` : 'No raise filed with the SEC found'}</dd>
            </dl>
            {(company.isTop || company.isAi) && (
                <p className="yb-badges">
                    {company.isTop && <span>★ On YC's list of top companies</span>}
                    {company.isAi && <span>Works on AI</span>}
                </p>
            )}
            {company.tags.length > 0 && <p className="yb-tags">{company.tags.slice(0, 6).map((t) => <span key={t}>{t}</span>)}</p>}
        </aside>
    );
}
