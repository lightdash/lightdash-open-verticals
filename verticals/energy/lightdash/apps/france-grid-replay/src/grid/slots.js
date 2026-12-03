// Positions within one day's rows. A day is not always 48 half hours: the day the clocks go forward has 46, and RTE
// leaves the odd half hour unpublished. So the replay moves through the rows that exist, by index, and keeps each
// row's own `slot` (half hours since midnight in France) for the link and for pinned moments.

export const slotCount = (rows) => rows.length;

export const clampIndex = (index, rows) => {
    const n = Number(index);
    if (!rows.length || !Number.isFinite(n)) return 0;
    return Math.max(0, Math.min(rows.length - 1, Math.round(n)));
};

// 18:00 is the evening peak, the most interesting place to open on.
export const defaultIndex = (rows) => {
    if (!rows.length) return 0;
    const evening = rows.findIndex((row) => row.local_time === '18:00');
    return evening >= 0 ? evening : rows.length - 1;
};

// The row at `slot`, or the nearest one before it when that half hour is missing.
export const indexForSlot = (slot, rows) => {
    const wanted = Number(slot);
    if (!rows.length || !Number.isFinite(wanted)) return 0;
    let found = 0;
    rows.forEach((row, i) => {
        if (Number(row.slot) <= wanted) found = i;
    });
    return found;
};
