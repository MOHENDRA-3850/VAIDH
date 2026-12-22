/**
 * Scroll-linked camera choreography across all five non-overlapping stages.
 * When interactive orbit mode is active (Supreme Court hold or Lady Justice hold),
 * user yaw/pitch/zoom smoothly orbits the sculpture without fighting page scroll.
 */

import * as THREE from 'three';

export interface CameraTargetState {
  position: THREE.Vector3;
  lookAt: THREE.Vector3;
}

export interface OrbitState {
  yaw: number;   // radians horizontal orbit around lookAt
  pitch: number; // radians vertical elevation offset (clamped)
  zoom: number;  // distance multiplier (clamped)
}

function smoothRange(a: number, b: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
}

export function isInteractiveOrbitStage(p: number): boolean {
  return (p >= 0.16 && p <= 0.30) || (p >= 0.56 && p <= 0.66);
}

export function computeCameraState(
  p: number,
  aspect: number,
  orbit: OrbitState
): CameraTargetState {
  const isPortrait = aspect < 0.85;
  const distBoost = isPortrait ? 1.72 : aspect < 1.15 ? 1.24 : 1.05;

  // Stage A — Opening clean ring & Supreme Court hold
  const courtPos = new THREE.Vector3(isPortrait ? 0.35 : 0.30, isPortrait ? 0.45 : 0.80, 9.2 * distBoost);
  const courtLook = new THREE.Vector3(isPortrait ? 0 : -1.42, isPortrait ? -1.40 : -0.12, 0);

  // Stage B — Cohesive transition ribbon
  const dispersePos = new THREE.Vector3(-0.75, 0.72, 9.4 * distBoost);
  const disperseLook = new THREE.Vector3(isPortrait ? 0 : -1.15, isPortrait ? -1.25 : -0.05, 0);

  // Stage C — Upright Lady Justice hold
  const ladyPos = new THREE.Vector3(isPortrait ? 0.0 : -0.25, isPortrait ? 0.25 : 0.28, 8.0 * distBoost);
  const ladyLook = new THREE.Vector3(isPortrait ? 0 : -1.20, isPortrait ? -1.35 : -0.05, 0);

  // Stage D — Pure flat front-facing view for EXACT 2D Ashoka Lion Capital dot-art (zero skew!)
  const ashokaPos = new THREE.Vector3(0.0, 0.0, (isPortrait ? 9.1 : 7.35) * distBoost);
  const ashokaLook = new THREE.Vector3(isPortrait ? 0.35 : -1.20, isPortrait ? -2.35 : 0.0, 0);

  // Stage E — Centered frontal view of geometric VAIDH emblem
  const vaidhPos = new THREE.Vector3(isPortrait ? 0.0 : -0.15, 0.10, 8.2 * distBoost);
  const vaidhLook = new THREE.Vector3(isPortrait ? 0 : -1.18, isPortrait ? -1.25 : 0.0, 0);

  const wDisperse = smoothRange(0.28, 0.42, p);
  const wLady = smoothRange(0.42, 0.54, p);
  const wAshoka = smoothRange(0.68, 0.78, p);
  const wVaidh = smoothRange(0.89, 0.96, p);

  const pos = new THREE.Vector3().copy(courtPos);
  const look = new THREE.Vector3().copy(courtLook);

  pos.lerp(dispersePos, wDisperse);
  look.lerp(disperseLook, wDisperse);

  pos.lerp(ladyPos, wLady);
  look.lerp(ladyLook, wLady);

  pos.lerp(ashokaPos, wAshoka);
  look.lerp(ashokaLook, wAshoka);

  pos.lerp(vaidhPos, wVaidh);
  look.lerp(vaidhLook, wVaidh);

  // Apply interactive user orbit around the sculpture center ONLY (model stays centered!)
  const offset = new THREE.Vector3().subVectors(pos, look);
  const baseDist = offset.length();
  const baseYaw = Math.atan2(offset.x, offset.z);
  const basePitch = Math.asin(Math.max(-0.98, Math.min(0.98, offset.y / Math.max(0.001, baseDist))));

  const finalYaw = baseYaw + orbit.yaw;
  const finalPitch = Math.max(-0.46, Math.min(0.58, basePitch + orbit.pitch));
  const finalDist = Math.max(4.4, Math.min(18.0, baseDist * orbit.zoom));

  const cp = Math.cos(finalPitch);
  pos.set(
    look.x + Math.sin(finalYaw) * cp * finalDist,
    look.y + Math.sin(finalPitch) * finalDist,
    look.z + Math.cos(finalYaw) * cp * finalDist
  );

  // Keep flat 2D Ashoka perfectly perpendicular (look.x stays matched horizontally)
  if (p >= 0.74 && p <= 0.90) {
    pos.x = look.x;
    pos.y = look.y;
    pos.z = finalDist;
  }

  return { position: pos, lookAt: look };
}
