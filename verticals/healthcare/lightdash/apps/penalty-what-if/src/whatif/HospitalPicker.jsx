import { useEffect, useId, useRef, useState } from 'react';
import { displayName, placeOf, searchHospitals } from './logic';

/** A search box over the roster: type a name, town, state or CMS number, then pick with the mouse or arrow keys. */
export function HospitalPicker({ roster, current, onPick, suggestions = [] }) {
    const [text, setText] = useState('');
    const [open, setOpen] = useState(false);
    const [active, setActive] = useState(0);
    const listId = useId();
    const boxRef = useRef(null);
    const matches = searchHospitals(roster, text);

    useEffect(() => {
        const close = (event) => { if (boxRef.current && !boxRef.current.contains(event.target)) setOpen(false); };
        document.addEventListener('pointerdown', close);
        return () => document.removeEventListener('pointerdown', close);
    }, []);

    const pick = (h) => {
        onPick(h.facilityId);
        setText('');
        setOpen(false);
    };

    const onKeyDown = (event) => {
        if (event.key === 'ArrowDown') { event.preventDefault(); setOpen(true); setActive((i) => Math.min(matches.length - 1, i + 1)); }
        else if (event.key === 'ArrowUp') { event.preventDefault(); setActive((i) => Math.max(0, i - 1)); }
        else if (event.key === 'Enter' && matches[active]) { event.preventDefault(); pick(matches[active]); }
        else if (event.key === 'Escape') { setOpen(false); }
    };

    return (
        <div className="wi-picker" ref={boxRef}>
            <label className="wi-kicker" htmlFor={`${listId}-input`}>Choose a hospital</label>
            <div className="wi-picker-box">
                <input
                    id={`${listId}-input`}
                    className="wi-picker-input"
                    type="search"
                    autoComplete="off"
                    placeholder={current ? `${displayName(current.hospital)}, ${placeOf(current.hospital)}` : 'Search by name, town or CMS number'}
                    value={text}
                    role="combobox"
                    aria-expanded={open && matches.length > 0}
                    aria-controls={listId}
                    onChange={(e) => { setText(e.target.value); setOpen(true); setActive(0); }}
                    onFocus={() => setOpen(true)}
                    onKeyDown={onKeyDown}
                />
                {open && matches.length > 0 && (
                    <ul className="wi-picker-list" id={listId} role="listbox">
                        {matches.map((h, i) => (
                            <li key={h.facilityId} role="option" aria-selected={i === active}>
                                <button type="button" onPointerDown={(e) => { e.preventDefault(); pick(h); }} onMouseEnter={() => setActive(i)}>
                                    <span>{displayName(h.hospital)}</span>
                                    <small>{placeOf(h.hospital)} · {((h.penalty ?? 0) * 100).toFixed(2)}% cut</small>
                                </button>
                            </li>
                        ))}
                    </ul>
                )}
            </div>
            {suggestions.length > 0 && (
                <p className="wi-suggest">
                    Or try{' '}
                    {suggestions.map((s, i) => (
                        <span key={s.facilityId}>
                            {i > 0 && (i === suggestions.length - 1 ? ' or ' : ', ')}
                            <button type="button" onClick={() => onPick(s.facilityId)}>{s.label}</button>
                        </span>
                    ))}
                </p>
            )}
        </div>
    );
}
