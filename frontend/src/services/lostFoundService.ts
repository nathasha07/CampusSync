import { apiClient } from "./apiClient";
import type { ApiResponse } from "../types/api";
import type { LostFoundClaim, LostFoundItem, LostFoundMessage } from "../types/lostFound";

export async function listLostFoundItems(params: {
  q?: string;
  report_type?: string;
  category?: string;
  status?: string;
  reporter_id?: string;
}): Promise<LostFoundItem[]> {
  const response = await apiClient.get<ApiResponse<{ items: LostFoundItem[] }>>("/lost-found/", {
    params,
  });
  return response.data.data.items;
}

export async function createLostFoundItem(formData: FormData): Promise<LostFoundItem> {
  const response = await apiClient.post<ApiResponse<{ item: LostFoundItem }>>(
    "/lost-found/",
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data.data.item;
}

export async function deleteLostFoundItem(itemId: number): Promise<void> {
  await apiClient.delete(`/lost-found/${itemId}`);
}

export async function submitLostFoundClaim(
  itemId: number,
  verificationAnswer: string
): Promise<LostFoundClaim> {
  const response = await apiClient.post<ApiResponse<{ claim: LostFoundClaim }>>(
    `/lost-found/${itemId}/claims`,
    { verification_answer: verificationAnswer }
  );
  return response.data.data.claim;
}

export async function listMyLostFoundClaims(): Promise<LostFoundClaim[]> {
  const response = await apiClient.get<ApiResponse<{ claims: LostFoundClaim[] }>>(
    "/lost-found/claims/mine"
  );
  return response.data.data.claims;
}

export async function listIncomingLostFoundClaims(): Promise<LostFoundClaim[]> {
  const response = await apiClient.get<ApiResponse<{ claims: LostFoundClaim[] }>>(
    "/lost-found/claims/incoming"
  );
  return response.data.data.claims;
}

export async function decideLostFoundClaim(
  claimId: number,
  action: "VERIFY" | "REJECT",
  decisionNote?: string
): Promise<LostFoundClaim> {
  const response = await apiClient.post<ApiResponse<{ claim: LostFoundClaim }>>(
    `/lost-found/claims/${claimId}/decide`,
    { action, decision_note: decisionNote || "" }
  );
  return response.data.data.claim;
}

export async function resolveLostFoundClaim(claimId: number): Promise<LostFoundClaim> {
  const response = await apiClient.post<ApiResponse<{ claim: LostFoundClaim }>>(
    `/lost-found/claims/${claimId}/resolve`
  );
  return response.data.data.claim;
}

export async function flagSuspiciousClaim(
  claimId: number,
  reason: string
): Promise<LostFoundClaim> {
  const response = await apiClient.post<ApiResponse<{ claim: LostFoundClaim }>>(
    `/lost-found/claims/${claimId}/flag`,
    { reason }
  );
  return response.data.data.claim;
}

export async function listClaimMessages(claimId: number): Promise<LostFoundMessage[]> {
  const response = await apiClient.get<ApiResponse<{ messages: LostFoundMessage[] }>>(
    `/lost-found/claims/${claimId}/messages`
  );
  return response.data.data.messages;
}

export async function postClaimMessage(
  claimId: number,
  body: string
): Promise<LostFoundMessage> {
  const response = await apiClient.post<ApiResponse<{ message: LostFoundMessage }>>(
    `/lost-found/claims/${claimId}/messages`,
    { body }
  );
  return response.data.data.message;
}

export async function listAdminDisputes(): Promise<LostFoundClaim[]> {
  const response = await apiClient.get<ApiResponse<{ claims: LostFoundClaim[] }>>(
    "/lost-found/admin/disputes"
  );
  return response.data.data.claims;
}

export async function resolveAdminDispute(
  claimId: number,
  action: "DISMISS_CLAIM" | "RESTORE_OPEN" | "REMOVE_ITEM",
  note?: string
): Promise<LostFoundClaim> {
  const response = await apiClient.post<ApiResponse<{ claim: LostFoundClaim }>>(
    `/lost-found/admin/disputes/${claimId}/resolve`,
    { action, note: note || "" }
  );
  return response.data.data.claim;
}
