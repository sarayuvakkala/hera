"use client";

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import type { LatLng } from "@/lib/contract";

/**
 * A small map kit on MapLibre GL, shaped like the mapcn map component on 21st.dev
 * (<Map>, <MapMarker>, <MapLine>), written for Hera. Vector tiles from CARTO's free
 * "dark matter" basemap, re-coloured on load into Hera's wine and crimson.
 */

const STYLE_URL = "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";

/** Required credit for the tiles and the map data. */
export const MAP_CREDIT = [
  { label: "© OpenStreetMap", href: "https://www.openstreetmap.org/copyright" },
  { label: "© CARTO", href: "https://carto.com/attributions" },
] as const;

const MapContext = createContext<maplibregl.Map | null>(null);

export function useMap(): maplibregl.Map | null {
  return useContext(MapContext);
}

export const toLngLat = (p: LatLng): [number, number] => [p.lng, p.lat];

/** Re-colour CARTO dark matter into the brand: wine land, deep berry water, crimson roads, peach labels. */
function tint(m: maplibregl.Map) {
  const paint = (id: string, prop: string, value: unknown) => {
    try {
      m.setPaintProperty(id, prop, value);
    } catch {
      // A layer the style doesn't have (style versions change): leave it as it is.
    }
  };
  for (const layer of m.getStyle().layers ?? []) {
    const id = layer.id;
    if (layer.type === "background") paint(id, "background-color", "#1a050d");
    else if (layer.type === "fill") {
      if (id.startsWith("water")) paint(id, "fill-color", "#2d0a1a");
      else if (id.startsWith("building")) paint(id, "fill-color", "#2a0a16");
      else if (id.startsWith("park")) paint(id, "fill-color", "#1d0c12");
      else paint(id, "fill-color", "#200710");
    } else if (layer.type === "line") {
      if (id.includes("_case")) paint(id, "line-color", "#13030a");
      else if (/^(road|bridge|tunnel)_(pri|sec|trunk|mot)/.test(id)) paint(id, "line-color", "#6a1d36");
      else if (/^(road|bridge|tunnel)_/.test(id)) paint(id, "line-color", "#431222");
      else if (id.startsWith("waterway")) paint(id, "line-color", "#2d0a1a");
      else if (id.startsWith("boundary")) paint(id, "line-color", "#5c1f35");
      else if (id.includes("rail")) paint(id, "line-color", "#3a0f1f");
    } else if (layer.type === "symbol") {
      paint(id, "text-color", id.startsWith("road") ? "rgba(254,229,202,0.42)" : "rgba(254,229,202,0.66)");
      paint(id, "text-halo-color", "#1a050d");
    }
  }
}

export interface HeraMapProps {
  center: LatLng;
  zoom?: number;
  className?: string;
  children?: ReactNode;
  /** Called once the map is ready to move (fit bounds, follow her). */
  onReady?: (map: maplibregl.Map) => void;
}

export function HeraMap({ center, zoom = 13.5, className, children, onReady }: HeraMapProps) {
  const el = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<maplibregl.Map | null>(null);
  const initial = useRef({ center, zoom, onReady });

  useEffect(() => {
    if (!el.current) return;
    const { center: c, zoom: z } = initial.current;
    const m = new maplibregl.Map({
      container: el.current,
      style: STYLE_URL,
      center: toLngLat(c),
      zoom: z,
      attributionControl: false, // shown by the caller where the floating UI doesn't cover it (see MAP_CREDIT)
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
      fadeDuration: 150,
    });
    m.touchZoomRotate.disableRotation();
    let ready = false;
    m.on("load", () => {
      tint(m);
      ready = true;
      setMap(m);
      initial.current.onReady?.(m);
    });
    // Tiles offline: still hand out the map so markers and lines can draw over the wine background.
    const fallback = window.setTimeout(() => {
      if (!ready) setMap(m);
    }, 6000);
    return () => {
      window.clearTimeout(fallback);
      setMap(null);
      m.remove();
    };
  }, []);

  return (
    <div className={className}>
      <div ref={el} className="hera-map size-full" />
      <MapContext.Provider value={map}>{map && children}</MapContext.Provider>
    </div>
  );
}

/** A React element pinned to a place on the map (rendered through a portal into the marker). */
export function MapMarker({ position, children, z = 1, label }: { position: LatLng; children: ReactNode; z?: number; label?: string }) {
  const map = useMap();
  const [el] = useState(() => {
    if (typeof document === "undefined") return null;
    const div = document.createElement("div");
    div.style.zIndex = String(z);
    if (label) div.setAttribute("aria-label", label);
    return div;
  });
  const marker = useRef<maplibregl.Marker | null>(null);

  useEffect(() => {
    if (!map || !el) return;
    const mk = new maplibregl.Marker({ element: el, anchor: "center" }).setLngLat(toLngLat(position)).addTo(map);
    // MapLibre makes the wrapper a focusable "button"; the pin inside is the real control.
    el.removeAttribute("role");
    el.removeAttribute("tabindex");
    if (label) el.setAttribute("aria-label", label);
    else el.removeAttribute("aria-label");
    marker.current = mk;
    return () => {
      mk.remove();
      marker.current = null;
    };
    // The marker is created once; position updates below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, el]);

  useEffect(() => {
    marker.current?.setLngLat(toLngLat(position));
  }, [position]);

  return el ? createPortal(children, el) : null;
}

export interface MapLineProps {
  id: string;
  points: LatLng[];
  color: string;
  width?: number;
  dashed?: boolean;
  /** A dark outline under the line so it reads on any tile. */
  casing?: boolean;
}

/** A polyline as a GeoJSON source + layer(s). Updating `points` just swaps the data. */
export function MapLine({ id, points, color, width = 5, dashed = false, casing = false }: MapLineProps) {
  const map = useMap();

  useEffect(() => {
    if (!map) return;
    const add = () => {
      if (map.getSource(id)) return;
      map.addSource(id, { type: "geojson", data: lineData(points) });
      if (casing) {
        map.addLayer({
          id: `${id}-casing`,
          type: "line",
          source: id,
          layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": "#000", "line-opacity": 0.45, "line-width": width + 5 },
        });
      }
      map.addLayer({
        id,
        type: "line",
        source: id,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": color, "line-width": width, ...(dashed ? { "line-dasharray": [0.4, 2] } : {}) },
      });
    };
    if (map.isStyleLoaded()) add();
    else map.once("load", add);
    return () => {
      try {
        if (map.getLayer(id)) map.removeLayer(id);
        if (map.getLayer(`${id}-casing`)) map.removeLayer(`${id}-casing`);
        if (map.getSource(id)) map.removeSource(id);
      } catch {
        // The map is already gone.
      }
    };
    // Re-created only when its look changes; points update below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, id, color, width, dashed, casing]);

  useEffect(() => {
    const src = map?.getSource(id) as maplibregl.GeoJSONSource | undefined;
    src?.setData(lineData(points));
  }, [map, id, points]);

  return null;
}

type LineFeature = { type: "Feature"; properties: Record<string, never>; geometry: { type: "LineString"; coordinates: [number, number][] } };

function lineData(points: LatLng[]): LineFeature {
  return { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: points.map(toLngLat) } };
}

/** Bounds around a set of points, for fitBounds. */
export function boundsOf(points: LatLng[]): maplibregl.LngLatBounds | null {
  if (points.length === 0) return null;
  const b = new maplibregl.LngLatBounds(toLngLat(points[0] as LatLng), toLngLat(points[0] as LatLng));
  for (const p of points) b.extend(toLngLat(p));
  return b;
}
