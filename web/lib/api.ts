// Where the Python output comes from.
// NEXT_PUBLIC_API_URL set  -> the live FastAPI service (e.g. http://localhost:8000/api)
// not set                  -> the same responses exported by `python -m backend.export_static` into public/api
const LIVE = process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "");

export function apiUrl(path: string): string {
  const clean = path.replace(/^\//, "");
  return LIVE ? `${LIVE}/${clean}` : `api/${clean}.json`;
}

const cache = new Map<string, Promise<unknown>>();

export function getJSON<T>(path: string): Promise<T> {
  if (!cache.has(path)) {
    cache.set(path, fetch(apiUrl(path)).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    }).catch((e) => { cache.delete(path); throw e; }));
  }
  return cache.get(path) as Promise<T>;
}
