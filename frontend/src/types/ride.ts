export type RideStatus = "ACTIVE" | "FULL" | "CANCELLED" | "COMPLETED" | "REMOVED";
export type RideRequestStatus = "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED";

export interface GeocodeCandidate {
  display_name: string;
  lat: number;
  lng: number;
}

export interface GeocodeResponse {
  available: boolean;
  provider: string;
  results: GeocodeCandidate[];
  cached: boolean;
  warning: string | null;
}

export interface RouteStep {
  instruction: string;
  distance_m: number;
  duration_s: number;
  road_name: string | null;
}

export interface RoutePreviewResponse {
  available: boolean;
  verified: boolean;
  provider: string;
  distance_km: number | null;
  duration_min: number | null;
  geometry: [number, number][] | null;
  steps?: RouteStep[];
  cached: boolean;
  warning: string | null;
}

export interface Ride {
  id: number;
  owner_id: number;
  owner_name: string | null;
  owner_department: string | null;
  owner_role: string | null;
  pickup_name: string;
  pickup_lat: number;
  pickup_lng: number;
  destination_name: string;
  destination_lat: number;
  destination_lng: number;
  departure_date: string;
  departure_time: string;
  vehicle_details: string;
  total_seats: number;
  available_seats: number;
  notes: string | null;
  route_distance_km: number | null;
  route_duration_min: number | null;
  route_geometry: [number, number][] | null;
  route_verified: boolean;
  route_provider: string | null;
  status: RideStatus;
  moderation_note: string | null;
  created_at: string | null;
}

export interface RideRequest {
  id: number;
  ride_id: number;
  ride_pickup: string | null;
  ride_pickup_lat?: number | null;
  ride_pickup_lng?: number | null;
  ride_destination: string | null;
  ride_destination_lat?: number | null;
  ride_destination_lng?: number | null;
  ride_route_geometry?: [number, number][] | null;
  ride_route_verified?: boolean;
  ride_departure_date: string | null;
  ride_departure_time: string | null;
  ride_status: RideStatus | null;
  passenger_id: number;
  passenger_name: string | null;
  seats_requested: number;
  pickup_note: string | null;
  passenger_pickup_name: string | null;
  passenger_pickup_lat: number | null;
  passenger_pickup_lng: number | null;
  status: RideRequestStatus;
  decision_note: string | null;
  decided_at: string | null;
  created_at: string | null;
  owner_email?: string | null;
  passenger_email?: string | null;
}
