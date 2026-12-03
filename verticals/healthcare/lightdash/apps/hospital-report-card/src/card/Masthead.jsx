import { displayName, stateName } from './logic';

const OWNER = {
    'Voluntary non-profit - Private': 'Private non-profit',
    'Voluntary non-profit - Church': 'Church non-profit',
    'Voluntary non-profit - Other': 'Non-profit',
    Proprietary: 'For-profit',
    Physician: 'Physician-owned',
};

function ownerText(ownership) {
    if (!ownership) return null;
    if (OWNER[ownership]) return OWNER[ownership];
    if (/^Government/.test(ownership)) return `${ownership.replace(/^Government - /, '')} government`;
    return ownership;
}

function typeText(type) {
    if (!type) return null;
    const text = type.replace(/Hospitals$/, 'hospital');
    return text.charAt(0) + text.slice(1).toLowerCase();
}

function countyText(county, state) {
    if (!county || state === 'AK' || /county|parish|borough|city/i.test(county)) return county && state !== 'AK' ? county : null;
    return `${county} ${state === 'LA' ? 'Parish' : 'County'}`;
}

/** The top of the sheet: what the document is, then the hospital, set like the title page of a report. */
export function Masthead({ me, detail, lineage }) {
    const facts = [
        typeText(detail?.type),
        ownerText(detail?.ownership),
        detail ? (detail.emergency ? 'Emergency department' : 'No emergency department') : null,
    ].filter(Boolean);
    const place = [detail?.city ?? me.hospital.match(/\(([^,]+),/)?.[1], countyText(detail?.county, me.state), stateName(me.state)]
        .filter(Boolean).join(', ');
    return (
        <header className="rc-mast" {...lineage}>
            <div className="rc-mast-line">
                <span>Medicare report card</span>
                <span>Readmissions fiscal year {me.fiscalYear}</span>
                <span>CMS Certification Number {me.facilityId}</span>
            </div>
            <h1>{displayName(me.hospital)}</h1>
            <p className="rc-place">{place}</p>
            {facts.length > 0 && <p className="rc-facts">{facts.join('  ·  ')}</p>}
        </header>
    );
}
