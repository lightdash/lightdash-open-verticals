import { useCallback, useState } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { useDays } from './grid/useDayData';
import { useRegionShapes } from './grid/useRegionShapes';
import { DayShelf } from './grid/DayShelf';
import { Replay } from './grid/Replay';
import { ATTRIBUTION, COVERAGE_NOTES, DAY_LIMIT, REGIONS } from './grid/constants';
import { dayInWords, isoDay } from './grid/format';
import './grid/replay.css';

function App() {
    const days = useDays();
    const { features, simplified } = useRegionShapes();
    // The day, half hour and region are in the link, so a moment can be shared by copying the address.
    const [savedDay, setDay] = useAppState('day', null, { url: true });
    const [savedSlot, setSlot] = useAppState('slot', null, { url: true });
    const [savedRegion, setRegion] = useAppState('region', null, { url: true });
    const [jumps, setJumps] = useState(0);

    // Values from the link are checked before use.
    const day = isoDay(savedDay) && (!days.known.size || days.known.has(isoDay(savedDay))) ? isoDay(savedDay) : null;
    const region = REGIONS[savedRegion] ? String(savedRegion) : null;
    const slot = Number.isInteger(savedSlot) && savedSlot >= 0 && savedSlot < 50 ? savedSlot : null;

    const pickDay = useCallback((next) => { setSlot(null); setDay(next); setJumps((n) => n + 1); }, [setDay, setSlot]);
    const jump = useCallback((moment) => {
        setDay(moment.day);
        setSlot(moment.slot);
        setRegion(moment.region ?? null);
        setJumps((n) => n + 1);
    }, [setDay, setSlot, setRegion]);

    return (
        <div className="grid-night min-h-screen">
            <div className="mx-auto max-w-[1500px] space-y-4 px-5 py-5">
                <header className="flex flex-wrap items-end justify-between gap-4">
                    <div>
                        <h1 className="text-3xl font-semibold tracking-tight">France grid replay</h1>
                        <p className="text-sm text-[#9ba6c2]">Pick a day, press play, and watch the power move.</p>
                    </div>
                    <DayShelf days={days} day={day ?? days.latest} onPick={pickDay} />
                </header>
                {days.error && <p role="alert" className="grid-panel text-sm text-[#f2664b]">Could not load the list of days: {days.error.message}</p>}
                <ErrorBoundary>
                    <Replay
                        key={`${day ?? 'latest'}:${jumps}`} day={day} startSlot={slot} region={region}
                        onRegion={setRegion} onSlot={setSlot} onJump={jump} shapes={features} simplified={simplified}
                    />
                </ErrorBoundary>
                <footer className="space-y-1 pb-2 text-xs text-[#6f7a99]">
                    {days.earliest && (
                        <p>
                            Every day in France from {dayInWords(days.earliest, { weekday: false })} to {dayInWords(days.latest, { weekday: false })}, in French time.
                            {days.truncated && ` Only the newest ${DAY_LIMIT.toLocaleString('en-GB')} days can be picked.`}
                        </p>
                    )}
                    <p>{COVERAGE_NOTES.join(' ')}</p>
                    <p>{ATTRIBUTION}</p>
                </footer>
            </div>
        </div>
    );
}

export default App;
