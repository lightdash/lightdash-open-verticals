import { useCallback, useEffect, useRef, useState } from 'react';

/** A clock for the replay: time in seconds, play and pause, and a speed. */
export function usePlayback(duration, resetKey) {
    const [time, setTime] = useState(0);
    const [playing, setPlaying] = useState(false);
    const [speed, setSpeed] = useState(2);
    const last = useRef(null);

    useEffect(() => {
        setTime(0);
        setPlaying(false);
    }, [resetKey]);

    useEffect(() => {
        if (!playing) return undefined;
        let frame;
        const step = (now) => {
            if (last.current !== null) {
                const delta = ((now - last.current) / 1000) * speed;
                setTime((t) => {
                    const next = t + delta;
                    if (next >= duration) {
                        setPlaying(false);
                        return duration;
                    }
                    return next;
                });
            }
            last.current = now;
            frame = requestAnimationFrame(step);
        };
        frame = requestAnimationFrame(step);
        return () => {
            cancelAnimationFrame(frame);
            last.current = null;
        };
    }, [playing, speed, duration]);

    const toggle = useCallback(() => {
        setTime((t) => (t >= duration ? 0 : t));
        setPlaying((p) => !p);
    }, [duration]);
    const seek = useCallback((t) => setTime(Math.max(0, Math.min(duration, t))), [duration]);

    return { time, playing, speed, setSpeed, toggle, seek };
}
