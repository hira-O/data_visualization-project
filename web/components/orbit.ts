"use client";
import * as satellite from "satellite.js";
import type { Fleet } from "@/lib/types";

// Builds SGP4 records from the element sets Python cleaned (same fields as CelesTrak OMM JSON).
export function buildSatrecs(F: Fleet) {
  const out: (satellite.SatRec | null)[] = new Array(F.name.length);
  for (let i = 0; i < F.name.length; i++) {
    try {
      out[i] = satellite.json2satrec({
        OBJECT_NAME: F.name[i], OBJECT_ID: F.id[i], EPOCH: F.epoch[i], MEAN_MOTION: F.n[i], ECCENTRICITY: F.e[i],
        INCLINATION: F.i[i], RA_OF_ASC_NODE: F.raan[i], ARG_OF_PERICENTER: F.argp[i], MEAN_ANOMALY: F.m[i],
        EPHEMERIS_TYPE: 0, CLASSIFICATION_TYPE: "U", NORAD_CAT_ID: F.norad[i], ELEMENT_SET_NO: F.elset[i],
        REV_AT_EPOCH: F.rev[i], BSTAR: F.bstar[i], MEAN_MOTION_DOT: F.ndot[i], MEAN_MOTION_DDOT: F.nddot[i],
      } as unknown as satellite.OMMJsonObject);
    } catch { out[i] = null; }
  }
  return out;
}

export function ecef(rec: satellite.SatRec, date: Date, gmst: number) {
  const pv = satellite.propagate(rec, date);
  const p = pv && pv.position;
  if (!p || typeof p === "boolean" || Number.isNaN(p.x)) return null;
  return satellite.eciToEcf(p, gmst);
}

export function geodetic(rec: satellite.SatRec, date: Date) {
  const pv = satellite.propagate(rec, date);
  const p = pv && pv.position;
  if (!p || typeof p === "boolean" || Number.isNaN(p.x)) return null;
  const g = satellite.eciToGeodetic(p, satellite.gstime(date));
  return { lon: satellite.degreesLong(g.longitude), lat: satellite.degreesLat(g.latitude), h: g.height };
}

export { satellite };

// SGP4 records for the whole fleet are built once and shared by the globe and the Pakistan map
let shared: { fleet: Fleet; recs: (satellite.SatRec | null)[] } | null = null;
export function fleetRecords(F: Fleet) {
  if (!shared || shared.fleet !== F) shared = { fleet: F, recs: buildSatrecs(F) };
  return shared.recs;
}

// one shared clock so the globe and the Pakistan map show the same instant.
// It starts in real time (speed 1). At speed 60 the positions are simulated, and the status line says so.
export const clock = { t: Date.now(), speed: 1, playing: true, last: typeof performance !== "undefined" ? performance.now() : 0 };

export function setSpeed(speed: number) {
  clock.speed = speed;
  if (speed === 1) { clock.t = Date.now(); clock.playing = true; } // back to real time means back to now
}

/** What the clock means, in words, for the status line under the globe and the Pakistan map. */
export function clockLabel(date: Date) {
  const when = `${date.toISOString().slice(0, 16).replace("T", " ")} UTC`;
  if (!clock.playing) return `Paused at ${when} · not current positions`;
  return clock.speed === 1 ? `Live · ${when} · real time` : `Simulated · ${clock.speed}× faster than real time · ${when} · not current positions`;
}
export function tick() {
  const now = performance.now();
  if (clock.playing) clock.t += (now - clock.last) * clock.speed;
  clock.last = now;
  return new Date(clock.t);
}
