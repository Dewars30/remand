import { useCallback, useEffect, useRef, useState } from "react";

// Playback clock for a recorded timeline. Paused by default. Frames run only while
// playing and stop at the end of the recording; nothing loops. Under
// prefers-reduced-motion the clock starts at the end (a static timeline), playback is
// disabled, and seeking anywhere, including zero, still works.

export const SPEEDS = [1, 10, 60] as const;
export type Speed = (typeof SPEEDS)[number];

export function useReducedMotion(): boolean {
  const query = "(prefers-reduced-motion: reduce)";
  const [reduced, setReduced] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const onChange = () => setReduced(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);
  return reduced;
}

export interface Playback {
  t: number;
  playing: boolean;
  speed: Speed;
  reduced: boolean;
  play: () => void;
  pause: () => void;
  seek: (ms: number) => void;
  setSpeed: (s: Speed) => void;
}

export function usePlayback(durationMs: number, initialSpeed: Speed = 10): Playback {
  const reduced = useReducedMotion();
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<Speed>(initialSpeed);
  const last = useRef<number | null>(null);
  const tRef = useRef(0);
  const update = useCallback((ms: number) => {
    tRef.current = ms;
    setT(ms);
  }, []);

  // A new recording starts at 0, or at its end under reduced motion. Set once per
  // recording; after that every seek, including to 0, is honoured.
  const reducedAtLoad = useRef(reduced);
  reducedAtLoad.current = reduced;
  useEffect(() => {
    setPlaying(false);
    update(reducedAtLoad.current ? durationMs : 0);
  }, [durationMs, update]);

  // Switching the preference pauses explicitly; nothing resumes without a Play.
  useEffect(() => {
    setPlaying(false);
  }, [reduced]);

  useEffect(() => {
    if (!playing || reduced) return;
    let raf = 0;
    last.current = null;
    const frame = (now: number) => {
      const prev = last.current ?? now;
      last.current = now;
      const next = Math.min(durationMs, tRef.current + (now - prev) * speed);
      update(next);
      if (next >= durationMs) setPlaying(false);
      else raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [playing, reduced, speed, durationMs, update]);

  const play = useCallback(() => {
    if (tRef.current >= durationMs) update(0);
    setPlaying(true);
  }, [durationMs, update]);
  const pause = useCallback(() => setPlaying(false), []);
  const seek = useCallback(
    (ms: number) => update(Math.max(0, Math.min(durationMs, ms))),
    [durationMs, update],
  );

  return {
    t,
    playing: playing && !reduced,
    speed,
    reduced,
    play,
    pause,
    seek,
    setSpeed,
  };
}
