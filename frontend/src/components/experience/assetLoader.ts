/**
 * WebGL capability detection, adaptive quality tiers, and safe disposal helpers
 * for VAIDH's persistent 3D particle morphing canvas.
 */

export type QualityTier = 'HIGH' | 'BALANCED' | 'LOW';

export interface QualityPreset {
  tier: QualityTier;
  particleCount: number;
  pointSize: number;
  maxPixelRatio: number;
  label: string;
  description: string;
}

export const QUALITY_PRESETS: Record<QualityTier, QualityPreset> = {
  HIGH: {
    tier: 'HIGH',
    particleCount: 46000,
    pointSize: 3.1,
    maxPixelRatio: 1.75,
    label: 'High',
    description: '46,000 surface-sampled particles',
  },
  BALANCED: {
    tier: 'BALANCED',
    particleCount: 24000,
    pointSize: 3.8,
    maxPixelRatio: 1.5,
    label: 'Balanced',
    description: '24,000 surface-sampled particles',
  },
  LOW: {
    tier: 'LOW',
    particleCount: 10000,
    pointSize: 4.8,
    maxPixelRatio: 1.25,
    label: 'Low',
    description: '10,000 lightweight particles',
  },
};

export function detectWebGLSupport(): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') return false;
  try {
    const canvas = document.createElement('canvas');
    const gl =
      canvas.getContext('webgl2') ||
      canvas.getContext('webgl') ||
      canvas.getContext('experimental-webgl');
    return Boolean(gl);
  } catch {
    return false;
  }
}

export function detectPrefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function detectDefaultQuality(): QualityTier {
  if (typeof window === 'undefined') return 'BALANCED';
  const w = window.innerWidth;
  const isCoarse = window.matchMedia?.('(pointer: coarse)').matches ?? false;
  const mem = (navigator as Navigator & { deviceMemory?: number }).deviceMemory;
  const cores = navigator.hardwareConcurrency || 4;

  if (w < 640 || isCoarse) return 'LOW';
  if (w < 1024 || (mem && mem <= 4) || cores <= 4) return 'BALANCED';
  return 'HIGH';
}
