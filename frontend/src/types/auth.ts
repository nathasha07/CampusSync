export type SystemRole = "STUDENT" | "FACULTY" | "ADMINISTRATOR";
export type FacultyDesignation = "LECTURER" | "HOD";

export interface DepartmentSummary {
  id: number;
  code: string;
  name: string;
  is_active: boolean;
}

export interface AuthUser {
  id: number;
  email: string;
  role: SystemRole;
  designation: FacultyDesignation | null;
  is_active: boolean;
  must_change_password: boolean;
  full_name: string | null;
  phone: string | null;
  department: DepartmentSummary | null;
  student_id: string | null;
  semester: number | null;
  academic_year: number | null;
  admission_year: number | null;
  gender?: string | null;
  faculty_id: string | null;
  last_login_at: string | null;
}

export interface LoginPayload {
  access_token: string;
  token_type: string;
  must_change_password: boolean;
  user: AuthUser;
}
