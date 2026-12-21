import type { AuthUser, DepartmentSummary, FacultyDesignation, SystemRole } from "./auth";

export type ImportType = "STUDENT" | "FACULTY" | "DEPARTMENT";

export interface TargetFieldSchema {
  key: string;
  label: string;
  required: boolean;
}

export interface InspectExcelResponse {
  import_type: ImportType;
  sheets: string[];
  selected_sheet: string;
  headers: string[];
  suggested_mapping: Record<string, string>;
  target_fields: TargetFieldSchema[];
  total_rows: number;
  sample_rows: Record<string, string>[];
}

export interface InvalidImportRow {
  row_number: number;
  data: Record<string, string>;
  errors: string[];
}

export interface PreviewImportResponse {
  import_type: ImportType;
  sheet_name: string;
  summary: {
    total_rows: number;
    valid_count: number;
    invalid_count: number;
  };
  valid_rows: Record<string, unknown>[];
  invalid_rows: InvalidImportRow[];
}

export interface ImportBatch {
  id: number;
  import_type: ImportType;
  filename: string;
  sheet_name: string | null;
  total_rows: number;
  created_count: number;
  skipped_count: number;
  created_at: string | null;
  has_error_report?: boolean;
}

export interface ConfirmImportResponse {
  batch: ImportBatch;
  credential_report_token: string | null;
  has_error_report: boolean;
}

export interface PaginatedUsersResponse {
  users: AuthUser[];
  pagination: {
    page: number;
    per_page: number;
    total: number;
    pages: number;
  };
}

export interface CreateUserInput {
  email: string;
  full_name: string;
  role: SystemRole;
  phone?: string;
  department_id?: number;
  student_id?: string;
  semester?: number;
  academic_year?: number;
  admission_year?: number;
  gender?: string;
  faculty_id?: string;
  designation?: FacultyDesignation;
}

export type Department = DepartmentSummary;
