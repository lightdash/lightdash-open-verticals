import { LENDING_MULTIPLE, MORTGAGE_YEARS, incomeNeeded, money, monthLabel, monthlyRepayment, roundK } from './logic';

export function CouncilCard({ council, type, income, deposit, budget, rate, onClose }) {
    const { v, pay } = council;
    const loan = v.has ? Math.max(0, v.price - deposit) : 0;
    const monthly = rate?.pct ? monthlyRepayment(loan, rate.pct) : null;
    const needed = v.has ? incomeNeeded(v.price, deposit) : null;
    const depositNeeded = v.has ? Math.max(0, v.price - income * LENDING_MULTIPLE) : null;

    return (
        <article className={`af-card ${v.has ? (v.within ? 'is-in' : 'is-out') : ''}`}>
            <button type="button" className="af-card-close" aria-label="Close" onClick={onClose}>×</button>
            <p className="af-card-place">{council.country}</p>
            <h2>{council.name}</h2>
            {!v.has ? (
                <p className="af-card-line">The house price index has no figure for {type.noun.replace('the average ', '')}s here.</p>
            ) : (
                <>
                    <p className="af-card-price">
                        {money(v.price)} <span>{type.noun}</span>
                    </p>
                    <p className={`af-card-verdict ${v.within ? 'is-in' : 'is-out'}`}>
                        {v.within
                            ? `In reach, with ${money(roundK(budget - v.price))} to spare.`
                            : `${money(roundK(v.gap))} more than your budget.`}
                    </p>
                    <ul className="af-card-lines">
                        {!v.within && (
                            <li>
                                With your deposit you would need a household income of <b>{money(roundK(needed))}</b>, or on your income
                                a deposit of <b>{money(roundK(depositNeeded))}</b>.
                            </li>
                        )}
                        {monthly !== null && loan > 0 && (
                            <li>
                                A {money(roundK(loan))} mortgage costs about <b>{money(Math.round(monthly / 10) * 10)} a month</b> at the{' '}
                                {rate.pct.toFixed(2)}% five-year fixed rate ({monthLabel(rate.month)}), over {MORTGAGE_YEARS} years.
                            </li>
                        )}
                        {pay ? (
                            <li>
                                Half the employees who live here earn less than <b>{money(pay.value)}</b> a year ({pay.year}
                                {pay.provisional ? ', first estimate' : ''}), so this home costs{' '}
                                <b>{(v.price / pay.value).toFixed(1)} years</b> of that pay.
                            </li>
                        ) : (
                            <li>No council figure for residents' pay here.</li>
                        )}
                    </ul>
                </>
            )}
        </article>
    );
}
