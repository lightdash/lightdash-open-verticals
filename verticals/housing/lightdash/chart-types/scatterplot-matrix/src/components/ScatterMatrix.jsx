import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import * as d3 from 'd3';
import * as querySdk from '@lightdash/query-sdk';
import { ActionMenu } from './DataPointActions';

const { useVizContext, useColorScheme, getFormatted, getRaw, getFieldLabel } = querySdk;

const FALLBACK_COLORS = ['#5470c6', '#fc8452', '#91cc75', '#fac858', '#ee6666', '#73c0de', '#3ba272', '#9a60b4', '#ea7ccc'];

// resolveValueColor is missing from older server-side SDK builds — resolve it
// dynamically and fall back to the host-pushed valueColors map, then the palette.
const resolveCatColor = (context, fieldId, rawValue, index, palette) => {
    if (fieldId) {
        if (typeof querySdk.resolveValueColor === 'function') {
            const c = querySdk.resolveValueColor(context, fieldId, rawValue, index);
            if (c) return c;
        } else {
            const c = context.valueColors?.[fieldId]?.[String(rawValue)];
            if (c) return c;
        }
    }
    return palette[index % palette.length];
};

const fmtTick = (v) => (Math.abs(v) >= 1000 ? d3.format('.3~s')(v) : d3.format('~g')(v));

const DIAGONAL_FONT_SIZE = 12;
// Same width estimate as the shared category-axis helper (~0.62px per
// character per px of font size, Inter at weight 500): dependency-free and
// deterministic, so the same label always truncates the same way.
const CHAR_WIDTH_RATIO = 0.62;

// The diagonal cell's measure name is unbounded text drawn at the cell centre,
// so a long field name overflows into its neighbours — and at the matrix edge,
// straight out of the SVG. Truncate it to the cell it labels; callers keep the
// full text on hover.
const fitToWidth = (text, maxWidth, fontSize = DIAGONAL_FONT_SIZE) => {
    const maxChars = Math.floor(maxWidth / (fontSize * CHAR_WIDTH_RATIO));
    if (maxChars >= text.length) return text;
    if (maxChars < 2) return '…';
    return `${text.slice(0, maxChars - 1)}…`;
};

function Placeholder({ children }) {
    // Transparent canvas: the host tile's surface shows through. --ll-text
    // (not muted) keeps the message readable on the dark tile surface.
    return (
        <div
            style={{
                height: '100vh',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                textAlign: 'center',
                padding: 24,
                background: 'transparent',
                color: 'var(--ll-text)',
                fontFamily: 'var(--ll-font)',
                fontSize: 14,
            }}
        >
            {children}
        </div>
    );
}

const cssToken = (name, fallback) => {
    if (typeof document === 'undefined') return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v || fallback;
};

const MEASURE_SLOTS = ['m1', 'm2', 'm3', 'm4'];

export default function ScatterMatrix() {
    const context = useVizContext();
    const hostColorScheme = useColorScheme();
    const { fieldMapping, fields, rows, options, colorPalette, ready, underlyingData, drillDown, pointMenu } = context;

    const detailField = fieldMapping['detail'];
    const colorField = fieldMapping['color'];

    const opt = (name, fallback) => (options[name] !== undefined ? options[name] : fallback);
    const pointSize = Number(opt('pointSize', 4));
    const pointOpacity = Number(opt('pointOpacity', 70)) / 100;
    const dimOpacity = Number(opt('dimOpacity', 8)) / 100;
    const showTicks = Boolean(opt('showTicks', true));
    const showGrid = Boolean(opt('showGrid', true));
    const showLegend = Boolean(opt('showLegend', true));
    const maxPoints = Number(opt('maxPoints', 1000));

    const [dims, setDims] = useState({ w: 0, h: 0 });
    const [tooltip, setTooltip] = useState(null); // { ax, ay, point, xIdx, yIdx }
    const [menu, setMenu] = useState(null); // { x, y, datum, yIdx }
    const svgRef = useRef(null);
    const selectionPillRef = useRef(null);
    // Point click handlers are bound once per draw; they read the latest
    // host point menu through this ref instead of redrawing on changes.
    const pointMenuRef = useRef(null);

    // Callback ref (not useEffect): the root div is absent on the early-return
    // branches, and dims are seeded synchronously so the first frame draws.
    const observerRef = useRef(null);
    const rootRef = useCallback((el) => {
        if (observerRef.current) {
            observerRef.current.disconnect();
            observerRef.current = null;
        }
        if (el) {
            const apply = (w, h) => setDims((d) => (d.w === w && d.h === h ? d : { w, h }));
            apply(el.clientWidth, el.clientHeight);
            const ro = new ResizeObserver((entries) => {
                const r = entries[0].contentRect;
                apply(r.width, r.height);
            });
            ro.observe(el);
            observerRef.current = ro;
        }
    }, []);

    const model = useMemo(() => {
        if (!ready) return null;
        // An optional measure (m3/m4) bound to a column with no values would
        // plot as a row of zeros (Number(null) === 0), so leave it out: the
        // host's sample/preview context binds every declared slot. m1 and m2
        // are required and always kept.
        const slotNames = MEASURE_SLOTS.filter((slot) => fieldMapping[slot]
            && (slot === 'm1' || slot === 'm2' || rows.some((r) => getRaw(r, fieldMapping[slot]) != null)));
        const measureIds = slotNames.map((slot) => fieldMapping[slot]);
        if (!detailField || measureIds.length < 2 || rows.length === 0) return null;
        const measures = measureIds.map((fieldId, i) => ({ fieldId, name: slotNames[i], label: getFieldLabel({ fields }, fieldId) }));

        let dropped = 0;
        const complete = [];
        rows.forEach((row) => {
            const values = measures.map((m) => Number(getRaw(row, m.fieldId)));
            if (values.some((v) => !Number.isFinite(v))) {
                dropped += 1;
                return;
            }
            complete.push({
                id: complete.length,
                detailLabel: getFormatted(row, detailField),
                colorRaw: colorField ? getRaw(row, colorField) : null,
                colorLabel: colorField ? getFormatted(row, colorField) : '',
                values,
                formatted: measures.map((m) => getFormatted(row, m.fieldId)),
                sourceRow: row,
            });
        });
        const capped = Math.max(0, complete.length - maxPoints);
        const points = complete.slice(0, maxPoints);

        const catMap = new Map();
        if (colorField) {
            points.forEach((p) => {
                const key = String(p.colorRaw);
                if (!catMap.has(key)) catMap.set(key, { key, raw: p.colorRaw, label: p.colorLabel, index: catMap.size });
            });
        }
        return { measures, points, cats: [...catMap.values()], dropped, capped };
    }, [ready, rows, fieldMapping, fields, detailField, colorField, maxPoints]);

    const palette = colorPalette && colorPalette.length ? colorPalette : FALLBACK_COLORS;
    const actionable = Boolean(pointMenu?.enabled || underlyingData?.enabled || drillDown?.enabled);

    useEffect(() => {
        pointMenuRef.current = pointMenu;
    }, [pointMenu]);
    const showLegendRow = Boolean(showLegend && model && model.cats.length > 0);
    const legendH = showLegendRow ? 40 : 0;

    const colorOfPoint = useCallback(
        (p) => {
            if (!colorField || !model) return resolveCatColor(context, null, null, 0, palette);
            const cat = model.cats.find((c) => c.key === String(p.colorRaw));
            return resolveCatColor(context, colorField, p.colorRaw, cat ? cat.index : 0, palette);
        },
        [context, colorField, model, palette],
    );

    useEffect(() => {
        const svgEl = svgRef.current;
        if (!svgEl || !model) return;
        const width = dims.w;
        const height = dims.h - legendH;
        if (width < 60 || height < 60) return;

        // Lightdash Library chrome tokens, resolved per render — the effect
        // re-runs on useColorScheme() changes, so dark toggles re-read them.
        const ll = {
            font: cssToken('--ll-font', "'Inter', sans-serif"),
            text: cssToken('--ll-text', '#52525b'),
            muted: cssToken('--ll-text-muted', '#71717a'),
            axisLine: cssToken('--ll-axis-line', '#a1a1aa'),
            grid: cssToken('--ll-grid-line', '#f4f4f5'),
            border: cssToken('--ll-border', '#ebebee'),
        };

        const svg = d3.select(svgEl);
        svg.selectAll('*').remove();
        svg.attr('width', width).attr('height', height).style('font-family', ll.font);

        const { measures, points } = model;
        const n = measures.length;
        const margin = { top: 8, right: 8, bottom: showTicks ? 26 : 8, left: showTicks ? 44 : 8 };
        const cellPad = 10;
        const cellW = (width - margin.left - margin.right - cellPad * (n - 1)) / n;
        const cellH = (height - margin.top - margin.bottom - cellPad * (n - 1)) / n;
        if (cellW < 30 || cellH < 30) return;

        const inset = pointSize + 2;
        const xScales = measures.map((m, i) =>
            d3
                .scaleLinear()
                .domain(d3.extent(points, (p) => p.values[i]))
                .nice()
                .range([inset, cellW - inset]),
        );
        const yScales = measures.map((m, i) =>
            d3
                .scaleLinear()
                .domain(d3.extent(points, (p) => p.values[i]))
                .nice()
                .range([cellH - inset, inset]),
        );
        const cellX = (i) => margin.left + i * (cellW + cellPad);
        const cellY = (j) => margin.top + j * (cellH + cellPad);
        const tickCount = Math.max(2, Math.min(4, Math.floor(cellW / 70)));

        const setPill = (text) => {
            if (selectionPillRef.current) {
                selectionPillRef.current.textContent = text;
                selectionPillRef.current.style.display = text ? 'block' : 'none';
            }
        };

        const allCircles = () => svg.selectAll('circle.pt');
        const applySelection = (sel) => {
            allCircles().style('fill-opacity', (d) => (!sel || sel.has(d.id) ? pointOpacity : dimOpacity));
            setPill(sel ? `${sel.size} of ${points.length} selected` : '');
        };

        let brushCell = null;
        const brush = d3
            .brush()
            .extent([
                [0, 0],
                [cellW, cellH],
            ])
            // d3's default filter, plus: a press on a point is a click, not a
            // brush start (the brush can't resolve a point as a handle and
            // throws on it).
            .filter((event) => !event.ctrlKey && !event.button && !event.target.classList?.contains('pt'))
            .on('start', function () {
                if (brushCell && brushCell !== this) {
                    d3.select(brushCell).call(brush.move, null);
                }
                brushCell = this;
            })
            .on('brush', function (event) {
                if (!event.selection) return;
                const [[x0, y0], [x1, y1]] = event.selection;
                const { i, j } = d3.select(this).datum();
                const sel = new Set();
                points.forEach((p) => {
                    const px = xScales[i](p.values[i]);
                    const py = yScales[j](p.values[j]);
                    if (px >= x0 && px <= x1 && py >= y0 && py <= y1) sel.add(p.id);
                });
                applySelection(sel);
            })
            .on('end', function (event) {
                if (!event.selection) applySelection(null);
            });

        for (let j = 0; j < n; j += 1) {
            for (let i = 0; i < n; i += 1) {
                const cell = svg
                    .append('g')
                    .datum({ i, j })
                    .attr('transform', `translate(${cellX(i)},${cellY(j)})`);

                cell.append('rect')
                    .attr('width', cellW)
                    .attr('height', cellH)
                    .style('fill', 'none')
                    .style('stroke', ll.border);

                if (showGrid && i !== j) {
                    const gx = cell.append('g');
                    xScales[i].ticks(tickCount).forEach((t) => {
                        gx.append('line')
                            .attr('x1', xScales[i](t))
                            .attr('x2', xScales[i](t))
                            .attr('y1', 0)
                            .attr('y2', cellH)
                            .style('stroke', ll.grid);
                    });
                    yScales[j].ticks(tickCount).forEach((t) => {
                        gx.append('line')
                            .attr('x1', 0)
                            .attr('x2', cellW)
                            .attr('y1', yScales[j](t))
                            .attr('y2', yScales[j](t))
                            .style('stroke', ll.grid);
                    });
                }

                if (showTicks && j === n - 1) {
                    const axis = cell
                        .append('g')
                        .attr('transform', `translate(0,${cellH})`)
                        .call(d3.axisBottom(xScales[i]).ticks(tickCount).tickFormat(fmtTick).tickSize(3));
                    axis.select('.domain').remove();
                    axis.selectAll('line').style('stroke', ll.axisLine);
                    axis.selectAll('text').style('fill', ll.text).style('font-size', '10px').style('font-weight', 500);
                }
                if (showTicks && i === 0) {
                    const axis = cell
                        .append('g')
                        .call(d3.axisLeft(yScales[j]).ticks(tickCount).tickFormat(fmtTick).tickSize(3));
                    axis.select('.domain').remove();
                    axis.selectAll('line').style('stroke', ll.axisLine);
                    axis.selectAll('text').style('fill', ll.text).style('font-size', '10px').style('font-weight', 500);
                }

                if (i === j) {
                    const full = measures[i].label;
                    // Leave a gutter so the label stops short of the cell border
                    // instead of touching it.
                    const shown = fitToWidth(full, cellW - 16);
                    // fill set via .attr (not .style) so it's a literal SVG
                    // presentation attribute — the theme's contrast gate
                    // matches on it to exclude this scheme-invariant muted
                    // color (product parity, same as native axis titles).
                    const label = cell.append('text')
                        .attr('class', 'measure-label')
                        .attr('x', cellW / 2)
                        .attr('y', cellH / 2)
                        .attr('text-anchor', 'middle')
                        .attr('dy', '0.32em')
                        .attr('fill', ll.muted)
                        .style('font-size', `${DIAGONAL_FONT_SIZE}px`)
                        .style('font-weight', 500)
                        .text(shown);
                    // Truncated text stays reachable on hover — labels hide
                    // text, never data (theme guide, category axis density).
                    if (shown !== full) label.append('title').text(full);
                    continue;
                }

                cell.call(brush);
                cell.selectAll('.selection')
                    .style('fill', ll.axisLine)
                    .style('fill-opacity', 0.08)
                    .style('stroke', ll.axisLine);
                cell.selectAll('.handle')
                    .style('fill', ll.axisLine)
                    .style('fill-opacity', 0.25)
                    .style('stroke', 'none');

                // Points are appended after the brush so they stay clickable /
                // hoverable; a drag starting on a point won't brush (drag from
                // empty space instead).
                cell.append('g')
                    .selectAll('circle')
                    .data(points)
                    .join('circle')
                    .attr('class', 'pt')
                    .attr('cx', (p) => xScales[i](p.values[i]))
                    .attr('cy', (p) => yScales[j](p.values[j]))
                    .attr('r', pointSize)
                    .style('fill', (p) => colorOfPoint(p))
                    .style('fill-opacity', pointOpacity)
                    .style('cursor', actionable ? 'pointer' : 'default')
                    .on('mouseenter', (event, p) => {
                        setTooltip({
                            ax: cellX(i) + xScales[i](p.values[i]),
                            ay: legendH + cellY(j) + yScales[j](p.values[j]),
                            point: p,
                            xIdx: i,
                            yIdx: j,
                        });
                    })
                    .on('mouseleave', () => setTooltip(null))
                    .on('click', (event, p) => {
                        if (!actionable) return;
                        setTooltip(null);
                        if (pointMenuRef.current?.enabled) {
                            // Host renders its own native menu over the iframe;
                            // each point is one source row, sent whole, with the
                            // cell's y measure as the clicked metric.
                            pointMenuRef.current
                                .open({ x: event.clientX, y: event.clientY, row: p.sourceRow, metric: measures[j].name })
                                .catch(() => {});
                            return;
                        }
                        setMenu({ x: event.clientX, y: event.clientY, datum: p, yIdx: j });
                    });
            }
        }
    }, [model, dims, legendH, pointSize, pointOpacity, dimOpacity, showTicks, showGrid, actionable, colorOfPoint, hostColorScheme]);

    if (!ready) {
        return <Placeholder>Loading…</Placeholder>;
    }
    // Mapped but no rows is a result, not a setup problem: say so instead of
    // asking for a mapping. `ready` already means the host delivered the
    // context, so this never shows while data is still loading. m1 and m2 are
    // the required measures (the optional ones are only kept when they have data).
    if (!model && detailField && fieldMapping.m1 && fieldMapping.m2 && rows.length === 0) {
        return (
            <Placeholder>
                <span style={{ fontSize: 13 }}>No rows to display.</span>
            </Placeholder>
        );
    }
    if (!model) {
        return (
            <Placeholder>
                Map a Detail dimension and at least two Measures to draw the matrix.
                <br />
                Add a Color dimension to categorise the points.
            </Placeholder>
        );
    }

    // Guarding on menuMeasure: a context re-push can shrink model.measures
    // while the menu is open, and a synchronous throw in onSelect would
    // escape the open()/.catch() chain entirely.
    const menuMeasure = menu ? model.measures[menu.yIdx] : null;
    const menuItems = menu && menuMeasure
        ? [
              ...(underlyingData?.enabled
                  ? [{ label: 'View underlying data', onSelect: () => underlyingData.open({ row: menu.datum.sourceRow, metric: menuMeasure.name }).catch(() => {}) }]
                  : []),
              ...(drillDown?.enabled
                  ? [
                        {
                            label: `Drill into ${menu.datum.formatted[menu.yIdx]}`,
                            onSelect: () =>
                                drillDown.open({ row: menu.datum.sourceRow, metric: menuMeasure.name }).catch(() => {}),
                        },
                    ]
                  : []),
          ]
        : [];

    let tooltipEl = null;
    if (tooltip && !menu) {
        const { point, xIdx, yIdx } = tooltip;
        const nearTop = tooltip.ay < 90;
        const tx = tooltip.ax < 110 ? '0%' : tooltip.ax > dims.w - 110 ? '-100%' : '-50%';
        // Tooltip chrome uses the Lightdash Library utility classes (the
        // theme css is loaded in the iframe) — mirrors the built-in tooltip
        // markup exactly. Value rows carry a transparent swatch so every row
        // aligns on the same column regardless of whether it has a color.
        tooltipEl = (
            <div
                className="ll-tooltip"
                style={{
                    position: 'absolute',
                    left: tooltip.ax,
                    top: tooltip.ay,
                    transform: `translate(${tx}, ${nearTop ? '12px' : 'calc(-100% - 12px)'})`,
                    zIndex: 10,
                    whiteSpace: 'nowrap',
                }}
            >
                <div className="ll-tooltip-header">{point.detailLabel}</div>
                <div className="ll-tooltip-divider" />
                {colorField && (
                    <div className="ll-tooltip-row">
                        <span className="ll-swatch" style={{ background: colorOfPoint(point) }} />
                        <span className="ll-series-name">{point.colorLabel}</span>
                    </div>
                )}
                <div className="ll-tooltip-row">
                    <span className="ll-swatch" style={{ background: 'transparent' }} />
                    <span className="ll-series-name">{model.measures[xIdx].label}</span>
                    <span className="ll-value-pill">{point.formatted[xIdx]}</span>
                </div>
                <div className="ll-tooltip-row">
                    <span className="ll-swatch" style={{ background: 'transparent' }} />
                    <span className="ll-series-name">{model.measures[yIdx].label}</span>
                    <span className="ll-value-pill">{point.formatted[yIdx]}</span>
                </div>
            </div>
        );
    }

    const hiddenNote = [
        model.capped > 0 ? `showing ${model.points.length} of ${model.points.length + model.capped} points` : null,
        model.dropped > 0 ? `${model.dropped} rows missing values` : null,
    ]
        .filter(Boolean)
        .join(' · ');

    return (
        <div
            ref={rootRef}
            onMouseLeave={() => setTooltip(null)}
            style={{
                height: '100vh',
                background: 'transparent',
                color: 'var(--ll-text)',
                overflow: 'hidden',
                position: 'relative',
            }}
        >
            {showLegendRow && (
                // Legend: horizontal, top-center, scrollable — matches the
                // native chart legend chrome (roundRect swatch, item gap 16).
                <div style={{ height: legendH, display: 'flex', justifyContent: 'center', padding: '0 12px', overflow: 'hidden' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 16, overflowX: 'auto', maxWidth: '100%' }}>
                        {model.cats.map((cat) => (
                            <span key={cat.key} style={{ display: 'flex', alignItems: 'center', gap: 6, whiteSpace: 'nowrap', flex: 'none' }}>
                                <span
                                    style={{
                                        width: 12,
                                        height: 12,
                                        borderRadius: 3,
                                        background: resolveCatColor(context, colorField, cat.raw, cat.index, palette),
                                        flexShrink: 0,
                                    }}
                                />
                                <span style={{ fontFamily: 'var(--ll-font)', fontSize: 12, fontWeight: 500, color: 'var(--ll-text)' }}>{cat.label}</span>
                            </span>
                        ))}
                    </div>
                </div>
            )}

            <svg ref={svgRef} style={{ display: 'block' }} />

            {tooltipEl}

            <span
                ref={selectionPillRef}
                className="chart-tooltip-surface"
                style={{
                    position: 'absolute',
                    bottom: 8,
                    left: 8,
                    zIndex: 5,
                    fontSize: 11,
                    display: 'none',
                    pointerEvents: 'none',
                    padding: '4px 10px',
                }}
            />

            {hiddenNote && (
                <div
                    className="chart-tooltip-surface"
                    style={{
                        position: 'absolute',
                        bottom: 8,
                        right: 8,
                        zIndex: 5,
                        fontSize: 11,
                        color: 'var(--muted-foreground)',
                        pointerEvents: 'none',
                        padding: '4px 10px',
                    }}
                >
                    {hiddenNote}
                </div>
            )}

            {menu && menuItems.length > 0 && (
                <ActionMenu x={menu.x} y={menu.y} items={menuItems} onClose={() => setMenu(null)} />
            )}

        </div>
    );
}
