"use client";

import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import type maplibregl from "maplibre-gl";
import { motion } from "motion/react";
import { Eye, EyeOff, LocateFixed } from "lucide-react";
import { HeraMap, MAP_CREDIT, MapLine, MapMarker, boundsOf, toLngLat } from "@/components/map/HeraMap";
import { HerDot, PlacePin } from "@/components/map/MapPins";
import { DEMO_HOMES, fallbackPolice, nearbyPolice, type Home, type Place } from "@/lib/places";
import { usePrefs } from "@/lib/prefs";
import { useProfile } from "@/lib/profile";
import { useEngine } from "@/lib/ride/engine";
import { useRide } from "@/lib/ride/RideProvider";
import { DESTINATION, MOCK_ROUTE } from "@/lib/ride/route-sim";
import { springPop } from "@/lib/motion";

export interface RideMapProps {
  /** "idle": the home screen's map, calm and dimmed. "ride": the live map under a ride. */
  variant: "idle" | "ride";
  /** Screen space taken by floating UI, so the camera keeps her and the route in the clear part. */
  insets: { top: number; bottom: number };
}

const ROSE = "#ff6464";
const MUSTARD = "#ecd06f";
const RETRY_MS = 15_000;
const MIN_RIDE_ZOOM = 12.2;
/** At least this much map height stays clear between the header and the shelf when framing. */
const MIN_CLEAR = 150;

type Padding = { top: number; bottom: number; left: number; right: number };

/** Shrink the top/bottom padding when the floating UI leaves too little map, so framing still works. */
function fitPadding(p: Padding, height: number): Padding {
  const clear = height - p.top - p.bottom;
  if (clear >= MIN_CLEAR || p.top + p.bottom <= 0) return p;
  const k = Math.max(0, (height - MIN_CLEAR) / (p.top + p.bottom));
  return { ...p, top: Math.round(p.top * k), bottom: Math.round(p.bottom * k) };
}

/**
 * The full-screen map, Uber/Rapido style: where she is, the route, the police stations near her and
 * her friends' homes. It reads `useRide()` for the mode only, never the Alert log.
 */
export default function RideMapInner({ variant, insets }: RideMapProps) {
  const { sim } = useEngine();
  const ride = useRide();
  const { profile } = useProfile();
  const { homes: savedHomes } = usePrefs();
  const snap = useSyncExternalStore(sim.subscribe, sim.getSnapshot, sim.getSnapshot);
  const map = useRef<maplibregl.Map | null>(null);
  const [showPlaces, setShowPlaces] = useState(true);
  const [livePolice, setLivePolice] = useState<Place[] | null>(null);
  const lastFailedAt = useRef(0);

  const live = snap.mode === "live";
  const onRide = variant === "ride";
  // The route is the demo's (and a live ride without GPS follows it); the home screen shows just her streets.
  const showRoute = onRide && !live;
  const demoish = ride.mode === "demo" || (!onRide && !profile);
  const homes: Home[] = savedHomes.length > 0 ? savedHomes : demoish ? DEMO_HOMES : [];

  // Police near her: live lookups only on a live ride; the demo and the home screen use the fixed stations.
  const liveLookup = onRide && ride.mode === "live";
  useEffect(() => {
    if (!liveLookup) return;
    if (Date.now() - lastFailedAt.current < RETRY_MS) return;
    let alive = true;
    void nearbyPolice(snap.position).then((r) => {
      if (!alive) return;
      if (r.source === "fallback") lastFailedAt.current = Date.now();
      setLivePolice(r.places);
    });
    return () => {
      alive = false;
    };
  }, [liveLookup, snap.position]);
  const fixedPolice = useMemo(() => fallbackPolice(snap.position), [snap.position]);
  const police = liveLookup && livePolice ? livePolice : fixedPolice;

  const padding = useMemo(() => ({ top: insets.top + 24, bottom: insets.bottom + 24, left: 36, right: 36 }), [insets.top, insets.bottom]);
  const paddingRef = useRef(padding);
  const onRideRef = useRef(onRide);
  useEffect(() => {
    paddingRef.current = padding;
    onRideRef.current = onRide;
  }, [padding, onRide]);

  /** Put the whole picture in view: her and the route (demo), or her street (live). */
  const frame = useCallback(
    (animate: boolean) => {
      const m = map.current;
      if (!m) return;
      const pad = fitPadding(paddingRef.current, m.getContainer().clientHeight);
      if (sim.getSnapshot().mode === "live" || !onRideRef.current) {
        m.easeTo({ center: toLngLat(sim.getSnapshot().position), zoom: onRideRef.current ? 15 : 14, padding: pad, duration: animate ? 700 : 0 });
        return;
      }
      const b = boundsOf([...MOCK_ROUTE, sim.getSnapshot().position]);
      const cam = b ? m.cameraForBounds(b, { padding: pad, maxZoom: 15 }) : undefined;
      // Never zoom out to the whole state just because a check-in made the clear area small.
      if (cam) m.easeTo({ ...cam, zoom: Math.max(MIN_RIDE_ZOOM, cam.zoom ?? MIN_RIDE_ZOOM), padding: pad, duration: animate ? 700 : 0 });
    },
    [sim],
  );

  // Reframe when the ride starts or ends, when the shelf changes size, and when GPS takes over.
  useEffect(() => {
    frame(true);
  }, [frame, variant, live, padding]);

  // Follow her: if she drifts out of the clear part of the screen, glide back to her.
  useEffect(() => {
    const m = map.current;
    if (!m || !onRide) return;
    const pt = m.project(toLngLat(snap.position));
    const { clientWidth: w, clientHeight: h } = m.getContainer();
    const pad = fitPadding(paddingRef.current, h);
    const inside = pt.x > pad.left && pt.x < w - pad.right && pt.y > pad.top && pt.y < h - pad.bottom;
    if (!inside) m.easeTo({ center: toLngLat(snap.position), padding: pad, duration: 600 });
  }, [onRide, snap.position]);

  const route = useMemo(() => MOCK_ROUTE, []);
  const trail = snap.offRoute;

  return (
    <div className="absolute inset-0 isolate overflow-hidden">
      <HeraMap
        center={snap.position}
        zoom={13.4}
        className="absolute inset-0"
        onReady={(m) => {
          map.current = m;
          frame(false);
        }}
      >
        {showRoute && <MapLine id="route" points={route} color={ROSE} width={5} casing />}
        {trail.length > 1 && <MapLine id="trail" points={trail} color={MUSTARD} width={5} dashed />}
        {showPlaces &&
          police.map((p, i) => (
            <MapMarker key={p.id} position={p.position} z={2} label={p.name}>
              <PlacePin kind="police" name={p.name} delay={0.05 * i} />
            </MapMarker>
          ))}
        {showPlaces &&
          homes.map((h, i) => (
            <MapMarker key={h.id} position={h.position} z={3} label={`${h.label}'s home`}>
              <PlacePin kind="home" name={`${h.label}'s home, ${h.name}`} tag={h.label} delay={0.2 + 0.05 * i} />
            </MapMarker>
          ))}
        {showRoute && (
          <MapMarker position={DESTINATION.position} z={4} label={DESTINATION.name}>
            <PlacePin kind="destination" name={DESTINATION.name} tag="Indiranagar Metro" />
          </MapMarker>
        )}
        <MapMarker position={snap.position} z={5}>
          <HerDot />
        </MapMarker>
      </HeraMap>

      {/* The home screen keeps the map calm behind its words. */}
      {!onRide && <div aria-hidden className="pointer-events-none absolute inset-0 bg-[linear-gradient(180deg,rgba(31,7,16,0.82)_0%,rgba(31,7,16,0.35)_38%,rgba(31,7,16,0.55)_62%,rgba(31,7,16,0.96)_100%)]" />}

      <p className="absolute left-3 z-10 flex gap-1.5 text-[0.62rem] text-peach/55" style={{ bottom: insets.bottom + 4 }}>
        {MAP_CREDIT.map((c) => (
          <a key={c.href} href={c.href} target="_blank" rel="noreferrer" className="rounded bg-wine/60 px-1 hover:text-peach">
            {c.label}
          </a>
        ))}
      </p>

      {onRide && (
        <div className="absolute right-3 z-10 flex flex-col gap-2" style={{ bottom: insets.bottom + 12 }}>
          <MapButton label={showPlaces ? "Hide police and homes" : "Show police and homes"} onClick={() => setShowPlaces((v) => !v)}>
            {showPlaces ? <Eye aria-hidden className="size-5" /> : <EyeOff aria-hidden className="size-5" />}
          </MapButton>
          <MapButton label="Back to you" onClick={() => frame(true)}>
            <LocateFixed aria-hidden className="size-5" />
          </MapButton>
        </div>
      )}
    </div>
  );
}

function MapButton({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return (
    <motion.button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      whileTap={{ scale: 0.86, rotate: -8 }}
      whileHover={{ scale: 1.06 }}
      transition={springPop}
      className="grid size-11 place-items-center rounded-full bg-wine/80 text-peach shadow-[0_10px_24px_-10px_rgba(0,0,0,0.8)] ring-1 ring-peach/25 backdrop-blur-md"
    >
      {children}
    </motion.button>
  );
}

