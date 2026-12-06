// Pure geometry for the flow's bands: no React, no SDK, so node --test can run it.

/**
 * One flow as a filled band, not a thick stroked line. A stroke's thickness runs across the curve, so a wide
 * flow that climbs steeply pokes out sideways past its columns; a filled band has upright ends that sit flush
 * on the source's right edge and the target's left edge, and every control point lies between the two.
 * Takes a d3-sankey link (source.x1, target.x0, y0 and y1 at the centre of each end, width).
 */
export function ribbonPath(link) {
    const x0 = link.source.x1;
    const x1 = link.target.x0;
    const h = Math.max(1, link.width) / 2;
    const { y0, y1 } = link;
    const mx = (x0 + x1) / 2;
    return `M${x0},${y0 - h}C${mx},${y0 - h} ${mx},${y1 - h} ${x1},${y1 - h}`
        + `L${x1},${y1 + h}C${mx},${y1 + h} ${mx},${y0 + h} ${x0},${y0 + h}Z`;
}

/** A name cut to at most `max` characters, ending in an ellipsis when cut. */
export function shorten(name, max) {
    const s = String(name ?? '');
    if (s.length <= max) return s;
    return `${s.slice(0, Math.max(1, max - 1)).trimEnd()}…`;
}
