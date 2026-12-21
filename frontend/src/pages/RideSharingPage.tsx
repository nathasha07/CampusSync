import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Calendar,
  Car,
  Check,
  ChevronDown,
  ChevronUp,
  MapPin,
  Navigation,
  Search,
  ShieldAlert,
  X,
} from "lucide-react";
import { RideMap } from "../components/RideMap";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../layouts/AppLayout";
import { extractApiErrorMessage } from "../services/apiClient";
import {
  cancelRideRequest,
  createRide,
  decideRideRequest,
  geocodeLocation,
  listIncomingRideRequests,
  listMyRideRequests,
  listRides,
  previewDrivingRoute,
  requestRideSeat,
  updateRideStatus,
} from "../services/rideService";
import type { GeocodeCandidate, Ride, RideRequest, RoutePreviewResponse } from "../types/ride";

type TabKey = "browse" | "offer" | "offered" | "bookings" | "moderation";

const STATUS_STYLE: Record<string, string> = {
  ACTIVE: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  FULL: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  CANCELLED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  COMPLETED: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300",
  REMOVED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  PENDING: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  APPROVED: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  REJECTED: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
};

export function RideSharingPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "ADMINISTRATOR";

  const [tab, setTab] = useState<TabKey>("browse");
  const [searchQ, setSearchQ] = useState("");
  const [dateFilter, setDateFilter] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Inspect & book modal
  const [inspectRide, setInspectRide] = useState<Ride | null>(null);
  const [seatsReq, setSeatsReq] = useState(1);
  const [pickupNote, setPickupNote] = useState("");
  const [passengerPickupPin, setPassengerPickupPin] = useState<{
    lat: number;
    lng: number;
    name: string;
  } | null>(null);
  const [viewRequestPin, setViewRequestPin] = useState<RideRequest | null>(null);

  // Offer a ride form + interactive map picker
  const [activePinTarget, setActivePinTarget] = useState<"pickup" | "destination">("pickup");
  const [pickupName, setPickupName] = useState("");
  const [pickupCoords, setPickupCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [destName, setDestName] = useState("");
  const [destCoords, setDestCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [geoResults, setGeoResults] = useState<GeocodeCandidate[]>([]);
  const [geoWarning, setGeoWarning] = useState<string | null>(null);
  const [routePreview, setRoutePreview] = useState<RoutePreviewResponse | null>(null);
  const [calculatingRoute, setCalculatingRoute] = useState(false);
  const [showOfferSteps, setShowOfferSteps] = useState(false);
  const [inspectSteps, setInspectSteps] = useState<RoutePreviewResponse | null>(null);
  const [showInspectSteps, setShowInspectSteps] = useState(false);
  const [depDate, setDepDate] = useState(new Date().toISOString().slice(0, 10));
  const [depTime, setDepTime] = useState("08:30");
  const [vehicle, setVehicle] = useState("");
  const [totalSeats, setTotalSeats] = useState(3);
  const [notes, setNotes] = useState("");

  const { data: rides = [], isLoading: loadingRides } = useQuery({
    queryKey: ["rides", "browse", searchQ, dateFilter],
    queryFn: () => listRides({ q: searchQ, departure_date: dateFilter }),
    enabled: tab === "browse" || tab === "moderation",
  });

  const { data: myOfferedRides = [] } = useQuery({
    queryKey: ["rides", "offered"],
    queryFn: () => listRides({ owner_id: "me" }),
    enabled: tab === "offered",
  });

  const { data: incomingReqs = [] } = useQuery({
    queryKey: ["rides", "incoming"],
    queryFn: listIncomingRideRequests,
    enabled: tab === "offered",
  });

  const { data: myBookings = [] } = useQuery({
    queryKey: ["rides", "bookings"],
    queryFn: listMyRideRequests,
    enabled: tab === "bookings",
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["rides"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  const handleGeocodeSearch = async (target: "pickup" | "destination") => {
    const query = target === "pickup" ? pickupName : destName;
    if (query.trim().length < 2) {
      setGeoWarning("Enter at least 2 characters to search a location.");
      return;
    }
    setActivePinTarget(target);
    setGeoWarning(null);
    try {
      const res = await geocodeLocation(query);
      setGeoResults(res.results);
      if (res.warning) setGeoWarning(res.warning);
      else if (res.results.length === 0) setGeoWarning("No matches found; click on the map to place marker.");
    } catch (err) {
      setGeoWarning(extractApiErrorMessage(err, "Geocoding failed."));
    }
  };

  const handlePickCandidate = (c: GeocodeCandidate) => {
    if (activePinTarget === "pickup") {
      setPickupName(c.display_name.split(",")[0]);
      setPickupCoords({ lat: c.lat, lng: c.lng });
    } else {
      setDestName(c.display_name.split(",")[0]);
      setDestCoords({ lat: c.lat, lng: c.lng });
    }
    setGeoResults([]);
    setRoutePreview(null);
  };

  const handleMapClick = (lat: number, lng: number) => {
    if (activePinTarget === "pickup") {
      setPickupCoords({ lat, lng });
      if (!pickupName) setPickupName(`Pinned (${lat.toFixed(4)}, ${lng.toFixed(4)})`);
    } else {
      setDestCoords({ lat, lng });
      if (!destName) setDestName(`Pinned (${lat.toFixed(4)}, ${lng.toFixed(4)})`);
    }
    setRoutePreview(null);
  };

  const handlePreviewRoute = async () => {
    if (!pickupCoords || !destCoords) {
      setFeedback({ type: "error", text: "Select both pickup and destination markers first." });
      return;
    }
    setFeedback(null);
    setCalculatingRoute(true);
    try {
      const preview = await previewDrivingRoute({
        pickup_lat: pickupCoords.lat,
        pickup_lng: pickupCoords.lng,
        destination_lat: destCoords.lat,
        destination_lng: destCoords.lng,
      });
      setRoutePreview(preview);
    } catch (err) {
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Route preview failed.") });
    } finally {
      setCalculatingRoute(false);
    }
  };

  // Automatically fetch OSRM driving route as soon as both pickup and destination are set.
  useEffect(() => {
    if (!pickupCoords || !destCoords) return;
    if (pickupCoords.lat === destCoords.lat && pickupCoords.lng === destCoords.lng) return;

    let cancelled = false;
    setCalculatingRoute(true);
    previewDrivingRoute({
      pickup_lat: pickupCoords.lat,
      pickup_lng: pickupCoords.lng,
      destination_lat: destCoords.lat,
      destination_lng: destCoords.lng,
    })
      .then((res) => {
        if (!cancelled) setRoutePreview(res);
      })
      .catch(() => {
        // Leave manual preview / error handling unobtrusive during auto-preview
      })
      .finally(() => {
        if (!cancelled) setCalculatingRoute(false);
      });

    return () => {
      cancelled = true;
    };
  }, [pickupCoords, destCoords]);

  // Load cached turn-by-turn directions when passenger inspects a verified ride.
  useEffect(() => {
    setInspectSteps(null);
    setShowInspectSteps(false);
    setPassengerPickupPin(null);
    if (!inspectRide || !inspectRide.route_verified) return;
    let cancelled = false;
    previewDrivingRoute({
      pickup_lat: inspectRide.pickup_lat,
      pickup_lng: inspectRide.pickup_lng,
      destination_lat: inspectRide.destination_lat,
      destination_lng: inspectRide.destination_lng,
    })
      .then((res) => {
        if (!cancelled) setInspectSteps(res);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [inspectRide]);

  const createMutation = useMutation({
    mutationFn: () =>
      createRide({
        pickup_name: pickupName,
        pickup_lat: pickupCoords!.lat,
        pickup_lng: pickupCoords!.lng,
        destination_name: destName,
        destination_lat: destCoords!.lat,
        destination_lng: destCoords!.lng,
        departure_date: depDate,
        departure_time: depTime,
        vehicle_details: vehicle,
        total_seats: totalSeats,
        notes,
      }),
    onSuccess: (created) => {
      setFeedback({
        type: "success",
        text: created.route_verified
          ? "Ride published with verified driving route."
          : "Ride published using marker coordinates (driving route unverified).",
      });
      setPickupName("");
      setDestName("");
      setPickupCoords(null);
      setDestCoords(null);
      setRoutePreview(null);
      setVehicle("");
      setNotes("");
      setTab("offered");
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Could not create ride.") }),
  });

  const bookMutation = useMutation({
    mutationFn: () =>
      requestRideSeat(inspectRide!.id, seatsReq, pickupNote, passengerPickupPin),
    onSuccess: () => {
      setInspectRide(null);
      setPickupNote("");
      setPassengerPickupPin(null);
      setSeatsReq(1);
      setFeedback({ type: "success", text: "Seat request sent to the ride owner." });
      invalidateAll();
    },
    onError: (err) =>
      setFeedback({ type: "error", text: extractApiErrorMessage(err, "Seat request failed.") }),
  });

  const handlePublishRide = (e: FormEvent) => {
    e.preventDefault();
    if (!pickupCoords || !destCoords) {
      setFeedback({
        type: "error",
        text: "Please set both Pickup and Destination coordinates using Search or clicking the map.",
      });
      return;
    }
    setFeedback(null);
    createMutation.mutate();
  };

  return (
    <AppLayout title="Campus Ride Sharing">
      <div className="space-y-6">
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Share rides to and from campus with OpenStreetMap route previews. No live GPS tracking is
          performed.
        </p>

        {feedback && (
          <div
            className={`rounded-lg border px-4 py-2.5 text-sm ${
              feedback.type === "success"
                ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                : "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
            }`}
          >
            {feedback.text}
          </div>
        )}

        <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          {(
            [
              ["browse", "Browse Rides"],
              ["offer", "Offer a Ride"],
              ["offered", "My Offered Rides"],
              ["bookings", "My Bookings & History"],
              ...(isAdmin ? [["moderation", "Moderation"]] : []),
            ] as [TabKey, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                tab === key
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* BROWSE RIDES TAB */}
        {tab === "browse" && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-3">
              <div className="relative flex-1 min-w-[200px]">
                <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search pickup or destination..."
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 pl-9 pr-3 py-2 text-sm"
                />
              </div>
              <input
                type="date"
                value={dateFilter}
                onChange={(e) => setDateFilter(e.target.value)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
            </div>

            {loadingRides ? (
              <p className="text-sm text-slate-500 py-8 text-center">Loading upcoming rides...</p>
            ) : rides.length === 0 ? (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center text-sm text-slate-500">
                No upcoming rides match your search.
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                {rides.map((r) => (
                  <article
                    key={r.id}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-3"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-indigo-600 dark:text-indigo-400 flex items-center gap-1">
                        <Calendar className="w-3.5 h-3.5" />
                        {r.departure_date} at {r.departure_time}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          STATUS_STYLE[r.status] || ""
                        }`}
                      >
                        {r.status} • {r.available_seats}/{r.total_seats} seats left
                      </span>
                    </div>

                    <div className="text-sm space-y-1">
                      <p className="font-semibold">
                        {r.pickup_name} → {r.destination_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {r.owner_name} ({r.owner_role}
                        {r.owner_department ? ` • ${r.owner_department}` : ""}) • {r.vehicle_details}
                      </p>
                    </div>

                    <div className="flex items-center justify-between pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
                      {r.route_verified ? (
                        <span className="text-emerald-600 dark:text-emerald-400 font-medium">
                          ~{r.route_distance_km} km • ~{r.route_duration_min} min
                        </span>
                      ) : (
                        <span className="text-amber-600 dark:text-amber-400">
                          Route unverified (map markers only)
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={() => setInspectRide(r)}
                        className="rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700"
                      >
                        Inspect Route &amp; Book
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        )}

        {/* OFFER A RIDE TAB */}
        {tab === "offer" && (
          <form onSubmit={handlePublishRide} className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
              <h2 className="text-sm font-semibold">1. Select Pickup &amp; Destination on Map</h2>
              <div className="flex gap-2 text-xs">
                <button
                  type="button"
                  onClick={() => setActivePinTarget("pickup")}
                  className={`flex-1 rounded-lg py-2 font-semibold border ${
                    activePinTarget === "pickup"
                      ? "bg-emerald-600 text-white border-emerald-600"
                      : "border-slate-300 dark:border-slate-700"
                  }`}
                >
                  Map Click Sets Pickup (P)
                </button>
                <button
                  type="button"
                  onClick={() => setActivePinTarget("destination")}
                  className={`flex-1 rounded-lg py-2 font-semibold border ${
                    activePinTarget === "destination"
                      ? "bg-rose-600 text-white border-rose-600"
                      : "border-slate-300 dark:border-slate-700"
                  }`}
                >
                  Map Click Sets Destination (D)
                </button>
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  required
                  placeholder="Pickup place name"
                  value={pickupName}
                  onChange={(e) => setPickupName(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
                <button
                  type="button"
                  onClick={() => handleGeocodeSearch("pickup")}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs font-medium"
                >
                  Search
                </button>
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  required
                  placeholder="Destination place name"
                  value={destName}
                  onChange={(e) => setDestName(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
                <button
                  type="button"
                  onClick={() => handleGeocodeSearch("destination")}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs font-medium"
                >
                  Search
                </button>
              </div>

              {geoWarning && (
                <p className="text-xs text-amber-600 dark:text-amber-400">{geoWarning}</p>
              )}
              {geoResults.length > 0 && (
                <ul className="rounded-lg border border-slate-200 dark:border-slate-700 divide-y divide-slate-200 dark:divide-slate-800 text-xs">
                  {geoResults.map((c, idx) => (
                    <li key={idx}>
                      <button
                        type="button"
                        onClick={() => handlePickCandidate(c)}
                        className="w-full text-left px-3 py-2 hover:bg-slate-50 dark:hover:bg-slate-800"
                      >
                        <MapPin className="w-3.5 h-3.5 inline mr-1 text-indigo-500" />
                        {c.display_name}
                      </button>
                    </li>
                  ))}
                </ul>
              )}

              <RideMap
                pickup={
                  pickupCoords ? { ...pickupCoords, label: pickupName || "Pickup" } : null
                }
                destination={
                  destCoords ? { ...destCoords, label: destName || "Destination" } : null
                }
                routeGeometry={routePreview?.geometry}
                routeVerified={routePreview?.verified}
                distanceKm={routePreview?.distance_km}
                durationMin={routePreview?.duration_min}
                onMapClick={handleMapClick}
                heightClass="h-64"
              />

              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  disabled={calculatingRoute}
                  onClick={handlePreviewRoute}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 dark:border-indigo-700 px-3 py-2 text-xs font-semibold text-indigo-700 dark:text-indigo-300 disabled:opacity-50"
                >
                  <Navigation className="w-3.5 h-3.5" />
                  {calculatingRoute ? "Calculating Route..." : "Recalculate Driving Route"}
                </button>
                {routePreview?.steps && routePreview.steps.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setShowOfferSteps((v) => !v)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 dark:text-slate-300 hover:underline"
                  >
                    {showOfferSteps ? (
                      <ChevronUp className="w-3.5 h-3.5" />
                    ) : (
                      <ChevronDown className="w-3.5 h-3.5" />
                    )}
                    Directions ({routePreview.steps.length} steps)
                  </button>
                )}
              </div>

              {routePreview && (
                <div className="rounded-lg bg-slate-50 dark:bg-slate-950 p-3 text-xs space-y-2">
                  {routePreview.verified ? (
                    <p className="text-emerald-600 dark:text-emerald-400 font-medium">
                      Verified route: {routePreview.distance_km} km • ~{routePreview.duration_min}{" "}
                      min ({routePreview.provider})
                    </p>
                  ) : (
                    <p className="text-amber-600 dark:text-amber-400">
                      <AlertTriangle className="w-3.5 h-3.5 inline mr-1" />
                      {routePreview.warning}
                    </p>
                  )}

                  {showOfferSteps && routePreview.steps && routePreview.steps.length > 0 && (
                    <ol className="max-h-36 overflow-y-auto space-y-1 border-t border-slate-200 dark:border-slate-800 pt-2 text-[11px] text-slate-600 dark:text-slate-400 list-decimal list-inside">
                      {routePreview.steps.map((s, idx) => (
                        <li key={idx}>
                          {s.instruction}{" "}
                          {s.distance_m > 0 && (
                            <span className="text-slate-400">({s.distance_m} m)</span>
                          )}
                        </li>
                      ))}
                    </ol>
                  )}
                </div>
              )}
            </div>

            <div className="space-y-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm h-fit">
              <h2 className="text-sm font-semibold">2. Departure &amp; Vehicle Details</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Departure Date</label>
                  <input
                    type="date"
                    required
                    value={depDate}
                    onChange={(e) => setDepDate(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Departure Time</label>
                  <input
                    type="time"
                    required
                    value={depTime}
                    onChange={(e) => setDepTime(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <input
                type="text"
                required
                placeholder="Vehicle Details (e.g. White Swift KL-11-AB-1234)"
                value={vehicle}
                onChange={(e) => setVehicle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <div>
                <label className="block text-xs text-slate-500 mb-1">Available Seats (1–8)</label>
                <input
                  type="number"
                  min={1}
                  max={8}
                  required
                  value={totalSeats}
                  onChange={(e) => setTotalSeats(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                />
              </div>
              <textarea
                rows={3}
                placeholder="Optional notes (landmark, helmet requirement, etc.)"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Car className="w-4 h-4" />
                {createMutation.isPending ? "Publishing Ride..." : "Publish Ride"}
              </button>
            </div>
          </form>
        )}

        {/* MY OFFERED RIDES & INCOMING SEAT REQUESTS */}
        {tab === "offered" && (
          <div className="space-y-6">
            <section className="space-y-3">
              <h2 className="text-sm font-semibold">Incoming Seat Requests</h2>
              {incomingReqs.length === 0 ? (
                <p className="text-xs text-slate-500">No incoming seat requests yet.</p>
              ) : (
                incomingReqs.map((r) => (
                  <div
                    key={r.id}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="space-y-1 text-xs">
                      <p className="font-semibold text-sm">
                        {r.passenger_name} requested {r.seats_requested} seat(s) •{" "}
                        {r.ride_pickup} → {r.ride_destination}
                      </p>
                      {r.pickup_note && <p className="text-slate-500">Note: {r.pickup_note}</p>}
                      {r.passenger_pickup_lat != null && r.passenger_pickup_lng != null && (
                        <p className="text-violet-600 dark:text-violet-400 font-medium">
                          Pinned pickup:{" "}
                          {r.passenger_pickup_name ||
                            `${r.passenger_pickup_lat.toFixed(4)}, ${r.passenger_pickup_lng.toFixed(4)}`}
                        </p>
                      )}
                      {r.passenger_email && (
                        <p className="text-emerald-600 dark:text-emerald-400">
                          Passenger contact: {r.passenger_email}
                        </p>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      {r.passenger_pickup_lat != null && r.passenger_pickup_lng != null && (
                        <button
                          type="button"
                          onClick={() => setViewRequestPin(r)}
                          className="inline-flex items-center gap-1 rounded-lg border border-violet-300 dark:border-violet-700 px-2.5 py-1.5 text-violet-700 dark:text-violet-300"
                        >
                          <MapPin className="w-3.5 h-3.5" /> View Pickup Pin
                        </button>
                      )}
                      <span
                        className={`rounded-full px-2 py-0.5 font-semibold ${
                          STATUS_STYLE[r.status] || ""
                        }`}
                      >
                        {r.status}
                      </span>
                      {r.status === "PENDING" && (
                        <>
                          <button
                            type="button"
                            onClick={() =>
                              decideRideRequest(r.id, "APPROVE")
                                .then(invalidateAll)
                                .catch((e) =>
                                  setFeedback({
                                    type: "error",
                                    text: extractApiErrorMessage(e, "Approval failed."),
                                  })
                                )
                            }
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-white"
                          >
                            <Check className="w-3.5 h-3.5" /> Approve
                          </button>
                          <button
                            type="button"
                            onClick={() => decideRideRequest(r.id, "REJECT").then(invalidateAll)}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-300 px-3 py-1.5 text-rose-600"
                          >
                            <X className="w-3.5 h-3.5" /> Reject
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))
              )}
            </section>

            <section className="space-y-3">
              <h2 className="text-sm font-semibold">My Rides</h2>
              {myOfferedRides.length === 0 ? (
                <p className="text-xs text-slate-500">You have not offered any rides yet.</p>
              ) : (
                myOfferedRides.map((r) => (
                  <div
                    key={r.id}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="text-xs space-y-1">
                      <p className="font-semibold text-sm">
                        {r.pickup_name} → {r.destination_name}
                      </p>
                      <p className="text-slate-500">
                        {r.departure_date} {r.departure_time} • {r.available_seats}/{r.total_seats}{" "}
                        seats • {r.status}
                      </p>
                    </div>
                    {(r.status === "ACTIVE" || r.status === "FULL") && (
                      <div className="flex gap-2 text-xs">
                        <button
                          type="button"
                          onClick={() => updateRideStatus(r.id, "COMPLETED").then(invalidateAll)}
                          className="rounded-lg bg-indigo-600 px-3 py-1.5 text-white"
                        >
                          Mark Completed
                        </button>
                        <button
                          type="button"
                          onClick={() => updateRideStatus(r.id, "CANCELLED").then(invalidateAll)}
                          className="rounded-lg border border-rose-300 px-3 py-1.5 text-rose-600"
                        >
                          Cancel Ride
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </section>
          </div>
        )}

        {/* MY BOOKINGS & HISTORY TAB */}
        {tab === "bookings" && (
          <div className="space-y-3">
            {myBookings.length === 0 ? (
              <p className="text-sm text-slate-500">You have no ride booking history yet.</p>
            ) : (
              myBookings.map((b) => (
                <div
                  key={b.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="text-xs space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm">
                        {b.ride_pickup} → {b.ride_destination}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 font-semibold ${
                          STATUS_STYLE[b.status] || ""
                        }`}
                      >
                        {b.status}
                      </span>
                    </div>
                    <p className="text-slate-500">
                      {b.ride_departure_date} {b.ride_departure_time} • {b.seats_requested} seat(s)
                    </p>
                    {b.owner_email && (
                      <p className="text-emerald-600 dark:text-emerald-400">
                        Driver contact: {b.owner_email}
                      </p>
                    )}
                  </div>
                  {(b.status === "PENDING" || b.status === "APPROVED") &&
                    b.ride_status !== "COMPLETED" &&
                    b.ride_status !== "CANCELLED" && (
                      <button
                        type="button"
                        onClick={() => cancelRideRequest(b.id).then(invalidateAll)}
                        className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium"
                      >
                        Cancel Booking
                      </button>
                    )}
                </div>
              ))
            )}
          </div>
        )}

        {/* ADMIN MODERATION TAB */}
        {tab === "moderation" && isAdmin && (
          <div className="space-y-3">
            {rides.map((r) => (
              <div
                key={r.id}
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-3"
              >
                <div className="text-xs space-y-1">
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 text-rose-500" />
                    <span className="font-semibold text-sm">
                      {r.pickup_name} → {r.destination_name}
                    </span>
                  </div>
                  <p className="text-slate-500">
                    Offered by {r.owner_name} • {r.departure_date} • {r.status}
                  </p>
                </div>
                {r.status !== "REMOVED" && (
                  <button
                    type="button"
                    onClick={() =>
                      updateRideStatus(r.id, "REMOVED", "Moderated by admin").then(invalidateAll)
                    }
                    className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white"
                  >
                    Remove Ride
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {/* INSPECT ROUTE & REQUEST SEAT MODAL */}
        {inspectRide && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <div className="w-full max-w-2xl rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4 max-h-[90vh] overflow-y-auto">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">
                  {inspectRide.pickup_name} → {inspectRide.destination_name}
                </h2>
                <button type="button" onClick={() => setInspectRide(null)}>
                  <X className="w-5 h-5 text-slate-400" />
                </button>
              </div>

              <RideMap
                pickup={{
                  lat: inspectRide.pickup_lat,
                  lng: inspectRide.pickup_lng,
                  label: inspectRide.pickup_name,
                }}
                destination={{
                  lat: inspectRide.destination_lat,
                  lng: inspectRide.destination_lng,
                  label: inspectRide.destination_name,
                }}
                passengerPickup={
                  passengerPickupPin
                    ? {
                        lat: passengerPickupPin.lat,
                        lng: passengerPickupPin.lng,
                        label: passengerPickupPin.name || "Your Pickup Spot (S)",
                      }
                    : null
                }
                routeGeometry={inspectRide.route_geometry}
                routeVerified={inspectRide.route_verified}
                distanceKm={inspectRide.route_distance_km}
                durationMin={inspectRide.route_duration_min}
                onMapClick={
                  inspectRide.owner_id !== user?.id &&
                  inspectRide.status === "ACTIVE" &&
                  inspectRide.available_seats > 0
                    ? (lat, lng) =>
                        setPassengerPickupPin((prev) => ({
                          lat,
                          lng,
                          name: prev?.name || "",
                        }))
                    : undefined
                }
                heightClass="h-64"
              />

              <div className="text-xs space-y-1">
                {inspectRide.route_verified ? (
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-emerald-600 dark:text-emerald-400 font-medium">
                      Verified {inspectRide.route_provider} route: {inspectRide.route_distance_km}{" "}
                      km • ~{inspectRide.route_duration_min} min
                    </p>
                    {inspectSteps?.steps && inspectSteps.steps.length > 0 && (
                      <button
                        type="button"
                        onClick={() => setShowInspectSteps((v) => !v)}
                        className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        {showInspectSteps ? (
                          <ChevronUp className="w-3.5 h-3.5" />
                        ) : (
                          <ChevronDown className="w-3.5 h-3.5" />
                        )}
                        Turn-by-turn ({inspectSteps.steps.length})
                      </button>
                    )}
                  </div>
                ) : (
                  <p className="text-amber-600 dark:text-amber-400">
                    <AlertTriangle className="w-3.5 h-3.5 inline mr-1" />
                    Driving route could not be verified when this ride was saved; dashed line shows
                    marker locations only.
                  </p>
                )}
                {showInspectSteps && inspectSteps?.steps && (
                  <ol className="max-h-32 overflow-y-auto rounded-lg bg-slate-50 dark:bg-slate-950 p-2.5 space-y-1 text-[11px] text-slate-600 dark:text-slate-400 list-decimal list-inside">
                    {inspectSteps.steps.map((s, idx) => (
                      <li key={idx}>
                        {s.instruction}{" "}
                        {s.distance_m > 0 && (
                          <span className="text-slate-400">({s.distance_m} m)</span>
                        )}
                      </li>
                    ))}
                  </ol>
                )}
                <p className="text-slate-500">
                  Vehicle: {inspectRide.vehicle_details} • Departure: {inspectRide.departure_date}{" "}
                  at {inspectRide.departure_time} • {inspectRide.available_seats} seat(s) available
                </p>
                {inspectRide.notes && <p className="text-slate-600">Notes: {inspectRide.notes}</p>}
              </div>

              {inspectRide.owner_id !== user?.id &&
                inspectRide.status === "ACTIVE" &&
                inspectRide.available_seats > 0 && (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      bookMutation.mutate();
                    }}
                    className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-3"
                  >
                    <div className="rounded-lg bg-violet-50/70 dark:bg-violet-950/30 border border-violet-200 dark:border-violet-800 p-3 text-xs space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-violet-800 dark:text-violet-300">
                          <MapPin className="w-3.5 h-3.5 inline mr-1" />
                          {passengerPickupPin
                            ? `Pickup pinned at (${passengerPickupPin.lat.toFixed(4)}, ${passengerPickupPin.lng.toFixed(4)})`
                            : "Click anywhere on the map above to pin your pickup spot (optional)"}
                        </span>
                        {passengerPickupPin && (
                          <button
                            type="button"
                            onClick={() => setPassengerPickupPin(null)}
                            className="text-rose-600 dark:text-rose-400 hover:underline"
                          >
                            Clear Pin
                          </button>
                        )}
                      </div>
                      {passengerPickupPin && (
                        <input
                          type="text"
                          placeholder="Pickup landmark name (e.g. Outside Metro Gate 2)"
                          value={passengerPickupPin.name}
                          onChange={(e) =>
                            setPassengerPickupPin((prev) =>
                              prev ? { ...prev, name: e.target.value } : null
                            )
                          }
                          className="w-full rounded-lg border border-violet-300 dark:border-violet-700 bg-white dark:bg-slate-950 px-3 py-1.5 text-xs"
                        />
                      )}
                    </div>

                    <div className="grid gap-3 sm:grid-cols-3">
                      <input
                        type="number"
                        min={1}
                        max={inspectRide.available_seats}
                        value={seatsReq}
                        onChange={(e) => setSeatsReq(Number(e.target.value))}
                        className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                      />
                      <input
                        type="text"
                        placeholder="Pickup note for driver (optional)"
                        value={pickupNote}
                        onChange={(e) => setPickupNote(e.target.value)}
                        className="sm:col-span-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={bookMutation.isPending}
                      className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
                    >
                      Request {seatsReq} Seat(s)
                    </button>
                  </form>
                )}
            </div>
          </div>
        )}

        {/* DRIVER VIEW PASSENGER PICKUP PIN MODAL */}
        {viewRequestPin &&
          viewRequestPin.ride_pickup_lat != null &&
          viewRequestPin.ride_pickup_lng != null &&
          viewRequestPin.ride_destination_lat != null &&
          viewRequestPin.ride_destination_lng != null &&
          viewRequestPin.passenger_pickup_lat != null &&
          viewRequestPin.passenger_pickup_lng != null && (
            <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
              <div className="w-full max-w-xl rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-xl space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-base font-semibold">
                      Passenger Pickup Pin — {viewRequestPin.passenger_name}
                    </h2>
                    <p className="text-xs text-slate-500">
                      {viewRequestPin.passenger_pickup_name ||
                        `${viewRequestPin.passenger_pickup_lat.toFixed(4)}, ${viewRequestPin.passenger_pickup_lng.toFixed(4)}`}
                    </p>
                  </div>
                  <button type="button" onClick={() => setViewRequestPin(null)}>
                    <X className="w-5 h-5 text-slate-400" />
                  </button>
                </div>

                <RideMap
                  pickup={{
                    lat: viewRequestPin.ride_pickup_lat,
                    lng: viewRequestPin.ride_pickup_lng,
                    label: viewRequestPin.ride_pickup || "Driver Start (P)",
                  }}
                  destination={{
                    lat: viewRequestPin.ride_destination_lat,
                    lng: viewRequestPin.ride_destination_lng,
                    label: viewRequestPin.ride_destination || "Destination (D)",
                  }}
                  passengerPickup={{
                    lat: viewRequestPin.passenger_pickup_lat,
                    lng: viewRequestPin.passenger_pickup_lng,
                    label:
                      viewRequestPin.passenger_pickup_name ||
                      `${viewRequestPin.passenger_name || "Passenger"} Pickup (S)`,
                  }}
                  routeGeometry={viewRequestPin.ride_route_geometry}
                  routeVerified={viewRequestPin.ride_route_verified}
                  heightClass="h-64"
                />
              </div>
            </div>
          )}
      </div>
    </AppLayout>
  );
}
