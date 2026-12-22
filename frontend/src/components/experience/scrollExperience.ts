/**
 * Single authoritative GSAP ScrollTrigger master controller for VAIDH's
 * non-repeating particle transformation timeline.
 *
 * Strictly prevents duplicate ScrollTrigger instances across React StrictMode
 * double-mounts and guarantees monotonic forward/backward scroll sync.
 */

import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);

export interface CinemaSceneMeta {
  index: number;
  id: string;
  label: string;
  range: [number, number];
  jumpProgress: number;
}

export const CINEMA_SCENES: CinemaSceneMeta[] = [
  { index: 0, id: 'court', label: 'Court', range: [0.0, 0.30], jumpProgress: 0.23 },
  { index: 1, id: 'disperse', label: 'Disperse', range: [0.30, 0.44], jumpProgress: 0.39 },
  { index: 2, id: 'lady', label: 'Justice', range: [0.44, 0.74], jumpProgress: 0.61 },
  { index: 3, id: 'ashoka', label: 'Ashoka', range: [0.74, 0.90], jumpProgress: 0.87 },
  { index: 4, id: 'vaidh', label: 'VAIDH', range: [0.90, 1.01], jumpProgress: 0.98 },
];

export function getSceneForProgress(p: number): CinemaSceneMeta {
  return (
    CINEMA_SCENES.find((s) => p >= s.range[0] && p < s.range[1]) ||
    CINEMA_SCENES[CINEMA_SCENES.length - 1]
  );
}

const MASTER_TRIGGER_ID = 'vaidh-cinema-master';

export function attachCinemaScrollTrigger(
  triggerEl: HTMLElement,
  onProgress: (p: number) => void
): () => void {
  // Always kill any stale trigger before creating the single authoritative instance
  ScrollTrigger.getById(MASTER_TRIGGER_ID)?.kill();

  const trigger = ScrollTrigger.create({
    id: MASTER_TRIGGER_ID,
    trigger: triggerEl,
    start: 'top top',
    end: 'bottom bottom',
    scrub: 0.45,
    onUpdate: (self) => onProgress(self.progress),
  });

  onProgress(trigger.progress);

  return () => {
    trigger.kill();
  };
}
