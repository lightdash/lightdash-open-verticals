import { useAppState } from '@lightdash/query-sdk';
import { Loader2, RotateCcw } from 'lucide-react';
import { Pickers, useDays } from './components/Pickers';
import { Planner } from './components/Planner';
import { ErrorBoundary } from '@/lib/ErrorBoundary';
import { APPLIANCES, FRANCE } from '@/lib/plugin';

function App() {
    const [place, setPlace] = useAppState('place', FRANCE);
    const [applianceId, setApplianceId] = useAppState('appliance', 'ev_topup');
    const [dayPick, setDay] = useAppState('day', null, { url: true });
    const daysQ = useDays();

    const days = daysQ.data.map((r) => String(r.local_date));
    const latest = daysQ.data.find((r) => r.is_latest_day)?.local_date ?? days[0];
    const day = days.includes(dayPick) ? dayPick : latest;
    const appliance = APPLIANCES.find((a) => a.id === applianceId) ?? APPLIANCES[0];
    const safePlace = typeof place === 'string' && place ? place : FRANCE;

    return (
        <div className="min-h-screen bg-background text-foreground">
            <div data-screenshot-bounds className="mx-auto max-w-5xl px-5 pb-10 pt-10 sm:px-8" {...daysQ.lineage}>
                <h1 className="text-4xl font-semibold sm:text-5xl">When to plug in</h1>
                <p className="mt-2 max-w-xl text-muted-foreground">
                    Slide your appliance along the day and watch its CO2 change. The grid is cleaner at some hours than others.
                </p>
                <div className="mt-8">
                    <Pickers place={safePlace} setPlace={setPlace} day={day} setDay={setDay} days={days}
                        applianceId={appliance.id} setApplianceId={setApplianceId} />
                    <button
                        onClick={() => { setPlace(FRANCE); setApplianceId('ev_topup'); setDay(null); }}
                        className="mt-3 inline-flex items-center gap-1.5 text-xs text-muted-foreground transition hover:text-foreground"
                    >
                        <RotateCcw className="h-3.5 w-3.5" /> Reset
                    </button>
                </div>
                <div className="mt-8">
                    {daysQ.loading ? (
                        <div className="flex h-[300px] items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
                    ) : daysQ.error ? (
                        <p className="text-sm text-destructive">{daysQ.error.message}</p>
                    ) : day ? (
                        <ErrorBoundary>
                            <Planner place={safePlace} day={day} appliance={appliance} onPickDay={setDay} />
                        </ErrorBoundary>
                    ) : (
                        <p className="text-sm text-muted-foreground">No complete days yet.</p>
                    )}
                </div>
                <p className="mt-12 text-xs text-muted-foreground">Source: RTE éCO2mix, via ODRÉ. Licence Ouverte v2.0.</p>
            </div>
        </div>
    );
}

export default App;
