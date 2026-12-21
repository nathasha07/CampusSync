import { useEffect } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";

const OSM_TILE_URL =
  import.meta.env.VITE_OSM_TILE_URL || "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";

function makePinIcon(label: string, colorHex: string) {
  return L.divIcon({
    className: "campussync-map-pin",
    html: `<div style="background:${colorHex};color:#fff;width:26px;height:26px;border-radius:9999px;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,0.35);">${label}</div>`,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });
}

const PICKUP_ICON = makePinIcon("P", "#059669");
const DEST_ICON = makePinIcon("D", "#e11d48");
const PASSENGER_ICON = makePinIcon("S", "#7c3aed");

function MapClickListener({ onMapClick }: { onMapClick?: (lat: number, lng: number) => void }) {
  useMapEvents({
    click(e) {
      onMapClick?.(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
    },
  });
  return null;
}

/** Automatically pans and zooms the map to frame markers and the driving route. */
function MapBoundsController({
  pickup,
  destination,
  passengerPickup,
  routeGeometry,
}: {
  pickup: { lat: number; lng: number } | null;
  destination: { lat: number; lng: number } | null;
  passengerPickup?: { lat: number; lng: number } | null;
  routeGeometry?: [number, number][] | null;
}) {
  const map = useMap();

  useEffect(() => {
    const points: [number, number][] = [];
    if (routeGeometry && routeGeometry.length > 0) {
      points.push(...routeGeometry);
    }
    if (pickup) points.push([pickup.lat, pickup.lng]);
    if (destination) points.push([destination.lat, destination.lng]);
    if (passengerPickup) points.push([passengerPickup.lat, passengerPickup.lng]);

    if (points.length >= 2) {
      const bounds = L.latLngBounds(points);
      map.fitBounds(bounds, { padding: [42, 42], maxZoom: 15, animate: true });
    } else if (points.length === 1) {
      map.setView(points[0], 14, { animate: true });
    }
  }, [
    map,
    pickup?.lat,
    pickup?.lng,
    destination?.lat,
    destination?.lng,
    passengerPickup?.lat,
    passengerPickup?.lng,
    routeGeometry,
  ]);

  return null;
}

export interface RideMapProps {
  pickup: { lat: number; lng: number; label?: string } | null;
  destination: { lat: number; lng: number; label?: string } | null;
  passengerPickup?: { lat: number; lng: number; label?: string } | null;
  routeGeometry?: [number, number][] | null;
  routeVerified?: boolean;
  distanceKm?: number | null;
  durationMin?: number | null;
  onMapClick?: (lat: number, lng: number) => void;
  heightClass?: string;
}

export function RideMap({
  pickup,
  destination,
  passengerPickup,
  routeGeometry,
  routeVerified = false,
  distanceKm,
  durationMin,
  onMapClick,
  heightClass = "h-72",
}: RideMapProps) {
  const center: [number, number] = pickup
    ? [pickup.lat, pickup.lng]
    : destination
    ? [destination.lat, destination.lng]
    : [11.2588, 75.7804];

  const hasVerifiedPolyline = routeVerified && routeGeometry && routeGeometry.length > 1;
  const fallbackLine: [number, number][] | null =
    !hasVerifiedPolyline && pickup && destination
      ? [
          [pickup.lat, pickup.lng],
          [destination.lat, destination.lng],
        ]
      : null;

  return (
    <div
      className={`w-full ${heightClass} rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 relative z-0`}
    >
      <MapContainer center={center} zoom={13} className="w-full h-full">
        <TileLayer
          url={OSM_TILE_URL}
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        />
        <MapBoundsController
          pickup={pickup}
          destination={destination}
          passengerPickup={passengerPickup}
          routeGeometry={hasVerifiedPolyline ? routeGeometry : null}
        />
        {onMapClick && <MapClickListener onMapClick={onMapClick} />}

        {pickup && (
          <Marker position={[pickup.lat, pickup.lng]} icon={PICKUP_ICON}>
            <Popup>{pickup.label || "Driver Pickup (P)"}</Popup>
          </Marker>
        )}
        {destination && (
          <Marker position={[destination.lat, destination.lng]} icon={DEST_ICON}>
            <Popup>{destination.label || "Destination (D)"}</Popup>
          </Marker>
        )}
        {passengerPickup && (
          <Marker
            position={[passengerPickup.lat, passengerPickup.lng]}
            icon={PASSENGER_ICON}
          >
            <Popup>{passengerPickup.label || "Passenger Pickup Spot (S)"}</Popup>
          </Marker>
        )}

        {/* Google-Maps-style cased blue road-following polyline */}
        {hasVerifiedPolyline && (
          <>
            <Polyline
              positions={routeGeometry!}
              pathOptions={{ color: "#1e40af", weight: 8, opacity: 0.85 }}
            />
            <Polyline
              positions={routeGeometry!}
              pathOptions={{ color: "#3b82f6", weight: 5, opacity: 1 }}
            />
          </>
        )}
        {fallbackLine && (
          <Polyline
            positions={fallbackLine}
            pathOptions={{ color: "#d97706", weight: 3, dashArray: "6 8" }}
          />
        )}
      </MapContainer>

      {hasVerifiedPolyline && distanceKm != null && durationMin != null && (
        <div className="absolute top-3 right-3 z-[400] rounded-lg bg-white/95 dark:bg-slate-900/95 border border-slate-200 dark:border-slate-700 px-3 py-1.5 shadow text-xs font-semibold text-blue-700 dark:text-blue-300">
          {durationMin} min ({distanceKm} km)
        </div>
      )}
    </div>
  );
}
