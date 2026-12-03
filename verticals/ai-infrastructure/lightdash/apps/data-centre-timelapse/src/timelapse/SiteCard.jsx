import { chips, cleanStatus, historyOf, money, power, quarterLabel } from './logic';

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const longDate = (iso) => (iso ? `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}` : '');

/** One site's story: who owns and uses it, what it draws in the chosen quarter, and Epoch's note from that date. */
export function SiteCard({ site, quarters, index, today, onClose }) {
    const at = site.byQuarter.get(quarters[index]);
    const history = historyOf(site, quarters);
    const max = Math.max(...history.map((v) => v ?? 0), 1);
    const w = 100 / (quarters.length - 1 || 1);
    const pts = history.map((v, i) => (v === null ? null : `${(i * w).toFixed(2)},${(100 - (v / max) * 92).toFixed(2)}`));
    const built = pts.slice(0, today + 1).filter(Boolean).join(' ');
    const planned = pts.slice(today).filter(Boolean).join(' ');
    const note = cleanStatus(at?.status);
    return (
        <aside className="tl-card" aria-label={`${site.name}, details`}>
            <button type="button" className="tl-card-close" onClick={onClose} aria-label="Close">×</button>
            <p className="tl-card-kicker">{site.country}{site.address ? ` · ${site.address}` : ''}</p>
            <h2>{site.name}</h2>
            <p className="tl-card-who">
                Owned by <strong>{site.owner}</strong>
                {site.users ? <>, used by <strong>{site.users}</strong></> : null}
            </p>
            {at ? (
                <>
                    <dl className="tl-card-stats">
                        <div><dt>Power</dt><dd>{at.power > 0 ? power(at.power) : 'None yet'}</dd></div>
                        <div><dt>Computing</dt><dd>{chips(at.h100)}<small> H100s</small></dd></div>
                        <div><dt>Cost so far</dt><dd>{money(at.cost)}</dd></div>
                    </dl>
                    <p className="tl-card-when">{at.plan ? 'Planned for' : 'As at the end of'} {quarterLabel(quarters[index])}</p>
                </>
            ) : (
                <p className="tl-card-when">Epoch AI has no observation of this site by {quarterLabel(quarters[index])}.</p>
            )}
            <svg className="tl-card-spark" viewBox="0 0 100 100" preserveAspectRatio="none" aria-label="Power each quarter">
                <polyline points={built} className="is-built" />
                <polyline points={planned} className="is-planned" />
                <line x1={index * w} x2={index * w} y1="0" y2="100" className="is-now" />
            </svg>
            <p className="tl-card-axis"><span>{quarterLabel(quarters[0])}</span><span>Power each quarter, peak {power(max)}</span><span>{quarterLabel(quarters[quarters.length - 1])}</span></p>
            {note && (
                <blockquote className="tl-card-note">
                    <p>{note}</p>
                    <cite>Epoch AI{at?.asOf ? `, ${at.plan ? 'plan for' : 'seen'} ${longDate(at.asOf)}` : ''}</cite>
                </blockquote>
            )}
            {site.locatedBy === 'town' && <p className="tl-card-fine">Placed at its town: the address was missing or did not match.</p>}
        </aside>
    );
}
