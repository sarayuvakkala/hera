"use client";

import { useEffect, useRef, useSyncExternalStore } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import type { RouteSim } from "@/lib/ride/route-sim";
import { DESTINATION, MOCK_ROUTE } from "@/lib/ride/route-sim";

const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || undefined;

/**
 * Leaflet + OpenStreetMap strip. Planned route in auto yellow; if the auto leaves it, the
 * off-route trail is drawn in signal orange. Only this component re-renders on GPS ticks.
 */
export default function LeafletMap({ sim }: { sim: RouteSim }) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const marker = useRef<L.CircleMarker | null>(null);
  const trail = useRef<L.Polyline | null>(null);
  const demoLayer = useRef<L.LayerGroup | null>(null);
  const followed = useRef(false);
  const snap = useSyncExternalStore(sim.subscribe, sim.getSnapshot, sim.getSnapshot);

  useEffect(() => {
    if (!el.current || map.current) return;
    const rose = css("--color-rose") ?? "#f2547d";
    const leaf = css("--color-leaf") ?? "#34a66e";
    const signal = css("--color-signal") ?? "#ff6a3d";

    const m = L.map(el.current, {
      zoomControl: false,
      attributionControl: true,
      dragging: true,
      scrollWheelZoom: false,
    });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "© OpenStreetMap",
      className: "hera-tiles",
    }).addTo(m);

    // The demo route and its fixed destination. Only drawn for the demo ride: with a real location they would
    // be a map of Bengaluru under a rider who may be in another city.
    const route = MOCK_ROUTE.map((p) => [p.lat, p.lng] as L.LatLngTuple);
    m.fitBounds(L.latLngBounds(route), { padding: [22, 22] }); // the map needs a view before any layer is drawn on it
    demoLayer.current = L.layerGroup([
      L.polyline(route, { color: "#000", weight: 9, opacity: 0.35 }),
      L.polyline(route, { color: rose, weight: 5, lineCap: "round" }),
      L.circleMarker([DESTINATION.position.lat, DESTINATION.position.lng], { radius: 8, color: "#000", weight: 2, fillColor: leaf, fillOpacity: 1 }).bindTooltip(
        DESTINATION.name,
        { permanent: true, direction: "right", offset: [10, 0], className: "hera-tip" }, // beside the pin: above it the strip is too short
      ),
    ]).addTo(m);
    trail.current = L.polyline([], { color: signal, weight: 5, dashArray: "2 9", lineCap: "round" }).addTo(m);
    marker.current = L.circleMarker(route[0] as L.LatLngTuple, { radius: 9, color: "#000", weight: 3, fillColor: "#fff", fillOpacity: 1 }).addTo(m);
    map.current = m;

    return () => {
      m.remove();
      map.current = null;
      demoLayer.current = null;
      followed.current = false;
    };
  }, []);

  useEffect(() => {
    const m = map.current;
    if (!m) return;
    const { position, offRoute } = snap;
    marker.current?.setLatLng([position.lat, position.lng]);
    trail.current?.setLatLngs(offRoute.map((p) => [p.lat, p.lng] as L.LatLngTuple));

    if (snap.mode === "live") {
      // Real location: a close street map around her, following her. Not the demo route.
      if (demoLayer.current && m.hasLayer(demoLayer.current)) m.removeLayer(demoLayer.current);
      if (!followed.current) {
        m.setView([position.lat, position.lng], 15, { animate: false });
        followed.current = true;
      } else if (!m.getBounds().pad(-0.3).contains([position.lat, position.lng])) {
        m.panTo([position.lat, position.lng], { animate: true, duration: 0.6 });
      }
      return;
    }
    if (offRoute.length > 1 && !m.getBounds().contains([position.lat, position.lng])) {
      m.panTo([position.lat, position.lng], { animate: true, duration: 0.6 });
    }
  }, [snap]);

  return <div ref={el} className="size-full" />;
}
