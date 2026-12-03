import { num } from './logic';

const QUARTERS = { 1: 'lowest quarter', 2: 'second-lowest quarter', 3: 'second-highest quarter', 4: 'highest quarter' };

function Stars({ value }) {
    if (value === null) return <span className="rc-stars rc-stars-none">Not rated</span>;
    return (
        <span className="rc-stars" aria-label={`${value} of 5 stars`}>
            {[1, 2, 3, 4, 5].map((i) => <span key={i} className={i <= value ? 'rc-star-on' : 'rc-star-off'}>★</span>)}
        </span>
    );
}

/** The four marks on the card, one per thing Medicare grades the hospital on, ruled like a school report. */
export function Marks({ me, hacRow, vbpRow, hacYear, vbpYear, detail, lineage }) {
    const hacScore = num(hacRow?.total_hac_score);
    const hacCut = hacRow ? (hacRow.is_penalised === null || hacRow.is_penalised === undefined ? null : hacRow.is_penalised === true || hacRow.is_penalised === 'true') : null;
    const tps = num(vbpRow?.total_performance_score);
    const quarter = QUARTERS[String(vbpRow?.score_quarter ?? '').slice(0, 1)] ?? null;
    const penaltyTone = me.penalty === null ? '' : me.penalty === 0 ? 'rc-good' : me.penalty >= 1 ? 'rc-bad' : 'rc-warn';
    return (
        <section className="rc-marks" aria-label="Marks" {...lineage}>
            <div className="rc-mark">
                <h3>Overall star rating <small>Care Compare today</small></h3>
                <p className="rc-mark-value"><Stars value={me.stars} /></p>
                <p className="rc-mark-note">
                    {me.stars === null ? 'CMS had too few measures to rate it.' : "Medicare's one-to-five summary of the hospital's quality measures on Care Compare today."}
                </p>
            </div>
            <div className="rc-mark">
                <h3>Readmissions penalty <small>Fiscal year {me.fiscalYear}</small></h3>
                <p className={`rc-mark-value ${penaltyTone}`}>{me.penalty === null ? 'n/a' : `${me.penalty.toFixed(2)}%`}</p>
                <p className="rc-mark-note">
                    {me.penalty === 0 ? 'No cut: no condition above its peers.' : `Cut from base Medicare payments, out of a possible 3%. Penalised on ${me.conditionsPenalised} of 6 conditions.`}
                    {detail?.yearsInProgramme ? ` Penalised in ${detail.yearsPenalised} of ${detail.yearsInProgramme} years since 2019.` : ''}
                </p>
            </div>
            <div className="rc-mark">
                <h3>Hospital-acquired conditions <small>Fiscal year {hacYear ?? ''}</small></h3>
                <p className={`rc-mark-value ${hacCut === true ? 'rc-bad' : hacCut === false ? 'rc-good' : ''}`}>
                    {hacCut === null ? 'Not scored' : hacCut ? '1% cut' : 'No cut'}
                </p>
                <p className="rc-mark-note">
                    {hacScore === null
                        ? 'CMS could not score it on infections and injuries caught in hospital.'
                        : `Score ${hacScore.toFixed(2)}, where 0 is average and higher is worse. The worst quarter of hospitals lose 1%.`}
                </p>
            </div>
            <div className="rc-mark">
                <h3>Value-based purchasing <small>Fiscal year {vbpYear ?? ''}</small></h3>
                <p className="rc-mark-value">{tps === null ? 'Not scored' : <>{tps.toFixed(1)}<small> / 100</small></>}</p>
                <p className="rc-mark-note">
                    {tps === null
                        ? 'Too few measures for a Total Performance Score.'
                        : `Total Performance Score, in the ${quarter ?? 'n/a'} of hospitals. It decides how much of a 2% holdback Medicare pays back.`}
                </p>
            </div>
        </section>
    );
}
