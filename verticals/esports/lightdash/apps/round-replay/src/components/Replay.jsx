import { lazy, Suspense, useMemo, useState } from 'react';
import { useAppState, useLightdash } from '@lightdash/query-sdk';
import { radarBox } from '@/lib/maps';
import { buildPoses, posesQuery } from '@/lib/poses';
import { cn } from '@/lib/utils';
import { bombQuery, buildTracks, bool, grenadesQuery, killsQuery, num, plantSpot, positionsQuery } from '@/lib/replay';
import { usePlayback } from '@/lib/usePlayback';
import { MapStage } from './MapStage';
import { Roster } from './Roster';
import { Transport } from './Transport';
import { KillFeed } from './KillFeed';

// three.js is large, so the 3D view is only fetched when someone opens it.
const Map3D = lazy(() => import('./Map3D').then((m) => ({ default: m.Map3D })));
const VIEWS = [['flat', 'Flat map'], ['3d', '3D']];

/** One round: the map, the controls, both sides' players and the list of what has happened. */
export function Replay({ mapName, matchId, round, outline, outlineLoading, outlineLineage }) {
    const [viewChoice, setView] = useAppState('view', 'flat', { scope: 'url' });
    const [follow, setFollow] = useState(null);
    const radar = useMemo(() => radarBox(mapName), [mapName]);
    const mapKey = radar?.key;
    const view = viewChoice === '3d' && mapKey ? '3d' : 'flat';
    const positions = useLightdash(useMemo(() => positionsQuery(matchId, round.number), [matchId, round.number]));
    const killRows = useLightdash(useMemo(() => killsQuery(matchId, round.number), [matchId, round.number]));
    const grenadeRows = useLightdash(useMemo(() => grenadesQuery(matchId, round.number), [matchId, round.number]));
    const bombRows = useLightdash(useMemo(() => bombQuery(matchId, round.number), [matchId, round.number]));

    const posesA = useLightdash(useMemo(() => posesQuery(matchId, round.number, true), [matchId, round.number]));
    const posesB = useLightdash(useMemo(() => posesQuery(matchId, round.number, false), [matchId, round.number]));
    const poses = useMemo(() => buildPoses(posesA.data, posesB.data), [posesA.data, posesB.data]);

    const tracks = useMemo(() => buildTracks(positions.data), [positions.data]);
    const kills = useMemo(() => (killRows.data || []).map((r) => ({
        t: num(r.seconds_into_round), attacker: num(r.attacker_number), victim: num(r.victim_number), attackerSide: r.attacker_side, victimSide: r.victim_side,
        weapon: r.weapon_name, headshot: bool(r.headshot), ax: num(r.attacker_x), ay: num(r.attacker_y), az: num(r.attacker_z), vx: num(r.victim_x), vy: num(r.victim_y), vz: num(r.victim_z),
    })).sort((a, b) => a.t - b.t), [killRows.data]);
    const grenades = useMemo(() => (grenadeRows.data || []).map((r) => ({ t: num(r.seconds_into_round), type: r.grenade_type, x: num(r.thrower_x), y: num(r.thrower_y), z: num(r.thrower_z) })), [grenadeRows.data]);
    const bombEvents = useMemo(() => (bombRows.data || []).map((r) => ({ t: num(r.seconds_into_round), event: r.bomb_event, site: r.site })).sort((a, b) => a.t - b.t), [bombRows.data]);
    const bomb = useMemo(() => {
        const plant = bombEvents.find((b) => b.event === 'Planted');
        const spot = plant && plantSpot(tracks, plant.t);
        // The marker goes when the bomb is defused or explodes.
        const over = plant && bombEvents.find((b) => b.event !== 'Planted' && b.t >= plant.t);
        return plant && spot ? { t: plant.t, until: over ? over.t : null, ...spot } : null;
    }, [bombEvents, tracks]);

    const duration = useMemo(() => {
        let end = round.seconds || 0;
        for (const samples of tracks.values()) end = Math.max(end, samples[samples.length - 1].t);
        return end;
    }, [tracks, round.seconds]);
    const playback = usePlayback(duration, `${matchId}:${round.number}`);
    const error = positions.error || killRows.error;

    if (error) return <p className="text-sm text-destructive">This round could not be loaded: {error.message}</p>;
    return (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <div className="grid gap-3" {...positions.lineage}>
                {mapKey && (
                    <div className="flex gap-1" role="group" aria-label="View">
                        {VIEWS.map(([id, label]) => (
                            <button key={id} type="button" onClick={() => setView(id)}
                                className={cn('rounded px-3 py-1 text-sm', id === view ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted')}>{label}</button>
                        ))}
                    </div>
                )}
                <div {...outlineLineage}>
                    {view === '3d' ? (
                        <Suspense fallback={<p className="text-sm text-muted-foreground">Loading the 3D view…</p>}>
                            <Map3D mapKey={mapKey} floors={radar?.floors || null} tracks={tracks} kills={kills} bomb={bomb} time={playback.time} poses={poses} follow={follow} />
                        </Suspense>
                    ) : (
                        <MapStage mapName={mapName} outline={outline} loading={outlineLoading || positions.loading} tracks={tracks} kills={kills} grenades={grenades} bomb={bomb} time={playback.time} />
                    )}
                </div>
                <div {...killRows.lineage}><Transport playback={playback} duration={duration} kills={kills} bomb={bomb} /></div>
            </div>
            <aside className="grid content-start gap-5">
                <p className="rounded-lg border bg-card p-3 text-sm">
                    <b>{round.winner} won round {round.number}.</b> <span className="text-muted-foreground">{round.reason}{round.seconds ? `, after ${Math.round(round.seconds)} seconds` : ''}.</span>
                </p>
                {positions.loading ? <p className="text-sm text-muted-foreground">Loading the round…</p> : <Roster tracks={tracks} kills={kills} time={playback.time} follow={view === '3d' ? follow : null} onFollow={view === '3d' ? setFollow : undefined} />}
                <div {...bombRows.lineage}><KillFeed kills={kills} bombEvents={bombEvents} time={playback.time} onSeek={playback.seek} /></div>
                <span hidden {...grenadeRows.lineage} />
                <span hidden {...posesA.lineage} />
                <span hidden {...posesB.lineage} />
            </aside>
        </div>
    );
}
