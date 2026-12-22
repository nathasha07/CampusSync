export type ResourceCategory =
  | "BOOKS"
  | "ELECTRONICS"
  | "LAB_EQUIPMENT"
  | "STATIONERY"
  | "SPORTS_EQUIPMENT"
  | "OTHER";

export type ResourceCondition = "NEW" | "LIKE_NEW" | "GOOD" | "FAIR";
export type ExchangePreference = "LEND" | "EXCHANGE" | "GIVE_AWAY";
export type ResourceStatus = "AVAILABLE" | "LENT_OUT" | "UNAVAILABLE" | "REMOVED";
export type ResourceRequestStatus =
  | "PENDING"
  | "APPROVED"
  | "REJECTED"
  | "CANCELLED"
  | "RETURNED"
  | "COMPLETED";

export interface ResourceListing {
  id: number;
  owner_id: number;
  owner_name: string | null;
  owner_department: string | null;
  title: string;
  description: string;
  category: ResourceCategory;
  condition: ResourceCondition;
  preference: ExchangePreference;
  status: ResourceStatus;
  pickup_location: string | null;
  image_url: string | null;
  moderation_note: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ResourceRequest {
  id: number;
  listing_id: number;
  listing_title: string | null;
  listing_status: ResourceStatus | null;
  listing_preference: ExchangePreference | null;
  requester_id: number;
  requester_name: string | null;
  message: string;
  proposed_return_date: string | null;
  status: ResourceRequestStatus;
  owner_response_note: string | null;
  decided_at: string | null;
  owner_confirmed_at?: string | null;
  requester_confirmed_at?: string | null;
  returned_at: string | null;
  completed_at?: string | null;
  created_at: string | null;
  owner_email?: string | null;
  requester_email?: string | null;
}

export interface ResourceReport {
  id: number;
  listing_id: number;
  listing_title: string | null;
  listing_status: ResourceStatus | null;
  reporter_id: number;
  reporter_name: string | null;
  reason: string;
  status: "OPEN" | "RESOLVED" | "DISMISSED";
  resolution_note: string | null;
  created_at: string | null;
}

export const CATEGORY_LABELS: Record<ResourceCategory, string> = {
  BOOKS: "Books",
  ELECTRONICS: "Electronics",
  LAB_EQUIPMENT: "Lab Equipment",
  STATIONERY: "Stationery",
  SPORTS_EQUIPMENT: "Sports Equipment",
  OTHER: "Other Educational Materials",
};
