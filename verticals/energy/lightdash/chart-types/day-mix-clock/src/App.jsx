import { useMemo, useState } from 'react';
import * as d3 from 'd3';
import { getFieldLabel, getFormatted, getRaw, useColorScheme, useVizContext } from '@lightdash/query-sdk';
// The Lightdash Library theme: chrome tokens (--ll-*) matching Lightdash's built-in charts.
import './lightdash-library.css';

// Host palette fallback, only used when the host resolves no palette.
const FALLBACK_COLORS = ['#5470c6', '#fc8452', '#91cc75', '#fac858', '#ee6666', '#73c0de', '#3ba272', '#9a60b4', '#ea7ccc'];
const SIZE = 400;
const OUTER = 178;
const TAU = Math.PI * 2;

const compact = (n) => (Math.abs(n) >= 1000 ? `${(n / 1000).toFixed(Math.abs(n) >= 10000 ? 0 : 1)}k` : `${Math.round(n)}`);

function Message({ children }) {
    return (
        <div style={{ height: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '1rem', textAlign: 'center', color: 'var(--ll-text)', fontFamily: 'var(--ll-font)' }}>
            {children}
        </div>
    );
}

// A day drawn as a clock: one slice per row, clockwise from the top, each slice stacked outwards by measure.
function App() {
    const context = useVizContext();
    const { fieldMapping, rows, options, colorPalette, ready } = context;
    useColorScheme();
    const [hover, setHover] = useState(null);

    const timeField = fieldMapping?.time;
    const valueFields = Array.isArray(fieldMapping?.values) ? fieldMapping.values : fieldMapping?.values ? [fieldMapping.values] : [];
    const centreField = fieldMapping?.centre;
    // The viewer's own list of colours wins; otherwise the chart's Lightdash palette.
    const chosen = String(options?.seriesColours ?? '').split(',').map((c) => c.trim()).filter((c) => /^#[0-9a-f]{3,8}$/i.test(c));
    const palette = chosen.length ? chosen : colorPalette?.length ? colorPalette : FALLBACK_COLORS;
    const hole = (Math.min(70, Math.max(20, Number(options?.holeSize ?? 42))) / 100) * OUTER;

    const slices = useMemo(() => {
        if (!ready || !timeField || !valueFields.length) return [];
        const data = rows.map((row) => ({
            row,
            label: getFormatted(row, timeField) ?? String(getRaw(row, timeField) ?? ''),
            values: valueFields.map((id) => Math.max(0, Number(getRaw(row, id) ?? 0))),
            centre: centreField ? Number(getRaw(row, centreField)) : null,
        }));
        const peak = d3.max(data, (d) => d3.sum(d.values)) || 1;
        const radius = d3.scaleLinear().domain([0, peak]).range([hole, OUTER]);
        const step = TAU / Math.max(1, data.length);
        return data.map((d, i) => {
            let running = 0;
            const arcs = d.values.map((value, k) => {
                const path = d3.arc()({ innerRadius: radius(running), outerRadius: radius(running + value), startAngle: i * step, endAngle: (i + 1) * step + 0.004 });
                running += value;
                return { k, path };
            });
            return { ...d, i, arcs, total: running, mid: (i + 0.5) * step };
        });
    }, [ready, rows, timeField, valueFields.join('|'), centreField, hole]);

    if (!ready) return <div style={{ height: '100vh' }} />;
    if (!timeField || !valueFields.length) return <Message>Map a time of day and at least one measure to see the clock.</Message>;
    if (!slices.length) return <Message>No rows to draw.</Message>;

    const centres = slices.map((s) => s.centre).filter((v) => Number.isFinite(v));
    const summary = options?.centreSummary === 'min' ? d3.min(centres) : options?.centreSummary === 'max' ? d3.max(centres) : d3.mean(centres);
    const shown = hover == null ? null : slices[hover];
    // Label the quarters of the day when the rows carry clock times, otherwise four evenly spaced rows.
    const every = Math.max(1, Math.round(slices.length / 4));
    const ticks = slices.filter((s) => s.i % every === 0);

    return (
        <div style={{ height: '100vh', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', fontFamily: 'var(--ll-font)', color: 'var(--ll-text)' }}>
            <svg viewBox={`${-SIZE / 2 - 24} ${-SIZE / 2 - 24} ${SIZE + 48} ${SIZE + 48}`} style={{ flex: '1 1 0', minHeight: 0, width: '100%' }} onMouseLeave={() => setHover(null)} role="img" aria-label="The day as a clock, stacked by measure">
                {slices.map((slice) => (
                    <g key={slice.i} onMouseEnter={() => setHover(slice.i)} opacity={hover == null || hover === slice.i ? 1 : 0.45}>
                        {slice.arcs.map((arc) => <path key={arc.k} d={arc.path} fill={palette[arc.k % palette.length]} />)}
                    </g>
                ))}
                {ticks.map((slice) => {
                    const angle = slice.i * (TAU / slices.length) - Math.PI / 2;
                    return (
                        <text key={slice.i} x={Math.cos(angle) * (OUTER + 14)} y={Math.sin(angle) * (OUTER + 14)} textAnchor="middle" dominantBaseline="middle" fontSize="12" fontWeight="500" fill="currentColor">
                            {slice.label}
                        </text>
                    );
                })}
                <g textAnchor="middle" fill="currentColor">
                    {shown ? (
                        <>
                            <text y="-10" fontSize="26" fontWeight="600">{shown.label}</text>
                            <text y="14" fontSize="13" opacity="0.75">{compact(shown.total)} in total</text>
                            {centreField && Number.isFinite(shown.centre) && <text y="32" fontSize="13" opacity="0.75">{getFormatted(shown.row, centreField)} {options?.centreCaption || getFieldLabel(context, centreField)}</text>}
                        </>
                    ) : centreField && Number.isFinite(summary) ? (
                        <>
                            <text y="0" fontSize="38" fontWeight="600">{compact(summary)}</text>
                            <text y="22" fontSize="10.5" opacity="0.75">{options?.centreCaption || getFieldLabel(context, centreField)}</text>
                        </>
                    ) : null}
                </g>
            </svg>
            {options?.showLegend !== false && (
                <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: '0.25rem 0.9rem', fontSize: '0.75rem', paddingBottom: '0.4rem' }}>
                    {valueFields.map((id, k) => (
                        <span key={id} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', whiteSpace: 'nowrap' }}>
                            <i style={{ width: '0.6rem', height: '0.6rem', borderRadius: '999px', background: palette[k % palette.length] }} />
                            {getFieldLabel(context, id)}{shown ? `: ${getFormatted(shown.row, id)}` : ''}
                        </span>
                    ))}
                </div>
            )}
        </div>
    );
}

export default App;
