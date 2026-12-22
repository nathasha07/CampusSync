export type RoomType =
  | "CLASSROOM"
  | "LAB"
  | "FACULTY_ROOM"
  | "SEMINAR_HALL"
  | "OFFICE"
  | "LIBRARY"
  | "COMMON_ROOM"
  | "RESTROOM"
  | "AUDITORIUM"
  | "OTHER";

export interface CampusDepartmentRef {
  id: number;
  code: string;
  name: string;
  is_active: boolean;
}

export interface CampusBuildingSummary {
  id: number;
  code: string;
  name: string;
  description: string | null;
  campus_svg_element_id: string | null;
  accent_color: string | null;
  is_active: boolean;
  floor_count: number;
  room_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface CampusFloorSummary {
  id: number;
  building_id: number;
  floor_number: number;
  label: string;
  svg_filename: string | null;
  has_floor_plan: boolean;
  svg_url: string | null;
  room_count: number;
  is_active: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface CampusRoom {
  id: number;
  floor_id: number;
  department_id: number | null;
  department: CampusDepartmentRef | null;
  room_number: string;
  name: string;
  room_type: RoomType;
  svg_element_id: string | null;
  capacity: number | null;
  description: string | null;
  is_active: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface CampusFloorDetail extends CampusFloorSummary {
  building: Omit<CampusBuildingSummary, "floor_count" | "room_count">;
  rooms: CampusRoom[];
}

export interface CampusRoomWithContext extends CampusRoom {
  floor: {
    id: number;
    floor_number: number;
    label: string;
    has_floor_plan: boolean;
    is_active: boolean;
  } | null;
  building: {
    id: number;
    code: string;
    name: string;
    campus_svg_element_id: string | null;
    accent_color: string | null;
    is_active: boolean;
  } | null;
}

export interface CampusOverviewResponse {
  has_overview_svg: boolean;
  overview_svg_url: string | null;
  buildings: CampusBuildingSummary[];
}

export interface CampusLandmarkInfo {
  id: string;
  name: string;
  category: string;
  description: string;
  accent: string;
}

export interface RoomSearchParams {
  q?: string;
  building_id?: number | string;
  floor_id?: number | string;
  room_type?: RoomType | "";
  department_id?: number | string;
}

export const ROOM_TYPE_META: Record<
  RoomType,
  { label: string; badgeClass: string; dotClass: string }
> = {
  CLASSROOM: {
    label: "Classroom",
    badgeClass: "bg-sky-100 text-sky-800 border-sky-200",
    dotClass: "bg-sky-500",
  },
  LAB: {
    label: "Lab / Workshop",
    badgeClass: "bg-violet-100 text-violet-800 border-violet-200",
    dotClass: "bg-violet-500",
  },
  FACULTY_ROOM: {
    label: "Faculty Room",
    badgeClass: "bg-amber-100 text-amber-800 border-amber-200",
    dotClass: "bg-amber-500",
  },
  SEMINAR_HALL: {
    label: "Seminar Hall",
    badgeClass: "bg-rose-100 text-rose-800 border-rose-200",
    dotClass: "bg-rose-500",
  },
  AUDITORIUM: {
    label: "Auditorium",
    badgeClass: "bg-rose-200 text-rose-900 border-rose-300",
    dotClass: "bg-rose-600",
  },
  OFFICE: {
    label: "Office",
    badgeClass: "bg-slate-100 text-slate-800 border-slate-300",
    dotClass: "bg-slate-500",
  },
  LIBRARY: {
    label: "Library",
    badgeClass: "bg-indigo-100 text-indigo-800 border-indigo-200",
    dotClass: "bg-indigo-600",
  },
  COMMON_ROOM: {
    label: "Common Room",
    badgeClass: "bg-pink-100 text-pink-800 border-pink-200",
    dotClass: "bg-pink-500",
  },
  RESTROOM: {
    label: "Restroom",
    badgeClass: "bg-cyan-100 text-cyan-800 border-cyan-200",
    dotClass: "bg-cyan-500",
  },
  OTHER: {
    label: "Facility / Other",
    badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
    dotClass: "bg-slate-400",
  },
};

export const OVERVIEW_LANDMARKS: Record<string, CampusLandmarkInfo> = {
  "landmark-bank": {
    id: "landmark-bank",
    name: "Kadirur Service Co-operative Bank",
    category: "Campus Landmark",
    description: "Located directly south of the Administrative Block along the main campus road.",
    accent: "#a16207",
  },
  "landmark-faculty-parking": {
    id: "landmark-faculty-parking",
    name: "College Faculty Parking",
    category: "Parking",
    description: "Faculty parking area positioned east of the main road and north of the College Canteen.",
    accent: "#0284c7",
  },
  "landmark-canteen": {
    id: "landmark-canteen",
    name: "College Canteen",
    category: "Dining Facility",
    description: "Campus canteen south of College Faculty Parking and west of the Playground.",
    accent: "#0284c7",
  },
  "landmark-playground": {
    id: "landmark-playground",
    name: "Playground",
    category: "Open Ground",
    description: "Main open campus playground on the eastern side of COET.",
    accent: "#16a34a",
  },
  "landmark-girls-hostel": {
    id: "landmark-girls-hostel",
    name: "Girls Hostel",
    category: "Residence",
    description: "Student hostel located in the south-eastern corner off College Road.",
    accent: "#475569",
  },
  "landmark-lab-1": {
    id: "landmark-lab-1",
    name: "Lab",
    category: "Outdoor Campus Lab Block",
    description:
      "Overview-only campus lab block on the southern road spur. Separate from the indoor department laboratories inside the 6 main buildings.",
    accent: "#64748b",
  },
  "landmark-lab-2": {
    id: "landmark-lab-2",
    name: "Lab",
    category: "Outdoor Campus Lab Block",
    description:
      "Overview-only campus lab block on the southern road spur. Separate from the indoor department laboratories inside the 6 main buildings.",
    accent: "#64748b",
  },
  "landmark-lab-3": {
    id: "landmark-lab-3",
    name: "Lab",
    category: "Outdoor Campus Lab Block",
    description:
      "Overview-only campus lab block at the southern end of the campus. Separate from the indoor department laboratories inside the 6 main buildings.",
    accent: "#64748b",
  },
};
