"use client";
import { useEffect, useState } from "react";

// Dark is the default. Light mode keeps the same data colours (blue, orange, teal, amber, grey) and
// swaps the interface colours. Python's figures are built for dark, so in light mode every colour in a
// figure goes through LIGHT before drawing: text and grid colours, the land, and the "how many" scales,
// which run light to dark on a light page (the reverse of dark mode, so "more" always stands out).
export type Theme = "dark" | "light";

const LIGHT: Record<string, string> = {
  // text, grid and lines
  "#E7EEF8": "#0F1B2D", "#A3B3CA": "#3B4A63", "#7487A3": "#56667F", "#1B2A45": "#E1E7F0", "#1F3050": "#CBD5E3",
  "#2A3C5C": "#C3CDDB", "#14223A": "#E6EBF3", "#16243D": "#DCE4EF", "#1E2D47": "#E3E9F2", "#0B1528": "#FFFFFF",
  "#101B30": "#FFFFFF", "#070D1A": "#F3F6FB", "#3A4B68": "#B9C4D4", "#8A97AD": "#7C8AA2", "#07202A": "#FFFFFF",
  // accent and Pakistan, darker so they read on white
  "#3DD6F5": "#0A8FB0", "#3DDC84": "#0B7A3B",
  // land and globe
  "#16223A": "#DCE5F1", "#0B2141": "#B9D2F0", "#123565": "#DDEAFB", "#3E6FA8": "#5F86B8",
  // "how many" scales, light to dark
  "#0E1A30": "#EEF3FA", "#123A63": "#CFE0F5", "#1B64BE": "#8DB9EE", "#7FD8F2": "#1B64BE", "#E7F9FF": "#0B3A75",
  "#0D3B3A": "#CDEFE7", "#0B6B5E": "#7FD6C2", "#6FE3C8": "#0B6B5E", "#E6FFF8": "#064E43",
  // bivariate map: low and low light, high and high dark (Stevens palette)
  "#2A3550": "#E8E8EE", "#2E6E86": "#ACE4E4", "#2BB3C9": "#5AC8C8", "#6A3F80": "#DFB0D6", "#5E6E99": "#A5ADD3",
  "#5BB0D6": "#5698B9", "#B04A9E": "#BE64AC", "#A27CC0": "#8C62AA", "#E2E6F4": "#3B4994",
};
const LIGHT_RGBA: [RegExp, string][] = [
  [/rgba\(61,\s*214,\s*245,/g, "rgba(10,143,176,"], [/rgba\(61,\s*220,\s*132,/g, "rgba(11,122,59,"], [/rgba\(7,\s*13,\s*26,/g, "rgba(255,255,255,"],
];
const KEYS = new Map(Object.entries(LIGHT).map(([k, v]) => [k.toLowerCase(), v]));

export function themeColour(c: string, theme: Theme): string {
  if (theme === "dark" || typeof c !== "string") return c;
  const hit = KEYS.get(c.toLowerCase());
  if (hit) return hit;
  let out = c;
  for (const [re, to] of LIGHT_RGBA) out = out.replace(re, to);
  return out;
}

/** A copy of a figure (or any JSON) with its colours swapped for the theme. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function themed<T = any>(value: T, theme: Theme): T {
  if (theme === "dark") return value;
  const walk = (v: unknown): unknown => {
    if (typeof v === "string") return v.startsWith("#") || v.startsWith("rgba") ? themeColour(v, theme) : v;
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)]));
    return v;
  };
  return walk(value) as T;
}

function read(): Theme {
  if (typeof document === "undefined") return "dark";
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}

export function setTheme(t: Theme) {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem("poc-theme", t); } catch { /* storage can be blocked; the choice then lasts for this visit */ }
  window.dispatchEvent(new Event("themechange"));
}

export function initTheme() {
  let t: Theme = "dark";
  try { if (localStorage.getItem("poc-theme") === "light") t = "light"; } catch { /* ignore */ }
  document.documentElement.dataset.theme = t;
}

export function useTheme(): Theme {
  const [t, setT] = useState<Theme>(read);
  useEffect(() => {
    const on = () => setT(read());
    on();
    window.addEventListener("themechange", on);
    return () => window.removeEventListener("themechange", on);
  }, []);
  return t;
}
