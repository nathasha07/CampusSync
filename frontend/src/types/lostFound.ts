export type LostFoundType = "LOST" | "FOUND";
export type LostFoundCategory =
  | "ID_CARD"
  | "ELECTRONICS"
  | "BOOKS_NOTES"
  | "BAGS_WALLETS"
  | "KEYS"
  | "ACCESSORIES"
  | "OTHER";
export type LostFoundItemStatus =
  | "OPEN"
  | "CLAIM_PENDING"
  | "RESOLVED"
  | "DISPUTED"
  | "REMOVED";
export type ClaimStatus =
  | "PENDING"
  | "VERIFIED"
  | "REJECTED"
  | "RESOLVED"
  | "DISPUTED"
  | "CANCELLED";

export interface LostFoundItem {
  id: number;
  reporter_id: number;
  reporter_name: string | null;
  reporter_department: string | null;
  report_type: LostFoundType;
  item_name: string;
  description: string;
  category: LostFoundCategory;
  incident_date: string;
  location_hint: string;
  verification_prompt: string | null;
  image_url: string | null;
  status: LostFoundItemStatus;
  moderation_note: string | null;
  resolved_at: string | null;
  created_at: string | null;
}

export interface LostFoundClaim {
  id: number;
  item_id: number;
  item_name: string | null;
  item_type: LostFoundType | null;
  item_status: LostFoundItemStatus | null;
  claimant_id: number;
  claimant_name: string | null;
  verification_answer: string;
  status: ClaimStatus;
  decision_note: string | null;
  is_suspicious: boolean;
  suspicious_reason: string | null;
  decided_at: string | null;
  created_at: string | null;
}

export interface LostFoundMessage {
  id: number;
  claim_id: number;
  sender_id: number;
  sender_name: string;
  body: string;
  created_at: string | null;
}

export const LOST_FOUND_CATEGORIES: Record<LostFoundCategory, string> = {
  ID_CARD: "ID Card / Documents",
  ELECTRONICS: "Electronics",
  BOOKS_NOTES: "Books & Notes",
  BAGS_WALLETS: "Bags & Wallets",
  KEYS: "Keys",
  ACCESSORIES: "Accessories",
  OTHER: "Other",
};
