import { query, useLightdash } from '@lightdash/query-sdk';
import { APPLIANCES, DAY_LIMIT, FRANCE, dayLabel } from '@/lib/plugin';
import { cn } from '@/lib/utils';

const daysQuery = query('fct_fr_grid_daily')
    .label('Complete days for the day picker')
    .dimensions(['local_date', 'is_latest_day'])
    .filters([
        { field: 'region_code', operator: 'equals', value: FRANCE },
        { field: 'is_complete_day', operator: 'equals', value: true },
    ])
    .sorts([{ field: 'local_date', direction: 'desc' }])
    .limit(DAY_LIMIT);

const regionsQuery = query('fct_fr_grid_daily')
    .label('Regions for the place picker')
    .dimensions(['region_code', 'region_name'])
    .filters([{ field: 'region_code', operator: 'notEquals', value: FRANCE }])
    .sorts([{ field: 'region_name', direction: 'asc' }])
    .limit(20);

export function useDays() {
    return useLightdash(daysQuery);
}

const selectCls =
    'h-10 rounded-xl bg-card px-3 text-sm text-foreground outline-none ring-1 ring-border focus:ring-primary';

export function Pickers({ place, setPlace, day, setDay, days, applianceId, setApplianceId }) {
    const regions = useLightdash(regionsQuery);
    return (
        <div className="flex flex-col gap-5" {...regions.lineage}>
            <div className="flex flex-wrap gap-4">
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                    Where
                    <select className={selectCls} value={place} onChange={(e) => setPlace(e.target.value)}>
                        <option value={FRANCE}>France</option>
                        {regions.data.map((r) => (
                            <option key={r.region_code} value={r.region_code}>
                                {r.region_name}
                            </option>
                        ))}
                    </select>
                </label>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                    Which day
                    <select className={selectCls} value={day ?? ''} onChange={(e) => setDay(e.target.value)}>
                        {days.map((d) => (
                            <option key={d} value={d}>
                                {dayLabel(d)}
                            </option>
                        ))}
                    </select>
                </label>
            </div>
            <div className="flex flex-col gap-2">
                <span className="text-xs text-muted-foreground">What are you plugging in</span>
                <div className="flex flex-wrap gap-2">
                    {APPLIANCES.map((a) => {
                        const on = a.id === applianceId;
                        return (
                            <button
                                key={a.id}
                                onClick={() => setApplianceId(a.id)}
                                className={cn(
                                    'rounded-full px-4 py-2 text-sm transition-all',
                                    on
                                        ? 'bg-primary text-primary-foreground shadow-[0_0_20px_color-mix(in_srgb,var(--primary)_55%,transparent)]'
                                        : 'bg-card text-foreground hover:bg-secondary',
                                )}
                            >
                                {a.label}
                                <span className={cn('ml-2 numeric text-xs', on ? 'opacity-80' : 'text-muted-foreground')}>
                                    {a.hours} h at {a.kw} kW
                                </span>
                            </button>
                        );
                    })}
                </div>
            </div>
        </div>
    );
}

export function regionNameFor(regionsData, code) {
    return regionsData?.find((r) => r.region_code === code)?.region_name;
}
