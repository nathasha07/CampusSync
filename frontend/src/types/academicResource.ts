import type { DepartmentSummary } from "./auth";

export type AcademicResourceType =
  | "NOTES"
  | "QUESTION_PAPER"
  | "LAB_MANUAL"
  | "PRESENTATION"
  | "ASSIGNMENT"
  | "STUDY_MATERIAL";

export type AcademicResourceStatus = "ACTIVE" | "REMOVED";

export type AcademicReportStatus = "OPEN" | "RESOLVED" | "DISMISSED";

export const ACADEMIC_RESOURCE_TYPE_LABELS: Record<AcademicResourceType, string> = {
  NOTES: "Notes",
  QUESTION_PAPER: "Question Paper",
  LAB_MANUAL: "Lab Manual",
  PRESENTATION: "Presentation",
  ASSIGNMENT: "Assignment",
  STUDY_MATERIAL: "Study Material",
};

export interface AcademicResource {
  id: number;
  uploader_id: number;
  uploader_name: string;
  uploader_role: string | null;
  uploader_designation: string | null;
  uploader_department: string | null;
  department: DepartmentSummary | null;
  semester: number;
  subject_code: string | null;
  subject_name: string;
  title: string;
  description: string;
  resource_type: AcademicResourceType;
  original_filename: string;
  file_extension: string;
  file_size_bytes: number;
  mime_type: string;
  download_url: string;
  can_preview_pdf: boolean;
  download_count: number;
  status: AcademicResourceStatus;
  is_verified: boolean;
  verified_at: string | null;
  verification_note: string | null;
  moderation_note: string | null;
  moderated_at: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface AcademicSubjectSummary {
  subject_name: string;
  subject_code: string | null;
  resource_count: number;
}

export interface AcademicResourceReport {
  id: number;
  academic_resource_id: number;
  resource_title: string | null;
  resource_status: AcademicResourceStatus | null;
  resource_subject: string | null;
  reporter_id: number;
  reporter_name: string;
  reason: string;
  status: AcademicReportStatus;
  resolution_note: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  created_at: string | null;
}
