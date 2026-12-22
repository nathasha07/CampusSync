export type ContributionModule =
  | "RESOURCE_EXCHANGE"
  | "LOST_FOUND"
  | "ACADEMIC_RESOURCES"
  | "ADMIN";

export type ContributionStatus = "AWARDED" | "REVOKED";

export type BadgeCategory = "MILESTONE" | "CONTRIBUTION";

export type BadgeCriteriaType = "TOTAL_POINTS" | "RULE_COUNT" | "ALL_MODULES";

export type BadgeHistoryAction = "EARNED" | "REVOKED" | "REINSTATED";

export type SourceEntityType =
  | "resource_request"
  | "lost_found_claim"
  | "academic_resource"
  | "admin_manual";

export interface PaginationMeta {
  page: number;
  per_page: number;
  total: number;
  pages: number;
}

export interface NextMilestone {
  code: string;
  name: string;
  threshold: number;
  remaining_points: number;
}

export interface ReputationSummaryResponse {
  eligible: boolean;
  total_points: number;
  qualifying_modules: ContributionModule[];
  active_badge_count: number;
  next_milestone: NextMilestone | null;
  module_breakdown: Record<ContributionModule, number>;
}

export interface ContributionEvent {
  id: number;
  user_id: number;
  student_name: string | null;
  rule_code: string;
  module: ContributionModule;
  points_awarded: number;
  source_entity_type: SourceEntityType;
  source_entity_id: number | null;
  summary: string;
  status: ContributionStatus;
  revocation_reason: string | null;
  revoked_at: string | null;
  reinstatement_reason: string | null;
  reinstated_at: string | null;
  created_at: string | null;
}

export interface AdminContributionEvent extends ContributionEvent {
  counterparty_user_id: number | null;
  pair_key: string | null;
  created_by_id: number | null;
  revoked_by_id: number | null;
  revoked_by_name: string | null;
  reinstated_by_id: number | null;
  reinstated_by_name: string | null;
}

export interface StudentContributionsResponse {
  eligible: boolean;
  contributions: ContributionEvent[];
  pagination: PaginationMeta;
}

export interface AdminContributionsResponse {
  contributions: AdminContributionEvent[];
  pagination: PaginationMeta;
}

export interface BadgeCatalogItem {
  id?: number;
  code: string;
  name: string;
  description: string;
  icon_key: string;
  category: BadgeCategory;
  criteria_type: BadgeCriteriaType;
  criteria_rule_code: string | null;
  threshold: number;
  sort_order: number;
  is_active?: boolean;
}

export interface StudentBadgeProgress {
  badge: BadgeCatalogItem;
  is_earned: boolean;
  ever_earned: boolean;
  first_awarded_at: string | null;
  last_awarded_at: string | null;
  last_revoked_at: string | null;
  current_progress: number;
  target_progress: number;
}

export interface StudentBadgesResponse {
  eligible: boolean;
  active_badge_count: number;
  badges: StudentBadgeProgress[];
}

export interface BadgeHistoryEntry {
  id: number;
  user_badge_id: number | null;
  user_id: number;
  badge_id: number;
  badge_code: string | null;
  badge_name: string | null;
  action: BadgeHistoryAction;
  reason: string | null;
  source_event_id: number | null;
  created_at: string | null;
}

export interface StudentBadgeHistoryResponse {
  eligible: boolean;
  history: BadgeHistoryEntry[];
  pagination: PaginationMeta;
}

export interface ReputationRulePublic {
  code: string;
  module: ContributionModule;
  name: string;
  description: string;
  points: number;
  min_points: number | null;
  max_points: number | null;
  cooldown_days: number | null;
}

export interface ReputationPolicy {
  eligible_role: string;
  resource_exchange_cooldown_days: number;
  cooldown_scope: string;
  manual_award_counts_toward_milestones: boolean;
  manual_award_counts_toward_all_rounder: boolean;
}

export interface ReputationRulesResponse {
  rules: ReputationRulePublic[];
  badges: BadgeCatalogItem[];
  policy: ReputationPolicy;
}

export const MODULE_LABELS: Record<ContributionModule, string> = {
  RESOURCE_EXCHANGE: "Resource Exchange",
  LOST_FOUND: "Lost & Found",
  ACADEMIC_RESOURCES: "Academic Resources",
  ADMIN: "Manual Awards",
};

export const CORE_MODULE_ORDER: ContributionModule[] = [
  "RESOURCE_EXCHANGE",
  "LOST_FOUND",
  "ACADEMIC_RESOURCES",
];

export const SOURCE_TYPE_LABELS: Record<SourceEntityType, string> = {
  resource_request: "Resource Request",
  lost_found_claim: "Lost & Found Claim",
  academic_resource: "Academic Resource",
  admin_manual: "Manual Award",
};
