import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

/** Choose a map, then one of the matches played on it. */
export function Pickers({ maps, map, onMap, matches, matchId, onMatch }) {
    return (
        <div className="flex flex-wrap items-end gap-3">
            <label className="grid gap-1 text-xs uppercase tracking-widest text-muted-foreground">
                Map
                <Select value={map} onValueChange={onMap}>
                    <SelectTrigger className="w-40 text-sm normal-case tracking-normal text-foreground"><SelectValue placeholder="Choose a map" /></SelectTrigger>
                    <SelectContent>{maps.map((m) => <SelectItem key={m} value={m}>{m}</SelectItem>)}</SelectContent>
                </Select>
            </label>
            <label className="grid gap-1 text-xs uppercase tracking-widest text-muted-foreground">
                Match
                <Select value={matchId} onValueChange={onMatch}>
                    <SelectTrigger className="w-64 text-sm normal-case tracking-normal text-foreground"><SelectValue placeholder="Choose a match" /></SelectTrigger>
                    <SelectContent>
                        {matches.map((m) => <SelectItem key={m.id} value={m.id}>{m.label} · {m.rounds} rounds{m.poses ? ' · body poses' : ''}</SelectItem>)}
                    </SelectContent>
                </Select>
            </label>
        </div>
    );
}
