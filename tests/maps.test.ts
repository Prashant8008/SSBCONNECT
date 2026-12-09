import { describe, expect, it } from 'vitest';
import { getBasemapConfig, DEFAULT_VECTOR_STYLE_URL } from '../src/lib/mapTiles';
import { routeDistance, splitSegments, haversine, TrackPoint } from '../src/lib/geo';

describe('basemap config', () => {
  it('defaults to keyless OpenFreeMap with OSM attribution', () => {
    const cfg = getBasemapConfig({});
    expect(cfg.kind).toBe('vector');
    if (cfg.kind === 'vector') expect(cfg.styleUrl).toBe(DEFAULT_VECTOR_STYLE_URL);
    expect(cfg.attribution).toContain('OpenStreetMap');
  });

  it('uses a raster provider from env', () => {
    const cfg = getBasemapConfig({
      VITE_MAP_TILE_URL: 'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png?key=k',
      VITE_MAP_TILE_ATTRIBUTION: '© OSM © CARTO',
    });
    expect(cfg).toMatchObject({ kind: 'raster', attribution: '© OSM © CARTO', subdomains: 'abcd' });
  });

  it('never uses the blocked OSM tile servers', () => {
    const cfg = getBasemapConfig({ VITE_MAP_TILE_URL: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png' });
    expect(cfg.kind).toBe('vector');
  });
});

describe('route distance across a pause', () => {
  const a: TrackPoint = { lat: 30.0, lng: 78.0, timestamp: 0 };
  const b: TrackPoint = { lat: 30.001, lng: 78.0, timestamp: 1 };
  const c: TrackPoint = { lat: 30.01, lng: 78.0, timestamp: 2, segmentStart: true };
  const d: TrackPoint = { lat: 30.011, lng: 78.0, timestamp: 3 };

  it('does not count the gap walked while paused', () => {
    expect(routeDistance([a, b, c, d])).toBeCloseTo(haversine(a, b) + haversine(c, d), 5);
    expect(splitSegments([a, b, c, d])).toEqual([[a, b], [c, d]]);
  });
});
