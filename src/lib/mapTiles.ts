/**
 * Basemap settings shared by every Leaflet map in the app.
 *
 * Default: OpenFreeMap vector tiles (https://openfreemap.org). They need no
 * API key or account and allow commercial use; the only requirement is
 * visible OpenStreetMap attribution. The public tile.openstreetmap.org
 * servers must not be used here: OSM blocks apps like this one with a
 * "403 Access blocked" tile under its tile usage policy.
 *
 * Override at build time with a raster XYZ provider, for example CARTO with
 * a free key from https://carto.com/basemaps/apikey :
 *   VITE_MAP_TILE_URL=https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png?key=YOUR_KEY
 *   VITE_MAP_TILE_ATTRIBUTION=&copy; OpenStreetMap contributors &copy; CARTO
 */

const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';

export const DEFAULT_VECTOR_STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty';

export type BasemapConfig =
  | { kind: 'vector'; styleUrl: string; attribution: string }
  | { kind: 'raster'; url: string; attribution: string; subdomains: string; maxZoom: number };

function clean(value: string | undefined): string {
  return (value ?? '').trim();
}

export function getBasemapConfig(env: Record<string, string | undefined> = import.meta.env): BasemapConfig {
  const rasterUrl = clean(env.VITE_MAP_TILE_URL);
  const attribution = clean(env.VITE_MAP_TILE_ATTRIBUTION);

  if (rasterUrl) {
    if (/(^|\/\/|\.)tile\.openstreetmap\.org/i.test(rasterUrl)) {
      console.warn('VITE_MAP_TILE_URL points at tile.openstreetmap.org, which blocks this app. Using the default basemap.');
    } else {
      return {
        kind: 'raster',
        url: rasterUrl,
        attribution: attribution || OSM_ATTRIBUTION,
        subdomains: clean(env.VITE_MAP_TILE_SUBDOMAINS) || 'abcd',
        maxZoom: Number(env.VITE_MAP_TILE_MAX_ZOOM) || 19,
      };
    }
  }

  return {
    kind: 'vector',
    styleUrl: clean(env.VITE_MAP_STYLE_URL) || DEFAULT_VECTOR_STYLE_URL,
    attribution:
      attribution ||
      `<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> ${OSM_ATTRIBUTION}`,
  };
}
