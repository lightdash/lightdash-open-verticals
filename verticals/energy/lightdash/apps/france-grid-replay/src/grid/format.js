const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

// 'YYYY-MM-DD' from a date value as Lightdash returns it ('2026-11-30T00:00:00Z'), or null.
export const isoDay = (value) => {
    const text = String(value ?? '');
    return /^\d{4}-\d{2}-\d{2}/.test(text) ? text.slice(0, 10) : null;
};

// The date's own parts, never a timezone conversion of them.
export const dayInWords = (day, { weekday = true } = {}) => {
    if (!isoDay(day)) return '';
    const [y, m, d] = day.split('-').map(Number);
    const name = DAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
    return `${weekday ? `${name} ` : ''}${d} ${MONTHS[m - 1]} ${y}`;
};

export const shortDay = (day) => {
    if (!isoDay(day)) return '';
    const [y, m, d] = day.split('-').map(Number);
    return `${d} ${MONTHS[m - 1].slice(0, 3)} ${y}`;
};

export const num = (value) => {
    const n = Number(value);
    return Number.isFinite(n) ? n : 0;
};

// 65,484 MW reads better as 65.5 GW; small figures stay in MW.
export const power = (mw) => {
    const n = Math.abs(num(mw));
    if (n >= 1000) return `${(n / 1000).toFixed(1)} GW`;
    return `${Math.round(n).toLocaleString('en-GB')} MW`;
};

export const percent = (share) => `${Math.round(num(share) * 100)}%`;
