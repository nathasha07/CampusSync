import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type {
  GeocodeResponse,
  Ride,
  RideRequest,
  RoutePreviewResponse,
} from "../types/ride";

export async function geocodeLocation(query: string): Promise<GeocodeResponse> {
  const response = await apiClient.get<ApiResponse<GeocodeResponse>>("/rides/geocode", {
    params: { q: query },
  });
  return response.data.data;
}

export async function previewDrivingRoute(coords: {
  pickup_lat: number;
  pickup_lng: number;
  destination_lat: number;
  destination_lng: number;
}): Promise<RoutePreviewResponse> {
  const response = await apiClient.post<ApiResponse<RoutePreviewResponse>>(
    "/rides/route-preview",
    coords
  );
  return response.data.data;
}

export async function listRides(params: {
  q?: string;
  departure_date?: string;
  status?: string;
  owner_id?: string;
}): Promise<Ride[]> {
  const response = await apiClient.get<ApiResponse<{ rides: Ride[] }>>("/rides/", { params });
  return response.data.data.rides;
}

export async function createRide(payload: {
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
  notes?: string;
}): Promise<Ride> {
  const response = await apiClient.post<ApiResponse<{ ride: Ride }>>("/rides/", payload);
  return response.data.data.ride;
}

export async function updateRideStatus(
  rideId: number,
  status: "COMPLETED" | "CANCELLED" | "REMOVED",
  moderationNote?: string
): Promise<Ride> {
  const endpoint =
    status === "REMOVED" ? `/rides/admin/${rideId}/moderate` : `/rides/${rideId}/status`;
  const response = await apiClient.post<ApiResponse<{ ride: Ride }>>(endpoint, {
    status,
    moderation_note: moderationNote || "",
  });
  return response.data.data.ride;
}

export async function requestRideSeat(
  rideId: number,
  seatsRequested: number,
  pickupNote?: string,
  passengerPickup?: { lat: number; lng: number; name?: string } | null
): Promise<RideRequest> {
  const response = await apiClient.post<ApiResponse<{ request: RideRequest }>>(
    `/rides/${rideId}/requests`,
    {
      seats_requested: seatsRequested,
      pickup_note: pickupNote || "",
      passenger_pickup_lat: passengerPickup?.lat,
      passenger_pickup_lng: passengerPickup?.lng,
      passenger_pickup_name: passengerPickup?.name || "",
    }
  );
  return response.data.data.request;
}

export async function listMyRideRequests(): Promise<RideRequest[]> {
  const response = await apiClient.get<ApiResponse<{ requests: RideRequest[] }>>(
    "/rides/requests/mine"
  );
  return response.data.data.requests;
}

export async function listIncomingRideRequests(): Promise<RideRequest[]> {
  const response = await apiClient.get<ApiResponse<{ requests: RideRequest[] }>>(
    "/rides/requests/incoming"
  );
  return response.data.data.requests;
}

export async function decideRideRequest(
  requestId: number,
  action: "APPROVE" | "REJECT",
  decisionNote?: string
): Promise<RideRequest> {
  const response = await apiClient.post<ApiResponse<{ request: RideRequest }>>(
    `/rides/requests/${requestId}/decide`,
    { action, decision_note: decisionNote || "" }
  );
  return response.data.data.request;
}

export async function cancelRideRequest(requestId: number): Promise<RideRequest> {
  const response = await apiClient.post<ApiResponse<{ request: RideRequest }>>(
    `/rides/requests/${requestId}/cancel`
  );
  return response.data.data.request;
}
