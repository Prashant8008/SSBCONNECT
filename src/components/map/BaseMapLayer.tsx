import React, { useEffect } from 'react';
import { TileLayer, useMap } from 'react-leaflet';
import { getBasemapConfig } from '../../lib/mapTiles';

const basemap = getBasemapConfig();

/** Vector basemap, loaded on demand so MapLibre only downloads with a map. */
function VectorBaseMap({ styleUrl, attribution }: { styleUrl: string; attribution: string }) {
  const map = useMap();

  useEffect(() => {
    let cancelled = false;
    let layer: import('leaflet').Layer | null = null;

    map.attributionControl?.addAttribution(attribution);

    Promise.all([
      import('@maplibre/maplibre-gl-leaflet'),
      import('maplibre-gl/dist/maplibre-gl.css'),
    ])
      .then(([plugin]) => {
        if (cancelled) return;
        layer = plugin.maplibreGL({ style: styleUrl });
        layer.addTo(map);
      })
      .catch((err) => {
        console.error('Could not load the map basemap', err);
      });

    return () => {
      cancelled = true;
      map.attributionControl?.removeAttribution(attribution);
      if (layer) map.removeLayer(layer);
    };
  }, [map, styleUrl, attribution]);

  return null;
}

/** The app's basemap. Use this instead of a TileLayer pointing at OSM. */
export const BaseMapLayer: React.FC = () => {
  if (basemap.kind === 'raster') {
    return (
      <TileLayer
        url={basemap.url}
        attribution={basemap.attribution}
        subdomains={basemap.subdomains}
        maxZoom={basemap.maxZoom}
      />
    );
  }
  return <VectorBaseMap styleUrl={basemap.styleUrl} attribution={basemap.attribution} />;
};

export default BaseMapLayer;
