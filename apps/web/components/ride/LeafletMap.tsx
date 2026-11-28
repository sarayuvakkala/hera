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

    const route = MOCK_ROUTE.map((p) => [p.lat, p.lng] as L.LatLngTuple);
    L.polyline(route, { color: "#000", weight: 9, opacity: 0.35 }).addTo(m);
    L.polyline(route, { color: rose, weight: 5, lineCap: "round" }).addTo(m);
    L.circleMarker([DESTINATION.position.lat, DESTINATION.position.lng], { radius: 8, color: "#000", weight: 2, fillColor: leaf, fillOpacity: 1 })
      .bindTooltip(DESTINATION.name, { permanent: true, direction: "top", offset: [0, -8], className: "hera-tip" })
      .addTo(m);
    trail.current = L.polyline([], { color: signal, weight: 5, dashArray: "2 9", lineCap: "round" }).addTo(m);
    marker.current = L.circleMarker(route[0] as L.LatLngTuple, { radius: 9, color: "#000", weight: 3, fillColor: "#fff", fillOpacity: 1 }).addTo(m);
    m.fitBounds(L.latLngBounds(route), { padding: [22, 22] });
    map.current = m;

    return () => {
      m.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    const { position, offRoute } = snap;
    marker.current?.setLatLng([position.lat, position.lng]);
    trail.current?.setLatLngs(offRoute.map((p) => [p.lat, p.lng] as L.LatLngTuple));
    if (offRoute.length > 1 && map.current && !map.current.getBounds().contains([position.lat, position.lng])) {
      map.current.panTo([position.lat, position.lng], { animate: true, duration: 0.6 });
    }
    // Real GPS: keep both her position and the destination in view.
    if (snap.mode === "live" && map.current && !map.current.getBounds().contains([position.lat, position.lng])) {
      map.current.fitBounds(
        L.latLngBounds([
          [position.lat, position.lng],
          [DESTINATION.position.lat, DESTINATION.position.lng],
        ]),
        { padding: [26, 26], maxZoom: 16, animate: true },
      );
    }
  }, [snap]);

  return <div ref={el} className="size-full" />;
}
