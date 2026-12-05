import test from 'node:test';
import assert from 'node:assert/strict';
import { ribbonPath, shorten } from '../src/flow/ribbon.js';

// Parse "M x,y C x,y x,y x,y L x,y C ... Z" into its commands and points.
function parse(d) {
    const out = [];
    for (const [, cmd, args] of d.matchAll(/([MCLZ])([^MCLZ]*)/g)) {
        const nums = args.trim() ? args.trim().split(/[\s,]+/).map(Number) : [];
        const pts = [];
        for (let i = 0; i < nums.length; i += 2) pts.push([nums[i], nums[i + 1]]);
        out.push({ cmd, pts });
    }
    return out;
}

// Every point on the outline, sampling each curve finely.
function outline(d) {
    const pts = [];
    let at = null;
    for (const { cmd, pts: p } of parse(d)) {
        if (cmd === 'M' || cmd === 'L') { at = p[0]; pts.push(at); }
        if (cmd === 'C') {
            const [c1, c2, end] = p;
            for (let i = 0; i <= 50; i += 1) {
                const t = i / 50;
                const u = 1 - t;
                const f = (k) => u * u * u * at[k] + 3 * u * u * t * c1[k] + 3 * u * t * t * c2[k] + t * t * t * end[k];
                pts.push([f(0), f(1)]);
            }
            at = end;
        }
    }
    return pts;
}

// A wide band climbing steeply: the case that spilled past the columns when drawn as a stroke.
const steep = { source: { x0: 188, x1: 200 }, target: { x0: 300, x1: 312 }, y0: 900, y1: 120, width: 180 };

test('a band never reaches past its source column or its target column', () => {
    for (const link of [steep, { ...steep, y0: 120, y1: 900 }, { ...steep, y1: 900, width: 2 }]) {
        const xs = outline(ribbonPath(link)).map(([x]) => x);
        assert.ok(Math.min(...xs) >= link.source.x1 - 1e-9, `left edge ${Math.min(...xs)}`);
        assert.ok(Math.max(...xs) <= link.target.x0 + 1e-9, `right edge ${Math.max(...xs)}`);
    }
});

test("a band's ends are upright and as tall as the flow", () => {
    const parts = parse(ribbonPath(steep));
    const [move, top, line, bottom, close] = parts;
    assert.deepEqual(parts.map((p) => p.cmd), ['M', 'C', 'L', 'C', 'Z']);
    // Target end: from the top curve's end straight down to the bottom curve's start.
    const topEnd = top.pts[2];
    assert.equal(topEnd[0], line.pts[0][0]);
    assert.equal(line.pts[0][1] - topEnd[1], steep.width);
    // Source end: from the bottom curve's end, closed straight up to the start.
    const bottomEnd = bottom.pts[2];
    assert.equal(bottomEnd[0], move.pts[0][0]);
    assert.equal(bottomEnd[1] - move.pts[0][1], steep.width);
    assert.equal(close.pts.length, 0);
    // Centred on the link's y at each end.
    assert.equal((move.pts[0][1] + bottomEnd[1]) / 2, steep.y0);
    assert.equal((topEnd[1] + line.pts[0][1]) / 2, steep.y1);
});

test('a hairline flow is still drawn one pixel tall', () => {
    const [move, , , bottom] = parse(ribbonPath({ ...steep, width: 0 }));
    assert.equal(bottom.pts[2][1] - move.pts[0][1], 1);
});

test('long names are cut with an ellipsis', () => {
    assert.equal(shorten('Defense', 20), 'Defense');
    assert.equal(shorten('Health and Human Services', 18), 'Health and Human…');
    assert.equal(shorten('Health and Human Services', 18).length <= 18, true);
});
