import { dayInWords, shortDay } from './format';

// The days worth watching, as chips, plus a date box for any other day.
export function DayShelf({ days, day, onPick }) {
    return (
        <div className="flex flex-wrap items-center gap-2" {...days.lineage}>
            {days.loading && <span className="text-xs text-[#9ba6c2]">Finding days worth watching…</span>}
            {days.picks.map((pick) => (
                <button
                    key={pick.label}
                    type="button"
                    title={`${pick.why}: ${dayInWords(pick.day)}`}
                    onClick={() => onPick(pick.day)}
                    className={`grid-chip ${pick.day === day ? 'grid-chip-on' : ''}`}
                >
                    <span>{pick.label}</span>
                    <span className="grid-chip-date">{shortDay(pick.day)}</span>
                </button>
            ))}
            {days.latest && (
                <label className="grid-chip gap-2">
                    <span>Any day</span>
                    <input
                        type="date"
                        value={day ?? ''}
                        min={days.earliest}
                        max={days.latest}
                        onChange={(event) => { if (days.known.has(event.target.value)) onPick(event.target.value); }}
                        className="bg-transparent text-[#f1f4fb] text-xs outline-none [color-scheme:dark]"
                    />
                </label>
            )}
        </div>
    );
}
