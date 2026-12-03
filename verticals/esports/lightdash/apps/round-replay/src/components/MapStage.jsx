import { memo, useMemo } from 'react';
import { SIDE_COLOR, num, stateAt } from '@/lib/replay';
import { FLOOR_GAP, isLower, radarBox } from '@/lib/maps';

const CELL = 64;
const GRENADE_COLOR = { Smoke: 'var(--muted-foreground)', Flashbang: 'var(--side-t)', Fire: 'var(--bomb)', 'HE grenade': 'var(--chart-3)' };

/** The map itself: every square players have stood in, darker where they stand more. */
const Outline = memo(function Outline({ cells, box }) {
    const max = Math.log(1 + Math.max(1, ...cells.map((c) => c.w)));
    return (
        <g>
            {cells.map((c) => (
                <rect key={`${c.x}:${c.y}`} x={c.x - CELL / 2} y={box.flip(c.y) - CELL / 2} width={CELL + 1} height={CELL + 1}
                    fill="var(--map-ink)" opacity={0.07 + 0.2 * (Math.log(1 + c.w) / max)} />
            ))}
        </g>
    );
});

export function MapStage({ mapName, outline, tracks, kills, grenades, bomb, time, loading }) {
    const radar = useMemo(() => radarBox(mapName), [mapName]);
    const cells = useMemo(
        () => (outline || []).map((r) => ({ x: num(r.x), y: num(r.y), w: num(r.total_seconds_spent) || 0 })).filter((c) => c.w >= 20),
        [outline],
    );
    const box = useMemo(() => {
        // With the game's map image, the view is exactly the square of game space the image covers.
        if (radar) {
            const { minX, maxY, size } = radar;
            // A map with two floors is drawn twice, side by side: upper floor on the left, lower on the right.
            const w = radar.floors ? size * (1 + FLOOR_GAP) : size;
            return { minX, w, h: size, flip: (y) => maxY - y, view: `${minX} 0 ${w} ${size}`, unit: size / 100 };
        }
        if (!cells.length) return null;
        const xs = cells.map((c) => c.x);
        const ys = cells.map((c) => c.y);
        const pad = 160;
        const minX = Math.min(...xs) - pad;
        const maxY = Math.max(...ys) + pad;
        const w = Math.max(...xs) + pad - minX;
        const h = maxY - (Math.min(...ys) - pad);
        return { minX, w, h, flip: (y) => maxY - y, view: `${minX} 0 ${w} ${h}`, unit: Math.max(w, h) / 100 };
    }, [cells, radar]);

    if (!box) {
        return <div className="flex aspect-square w-full items-center justify-center rounded-lg border bg-card text-sm text-muted-foreground">{loading ? 'Drawing the map…' : 'No map to draw'}</div>;
    }
    const u = box.unit;
    const floors = radar?.floors || null;
    const shift = floors ? radar.size * FLOOR_GAP : 0;
    // Where to draw something at height z: moved across to the lower floor's map when it is down there.
    const fx = (x, z) => x + (isLower(floors, z) ? shift : 0);
    const dead = new Map(kills.filter((k) => k.t <= time).map((k) => [k.victim, k]));
    const players = [...tracks.entries()].map(([n, samples]) => ({ n, s: stateAt(samples, time) })).filter((p) => p.s);

    return (
        <svg viewBox={box.view} className="w-full rounded-lg border" style={{ aspectRatio: `${box.w} / ${box.h}`, maxHeight: '78vh', width: '100%', background: radar ? 'var(--map-bg)' : 'var(--card)' }} role="img" aria-label="The round seen from above">
            {radar
                ? (
                    <>
                        <image href={radar.src} x={box.minX} y={0} width={radar.size} height={radar.size} preserveAspectRatio="none" />
                        {floors && <image href={floors.lowerSrc} x={box.minX + shift} y={0} width={radar.size} height={radar.size} preserveAspectRatio="none" />}
                        {floors && [[floors.upper, 0], [floors.lower, shift]].map(([label, dx]) => (
                            <text key={label} x={box.minX + dx + radar.size / 2} y={u * 5} textAnchor="middle" fontSize={u * 2.6} fill="var(--dot-edge)" opacity={0.8} style={{ letterSpacing: '0.08em', textTransform: 'uppercase' }}>{label}</text>
                        ))}
                    </>
                )
                : <Outline cells={cells} box={box} />}
            {grenades.filter((g) => time >= g.t && time - g.t < 1.5).map((g, i) => {
                const f = (time - g.t) / 1.5;
                return <circle key={`g${i}`} cx={fx(g.x, g.z)} cy={box.flip(g.y)} r={u * (1.2 + 3 * f)} fill="none" stroke={GRENADE_COLOR[g.type] || 'var(--muted-foreground)'} strokeWidth={u * 0.35} opacity={1 - f} />;
            })}
            {kills.filter((k) => time >= k.t && time - k.t < 2).map((k, i) => (
                <line key={`k${i}`} x1={fx(k.ax, k.az)} y1={box.flip(k.ay)} x2={fx(k.vx, k.vz)} y2={box.flip(k.vy)} stroke={SIDE_COLOR[k.attackerSide]} strokeWidth={u * 0.4} strokeLinecap="round" opacity={1 - (time - k.t) / 2} />
            ))}
            {bomb && time >= bomb.t && (bomb.until === null || time < bomb.until) && (
                <g transform={`translate(${fx(bomb.x, bomb.z)} ${box.flip(bomb.y)})`}>
                    <circle r={u * (2 + ((time * 2) % 2))} fill="none" stroke="var(--bomb)" strokeWidth={u * 0.25} opacity={0.6} />
                    <rect x={-u * 0.9} y={-u * 0.9} width={u * 1.8} height={u * 1.8} fill="var(--bomb)" transform="rotate(45)" />
                </g>
            )}
            {players.map(({ n, s }) => {
                const kill = dead.get(n);
                if (kill || !s.alive) {
                    const x = kill ? fx(kill.vx, kill.vz) : fx(s.x, s.z);
                    const y = box.flip(kill ? kill.vy : s.y);
                    const d = u * 0.9;
                    return (
                        <g key={n} stroke={SIDE_COLOR[s.side]} strokeWidth={u * 0.35} strokeLinecap="round" opacity={0.55}>
                            <line x1={x - d} y1={y - d} x2={x + d} y2={y + d} />
                            <line x1={x - d} y1={y + d} x2={x + d} y2={y - d} />
                        </g>
                    );
                }
                const a = ((s.yaw || 0) * Math.PI) / 180;
                return (
                    <g key={n} transform={`translate(${fx(s.x, s.z)} ${box.flip(s.y)})`}>
                        <line x1={0} y1={0} x2={Math.cos(a) * u * 2.6} y2={-Math.sin(a) * u * 2.6} stroke={SIDE_COLOR[s.side]} strokeWidth={u * 0.35} strokeLinecap="round" />
                        <circle r={u * 1.45} fill={SIDE_COLOR[s.side]} stroke={s.bomb ? 'var(--bomb)' : 'var(--dot-edge)'} strokeWidth={u * (s.bomb ? 0.45 : 0.25)} />
                        <text textAnchor="middle" dominantBaseline="central" fontSize={u * 1.7} fontWeight="700" fill="var(--dot-edge)" style={{ fontFamily: 'ui-monospace, monospace' }}>{n}</text>
                    </g>
                );
            })}
        </svg>
    );
}
