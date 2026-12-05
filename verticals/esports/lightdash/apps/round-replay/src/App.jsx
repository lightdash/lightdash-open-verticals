import { useMemo } from 'react';
import { useAppState, useLightdash } from '@lightdash/query-sdk';
import { matchesQuery, outlineQuery, roundsQuery } from '@/lib/replay';
import { mapsOf, matchesOn, pick, roundsOf } from '@/lib/logic';
import { Pickers } from '@/components/Pickers';
import { RoundStrip } from '@/components/RoundStrip';
import { Replay } from '@/components/Replay';

function App() {
    const [mapChoice, setMap] = useAppState('map', 'Mirage', { scope: 'url' });
    const [matchChoice, setMatch] = useAppState('match', '', { scope: 'url' });
    const [roundChoice, setRound] = useAppState('round', 1, { scope: 'url' });

    const all = useLightdash(matchesQuery);
    const maps = useMemo(() => mapsOf(all.data), [all.data]);
    const map = pick(maps, mapChoice, 'Mirage');
    const matches = useMemo(() => matchesOn(all.data, map), [all.data, map]);
    const matchId = pick(matches.map((m) => m.id), matchChoice, '');

    const roundRows = useLightdash(useMemo(() => roundsQuery(matchId || 'none'), [matchId]));
    const rounds = useMemo(() => roundsOf(roundRows.data), [roundRows.data]);
    const round = rounds.find((r) => r.number === Number(roundChoice)) || rounds[0];

    const outline = useLightdash(useMemo(() => outlineQuery(map), [map]));

    return (
        <div className="min-h-screen bg-background text-foreground">
            <div className="mx-auto grid max-w-[1500px] gap-5 px-5 pb-10 pt-5">
                <header className="flex flex-wrap items-end justify-between gap-4" {...all.lineage}>
                    <div>
                        <h1 className="text-2xl font-semibold tracking-tight" style={{ fontFamily: 'ui-serif, Georgia, serif' }}>Round replay</h1>
                        <p className="max-w-xl text-sm text-muted-foreground">
                            Watch any round of 318 professional Counter-Strike 2 matches from above. The source does not date them or name their events, so they were played some time after the game came out in September 2023. Attackers (T) try to plant the bomb; defenders (CT) try to stop them. Players are anonymous, numbered 1 to 10.
                        </p>
                    </div>
                    <Pickers maps={maps} map={map} onMap={(m) => { setMap(m); setMatch(''); setRound(1); }}
                        matches={matches} matchId={matchId} onMatch={(m) => { setMatch(m); setRound(1); }} />
                </header>
                <div {...roundRows.lineage}>
                    {rounds.length > 0 && <RoundStrip rounds={rounds} selected={round?.number} onSelect={setRound} />}
                </div>
                {all.error && <p className="text-sm text-destructive">The matches could not be loaded: {all.error.message}</p>}
                {matchId && round
                    ? <Replay key={`${matchId}:${round.number}`} mapName={map} matchId={matchId} round={round} outline={outline.data} outlineLoading={outline.loading} outlineLineage={outline.lineage} />
                    : <p className="text-sm text-muted-foreground">{all.loading || roundRows.loading ? 'Loading matches…' : 'Choose a map and a match to begin.'}</p>}
                <p className="text-xs text-muted-foreground">
                    Source: CounterStrike-1K by Anirudhh Ramesh, released for non-commercial research under CC BY-NC 4.0. Counter-Strike 2, its maps, models, and game assets remain Valve's property. The overhead map images and 3D map geometry are Valve's, from the game's files.
                </p>
            </div>
        </div>
    );
}

export default App;
