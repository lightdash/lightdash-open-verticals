import { useState } from 'react';
import { useAiPrompt } from '@lightdash/query-sdk';
import { Sparkles } from 'lucide-react';
import { NATIONAL_SOURCES, REGIONAL_SOURCES, REGIONS, SOURCE_STYLE } from './constants';
import { dayInWords, percent, power } from './format';

function Mix({ sources, order }) {
    const total = order.reduce((sum, key) => sum + sources[key], 0) || 1;
    const shown = order.filter((key) => sources[key] / total >= 0.005);
    return (
        <div className="space-y-3">
            <div className="flex h-3 w-full overflow-hidden rounded-full bg-[#1b2238]">
                {shown.map((key) => (
                    <div key={key} className="grid-bar" style={{ width: `${(sources[key] / total) * 100}%`, background: SOURCE_STYLE[key].color }} />
                ))}
            </div>
            <ul className="space-y-1.5">
                {shown.map((key) => (
                    <li key={key} className="flex items-center gap-2 text-sm">
                        <span className="h-2.5 w-2.5 rounded-full" style={{ background: SOURCE_STYLE[key].color }} />
                        <span className="flex-1 text-[#c9d2ea]">{SOURCE_STYLE[key].label}</span>
                        <span className="grid-num text-[#9ba6c2]">{power(sources[key])}</span>
                        <span className="grid-num w-10 text-right">{percent(sources[key] / total)}</span>
                    </li>
                ))}
            </ul>
        </div>
    );
}

// What is going on in the selected region (or France as a whole) at this moment.
export function RegionCard({ day, row, region, code, results, onClear }) {
    const ai = useAiPrompt();
    // The answer belongs to the moment it was asked about, and is hidden once the day, time or place moves on.
    const moment = `${day}:${row?.slot}:${code ?? 'FR'}`;
    const [askedAt, setAskedAt] = useState(null);
    const place = code ? REGIONS[code].name : 'France';
    const subject = code ? region : row;
    if (!subject) return null;

    const flow = code ? region.netInflow : row.netImport;
    const flowWords = Math.abs(flow) < 20
        ? 'In balance with its neighbours'
        : `${flow > 0 ? 'Bringing in' : 'Sending out'} ${power(flow)}`;
    const co2 = code ? region.co2 : row.co2;

    const ask = () => { setAskedAt(moment); return ai.ask({
        prompt: [
            `You are explaining France's electricity grid to an energy analyst. It is ${row.local_time} on ${dayInWords(day)}, French time.`,
            code ? `Focus on the ${place} region.` : 'Focus on France as a whole.',
            'In at most 60 words and three sentences, say what the grid is doing at that moment and why it looks that way compared with the rest of the day. Give at most four figures.',
            'Use plain words and megawatts or gigawatts. No bullet points, no headings. Regional CO2 figures are estimates. Positive flows are power arriving, negative flows are power leaving.',
        ].join(' '),
        sources: [
            { result: results.national, label: 'France by half hour' },
            { result: results.regional, label: 'Regions by half hour' },
            { result: results.flows, label: 'Border flows by half hour' },
        ],
        focus: { row: code ? region.raw : row.raw },
    }).catch(() => {}); };

    return (
        <section className="grid-panel space-y-4" {...(code ? results.regional.lineage : results.national.lineage)}>
            <header className="flex items-baseline justify-between gap-3">
                <h2 className="text-xl font-semibold tracking-tight">{place}</h2>
                {code && <button type="button" className="grid-link" onClick={onClear}>Back to France</button>}
            </header>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                <div><dt className="grid-term">Using</dt><dd className="grid-num text-lg">{power(subject.demand)}</dd></div>
                <div><dt className="grid-term">Generating</dt><dd className="grid-num text-lg">{power(subject.production)}</dd></div>
                <div><dt className="grid-term">Trade</dt><dd className="text-[#c9d2ea]">{flowWords}</dd></div>
                <div>
                    <dt className="grid-term">CO2 per kWh{code ? ' (estimate)' : ''}</dt>
                    <dd className="grid-num text-lg">{co2 == null ? 'n/a' : `${Math.round(co2)} g`}</dd>
                </div>
            </dl>
            <Mix sources={subject.sources} order={code ? REGIONAL_SOURCES : NATIONAL_SOURCES} />
            {ai.available && (
                <div className="space-y-2 border-t border-[#283150] pt-3">
                    <button type="button" className="grid-button" disabled={ai.loading} onClick={ask}>
                        <Sparkles className="h-4 w-4" />
                        {ai.loading ? 'Reading the grid…' : 'What is happening here?'}
                    </button>
                    {ai.text && askedAt === moment && <p className="text-sm leading-relaxed text-[#c9d2ea]">{ai.text}</p>}
                    {ai.error && askedAt === moment && <p role="alert" className="text-sm text-[#f2664b]">Could not get an answer: {ai.error.message}</p>}
                </div>
            )}
        </section>
    );
}
