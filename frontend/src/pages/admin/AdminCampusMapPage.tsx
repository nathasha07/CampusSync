import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Building2,
  ExternalLink,
  Layers,
  MapPin,
  Pencil,
  Plus,
  Search,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react";
import { CampusMapRoomModal } from "../../components/admin/CampusMapRoomModal";
import { AppLayout } from "../../layouts/AppLayout";
import { listDepartments } from "../../services/adminService";
import {
  createBuilding,
  createFloor,
  createRoom,
  fetchAdminBuildingFloors,
  fetchAdminBuildings,
  fetchAdminFloorDetail,
  fetchFloorSvgElements,
  updateBuilding,
  updateFloor,
  updateRoom,
  uploadFloorPlanSvg,
  type RoomPayload,
} from "../../services/adminCampusMapService";
import { extractApiErrorMessage } from "../../services/apiClient";
import {
  ROOM_TYPE_META,
  type CampusBuildingSummary,
  type CampusFloorSummary,
  type CampusRoom,
} from "../../types/campusMap";

function shortFloorBadge(floorNumber: number): string {
  if (floorNumber === 0) return "GF";
  if (floorNumber > 0) return `${floorNumber}F`;
  return `B${Math.abs(floorNumber)}`;
}

const MAX_SVG_BYTES = 2 * 1024 * 1024;

export function AdminCampusMapPage() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [selectedBuildingId, setSelectedBuildingId] = useState<number | null>(null);
  const [selectedFloorId, setSelectedFloorId] = useState<number | null>(null);

  const [bannerError, setBannerError] = useState<string | null>(null);
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null);

  // Building form state
  const [buildingFormOpen, setBuildingFormOpen] = useState(false);
  const [editingBuilding, setEditingBuilding] = useState<CampusBuildingSummary | null>(null);
  const [bCode, setBCode] = useState("");
  const [bName, setBName] = useState("");
  const [bSvgId, setBSvgId] = useState("");
  const [bColor, setBColor] = useState("#4f46e5");
  const [bDesc, setBDesc] = useState("");

  // Floor form state
  const [floorFormOpen, setFloorFormOpen] = useState(false);
  const [editingFloor, setEditingFloor] = useState<CampusFloorSummary | null>(null);
  const [fNumber, setFNumber] = useState("");
  const [fLabel, setFLabel] = useState("");

  // Floor SVG upload state
  const [svgFile, setSvgFile] = useState<File | null>(null);

  // Room filter & modal state
  const [roomSearch, setRoomSearch] = useState("");
  const [roomStatusFilter, setRoomStatusFilter] = useState<"all" | "active" | "inactive">("all");
  const [roomModalOpen, setRoomModalOpen] = useState(false);
  const [roomModalMode, setRoomModalMode] = useState<"create" | "edit">("create");
  const [editingRoom, setEditingRoom] = useState<CampusRoom | null>(null);
  const [roomModalError, setRoomModalError] = useState<string | null>(null);

  const buildingsQuery = useQuery({
    queryKey: ["admin-campus-map", "buildings"],
    queryFn: fetchAdminBuildings,
  });
  const buildings = buildingsQuery.data ?? [];

  // Default to first building when list loads
  useEffect(() => {
    if (buildings.length === 0) return;
    if (!selectedBuildingId || !buildings.some((b) => b.id === selectedBuildingId)) {
      setSelectedBuildingId(buildings[0].id);
    }
  }, [buildings, selectedBuildingId]);

  const selectedBuilding = useMemo(
    () => buildings.find((b) => b.id === selectedBuildingId) ?? null,
    [buildings, selectedBuildingId]
  );

  const floorsQuery = useQuery({
    queryKey: ["admin-campus-map", "floors", selectedBuildingId],
    queryFn: () => fetchAdminBuildingFloors(selectedBuildingId!),
    enabled: Boolean(selectedBuildingId),
  });

  const floors = useMemo(() => {
    return [...(floorsQuery.data ?? [])].sort((a, b) => a.floor_number - b.floor_number);
  }, [floorsQuery.data]);

  useEffect(() => {
    if (floors.length === 0) {
      setSelectedFloorId(null);
      return;
    }
    if (!selectedFloorId || !floors.some((f) => f.id === selectedFloorId)) {
      const gf = floors.find((f) => f.floor_number === 0);
      setSelectedFloorId((gf ?? floors[0]).id);
    }
  }, [floors, selectedFloorId]);

  const selectedFloor = useMemo(
    () => floors.find((f) => f.id === selectedFloorId) ?? null,
    [floors, selectedFloorId]
  );

  const floorDetailQuery = useQuery({
    queryKey: ["admin-campus-map", "floor-detail", selectedFloorId],
    queryFn: () => fetchAdminFloorDetail(selectedFloorId!),
    enabled: Boolean(selectedFloorId),
  });

  const svgElementsQuery = useQuery({
    queryKey: ["admin-campus-map", "svg-elements", selectedFloorId],
    queryFn: () => fetchFloorSvgElements(selectedFloorId!),
    enabled: Boolean(selectedFloorId && selectedFloor?.has_floor_plan),
    retry: false,
  });

  const departmentsQuery = useQuery({
    queryKey: ["departments-active"],
    queryFn: () => listDepartments(false),
  });

  const rooms = floorDetailQuery.data?.rooms ?? [];
  const filteredRooms = useMemo(() => {
    const q = roomSearch.trim().toLowerCase();
    return rooms.filter((r) => {
      if (roomStatusFilter === "active" && !r.is_active) return false;
      if (roomStatusFilter === "inactive" && r.is_active) return false;
      if (!q) return true;
      return (
        r.name.toLowerCase().includes(q) ||
        r.room_number.toLowerCase().includes(q) ||
        (r.svg_element_id || "").toLowerCase().includes(q)
      );
    });
  }, [roomSearch, roomStatusFilter, rooms]);

  // Keep both Admin and Student Campus Navigator caches fresh after mutations
  const invalidateCampusMap = (buildingId?: number | null, floorId?: number | null) => {
    queryClient.invalidateQueries({ queryKey: ["admin-campus-map", "buildings"] });
    queryClient.invalidateQueries({ queryKey: ["campus-map", "overview"] });
    queryClient.invalidateQueries({ queryKey: ["campus-map", "search"] });
    if (buildingId) {
      queryClient.invalidateQueries({ queryKey: ["admin-campus-map", "floors", buildingId] });
      queryClient.invalidateQueries({ queryKey: ["campus-map", "floors", buildingId] });
    }
    if (floorId) {
      queryClient.invalidateQueries({ queryKey: ["admin-campus-map", "floor-detail", floorId] });
      queryClient.invalidateQueries({ queryKey: ["admin-campus-map", "svg-elements", floorId] });
      queryClient.invalidateQueries({ queryKey: ["campus-map", "floor-detail", floorId] });
      queryClient.invalidateQueries({ queryKey: ["campus-map", "floor-svg", floorId] });
    }
  };

  // Building mutations
  const openAddBuilding = () => {
    setEditingBuilding(null);
    setBCode("");
    setBName("");
    setBSvgId("");
    setBColor("#4f46e5");
    setBDesc("");
    setBuildingFormOpen(true);
    setBannerError(null);
    setBannerSuccess(null);
  };

  const openEditBuilding = (b: CampusBuildingSummary) => {
    setEditingBuilding(b);
    setBCode(b.code);
    setBName(b.name);
    setBSvgId(b.campus_svg_element_id || "");
    setBColor(b.accent_color || "#4f46e5");
    setBDesc(b.description || "");
    setBuildingFormOpen(true);
    setBannerError(null);
    setBannerSuccess(null);
  };

  const buildingSaveMutation = useMutation({
    mutationFn: () => {
      const payload = {
        code: bCode.trim().toUpperCase(),
        name: bName.trim(),
        campus_svg_element_id: bSvgId.trim() || null,
        accent_color: bColor.trim() || null,
        description: bDesc.trim() || null,
      };
      return editingBuilding
        ? updateBuilding(editingBuilding.id, payload)
        : createBuilding(payload);
    },
    onSuccess: (saved) => {
      setBuildingFormOpen(false);
      setEditingBuilding(null);
      setSelectedBuildingId(saved.id);
      setBannerError(null);
      setBannerSuccess(`Building '${saved.name}' saved.`);
      invalidateCampusMap(saved.id, null);
    },
    onError: (err) => {
      setBannerSuccess(null);
      setBannerError(extractApiErrorMessage(err, "Failed to save building."));
    },
  });

  const buildingToggleMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      updateBuilding(id, { is_active: isActive }),
    onSuccess: (saved) => {
      setBannerError(null);
      setBannerSuccess(
        `Building '${saved.name}' marked ${saved.is_active ? "active" : "inactive"}.`
      );
      invalidateCampusMap(saved.id, null);
    },
    onError: (err) => {
      setBannerSuccess(null);
      setBannerError(extractApiErrorMessage(err, "Failed to update building status."));
    },
  });

  // Floor mutations
  const openAddFloor = () => {
    setEditingFloor(null);
    setFNumber("");
    setFLabel("");
    setFloorFormOpen(true);
    setBannerError(null);
    setBannerSuccess(null);
  };

  const openEditFloor = (fl: CampusFloorSummary) => {
    setEditingFloor(fl);
    setFNumber(String(fl.floor_number));
    setFLabel(fl.label);
    setFloorFormOpen(true);
    setBannerError(null);
    setBannerSuccess(null);
  };

  const floorSaveMutation = useMutation({
    mutationFn: () => {
      const parsedNum = Number(fNumber.trim());
      if (Number.isNaN(parsedNum) || !Number.isInteger(parsedNum)) {
        throw new Error("Floor number must be a whole integer (e.g. -2, -1, 0, 1, 2).");
      }
      if (editingFloor) {
        return updateFloor(editingFloor.id, { floor_number: parsedNum, label: fLabel.trim() });
      }
      if (!selectedBuildingId) {
        throw new Error("Select a building first.");
      }
      return createFloor(selectedBuildingId, { floor_number: parsedNum, label: fLabel.trim() });
    },
    onSuccess: (saved) => {
      setFloorFormOpen(false);
      setEditingFloor(null);
      setSelectedFloorId(saved.id);
      setBannerError(null);
      setBannerSuccess(`Floor '${saved.label}' saved.`);
      invalidateCampusMap(selectedBuildingId, saved.id);
    },
    onError: (err) => {
      setBannerSuccess(null);
      setBannerError(extractApiErrorMessage(err, "Failed to save floor."));
    },
  });

  const floorToggleMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      updateFloor(id, { is_active: isActive }),
    onSuccess: (saved) => {
      setBannerError(null);
      setBannerSuccess(`Floor '${saved.label}' marked ${saved.is_active ? "active" : "inactive"}.`);
      invalidateCampusMap(selectedBuildingId, saved.id);
    },
    onError: (err) => {
      setBannerSuccess(null);
      setBannerError(extractApiErrorMessage(err, "Failed to update floor status."));
    },
  });

  // Floor-plan SVG upload mutation
  const svgUploadMutation = useMutation({
    mutationFn: (file: File) => {
      if (!selectedFloorId) throw new Error("Select a floor first.");
      return uploadFloorPlanSvg(selectedFloorId, file);
    },
    onSuccess: () => {
      setSvgFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      setBannerError(null);
      setBannerSuccess("Floor-plan SVG validated, sanitized, and updated.");
      invalidateCampusMap(selectedBuildingId, selectedFloorId);
    },
    onError: (err) => {
      setBannerSuccess(null);
      setBannerError(extractApiErrorMessage(err, "Failed to upload floor-plan SVG."));
    },
  });

  const handleSvgUpload = (e: FormEvent) => {
    e.preventDefault();
    setBannerError(null);
    setBannerSuccess(null);
    if (!svgFile) {
      setBannerError("Please choose a .svg floor-plan file.");
      return;
    }
    if (!svgFile.name.toLowerCase().endsWith(".svg")) {
      setBannerError("Only .svg files are supported.");
      return;
    }
    if (svgFile.size > MAX_SVG_BYTES) {
      setBannerError("SVG file exceeds the 2 MB limit.");
      return;
    }
    svgUploadMutation.mutate(svgFile);
  };

  // Room mutations (Deactivate / Reactivate only — no hard delete)
  const roomSaveMutation = useMutation({
    mutationFn: (
      payload: Required<Pick<RoomPayload, "room_number" | "name" | "room_type">> & RoomPayload
    ) => {
      if (roomModalMode === "edit" && editingRoom) {
        return updateRoom(editingRoom.id, payload);
      }
      if (!selectedFloorId) {
        throw new Error("Select a floor first.");
      }
      return createRoom(selectedFloorId, payload);
    },
    onSuccess: (saved) => {
      setRoomModalOpen(false);
      setEditingRoom(null);
      setRoomModalError(null);
      setBannerError(null);
      setBannerSuccess(`Room '${saved.name}' (${saved.room_number}) saved.`);
      invalidateCampusMap(selectedBuildingId, selectedFloorId);
    },
    onError: (err) => {
      setRoomModalError(extractApiErrorMessage(err, "Failed to save room."));
    },
  });

  const roomToggleMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      updateRoom(id, { is_active: isActive }),
    onSuccess: (saved) => {
      setBannerError(null);
      setBannerSuccess(
        `Room '${saved.name}' (${saved.room_number}) marked ${
          saved.is_active ? "active" : "inactive"
        }.`
      );
      invalidateCampusMap(selectedBuildingId, selectedFloorId);
    },
    onError: (err) => {
      setBannerSuccess(null);
      setBannerError(extractApiErrorMessage(err, "Failed to update room status."));
    },
  });

  const handleToggleBuilding = (b: CampusBuildingSummary) => {
    if (
      b.is_active &&
      !window.confirm(
        `Deactivate '${b.name}'? It will be hidden from students until reactivated. No records are deleted.`
      )
    ) {
      return;
    }
    buildingToggleMutation.mutate({ id: b.id, isActive: !b.is_active });
  };

  const handleToggleFloor = (fl: CampusFloorSummary) => {
    if (
      fl.is_active &&
      !window.confirm(
        `Deactivate '${fl.label}'? Its rooms and SVG stay preserved and can be reactivated anytime.`
      )
    ) {
      return;
    }
    floorToggleMutation.mutate({ id: fl.id, isActive: !fl.is_active });
  };

  const handleToggleRoom = (r: CampusRoom) => {
    if (
      r.is_active &&
      !window.confirm(
        `Deactivate room '${r.name}' (${r.room_number})? Its record and ID remain preserved.`
      )
    ) {
      return;
    }
    roomToggleMutation.mutate({ id: r.id, isActive: !r.is_active });
  };

  return (
    <AppLayout title="Campus Map Admin">
      <div className="space-y-6">
        {/* Header & Non-Destructive Notice */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <MapPin className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                Campus Map Management
              </h2>
            </div>
            <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
              Administrator only • Non-destructive management (deactivate/reactivate preserves all IDs and records).
            </p>
          </div>
          <Link
            to="/campus-map"
            className="inline-flex items-center gap-1.5 self-start rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-slate-800"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Open Campus Navigator
          </Link>
        </div>

        {/* Status Banners */}
        {bannerError && (
          <div
            role="alert"
            className="flex items-start justify-between gap-2 rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/50 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300"
          >
            <span>{bannerError}</span>
            <button type="button" onClick={() => setBannerError(null)} aria-label="Dismiss error">
              <X className="h-4 w-4" />
            </button>
          </div>
        )}
        {bannerSuccess && (
          <div
            role="status"
            className="flex items-start justify-between gap-2 rounded-lg border border-emerald-200 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/50 px-3.5 py-2.5 text-sm text-emerald-700 dark:text-emerald-300"
          >
            <span>{bannerSuccess}</span>
            <button
              type="button"
              onClick={() => setBannerSuccess(null)}
              aria-label="Dismiss message"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* 1. Buildings Management Section */}
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Buildings ({buildings.length})
              </h3>
            </div>
            <button
              type="button"
              onClick={openAddBuilding}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Building
            </button>
          </div>

          {buildingFormOpen && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                buildingSaveMutation.mutate();
              }}
              className="rounded-xl border border-indigo-200 dark:border-indigo-900 bg-indigo-50/40 dark:bg-slate-950 p-4 space-y-3"
            >
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
                  {editingBuilding ? `Edit Building: ${editingBuilding.code}` : "New Building"}
                </h4>
                <button
                  type="button"
                  onClick={() => {
                    setBuildingFormOpen(false);
                    setEditingBuilding(null);
                  }}
                  aria-label="Cancel building form"
                  className="text-slate-400 hover:text-slate-600"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <input
                  type="text"
                  required
                  maxLength={20}
                  value={bCode}
                  onChange={(e) => setBCode(e.target.value)}
                  placeholder="Code (e.g. ADMIN)"
                  aria-label="Building code"
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
                />
                <input
                  type="text"
                  required
                  maxLength={150}
                  value={bName}
                  onChange={(e) => setBName(e.target.value)}
                  placeholder="Building name"
                  aria-label="Building name"
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
                />
                <input
                  type="text"
                  maxLength={80}
                  value={bSvgId}
                  onChange={(e) => setBSvgId(e.target.value)}
                  placeholder="Overview SVG ID (optional)"
                  aria-label="Building overview SVG ID"
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm font-mono"
                />
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={/^#[0-9a-fA-F]{6}$/.test(bColor) ? bColor : "#4f46e5"}
                    onChange={(e) => setBColor(e.target.value)}
                    aria-label="Building accent color picker"
                    className="h-9 w-11 rounded border border-slate-300 dark:border-slate-700 bg-white p-0.5"
                  />
                  <input
                    type="text"
                    value={bColor}
                    onChange={(e) => setBColor(e.target.value)}
                    placeholder="#4f46e5"
                    aria-label="Building accent hex color"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm font-mono"
                  />
                </div>
              </div>
              <input
                type="text"
                value={bDesc}
                onChange={(e) => setBDesc(e.target.value)}
                placeholder="Description (optional)"
                aria-label="Building description"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="submit"
                  disabled={buildingSaveMutation.isPending}
                  className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {buildingSaveMutation.isPending
                    ? "Saving..."
                    : editingBuilding
                    ? "Save Building"
                    : "Create Building"}
                </button>
              </div>
            </form>
          )}

          {buildingsQuery.isLoading ? (
            <p className="text-sm text-slate-500">Loading buildings...</p>
          ) : (
            <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 lg:grid-cols-3">
              {buildings.map((b) => {
                const isSelected = b.id === selectedBuildingId;
                return (
                  <div
                    key={b.id}
                    className={`rounded-xl border p-3.5 transition-colors ${
                      isSelected
                        ? "border-indigo-400 bg-indigo-50/50 dark:border-indigo-500 dark:bg-indigo-950/30"
                        : "border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/40"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => setSelectedBuildingId(b.id)}
                        className="flex min-w-0 items-center gap-2 text-left"
                      >
                        <span
                          className="h-3 w-3 shrink-0 rounded-full"
                          style={{ backgroundColor: b.accent_color || "#4f46e5" }}
                        />
                        <div className="min-w-0">
                          <p className="truncate text-sm font-bold text-slate-900 dark:text-white">
                            {b.name}
                          </p>
                          <p className="text-[11px] font-mono text-slate-500">
                            {b.code}
                            {b.campus_svg_element_id ? ` • ${b.campus_svg_element_id}` : ""}
                          </p>
                        </div>
                      </button>
                      <span
                        className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          b.is_active
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                            : "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }`}
                      >
                        {b.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                    <div className="mt-3 flex items-center justify-between gap-2 text-[11px]">
                      <span className="text-slate-500">
                        {b.floor_count} floors • {b.room_count} rooms
                      </span>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setSelectedBuildingId(b.id)}
                          className="rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1 font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100"
                        >
                          Manage
                        </button>
                        <button
                          type="button"
                          onClick={() => openEditBuilding(b)}
                          aria-label={`Edit ${b.name}`}
                          className="rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-1 text-slate-600 hover:bg-slate-100"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleToggleBuilding(b)}
                          className={`rounded-md px-2 py-1 font-semibold ${
                            b.is_active
                              ? "border border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100"
                              : "border border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                          }`}
                        >
                          {b.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        {/* 2. Floors & Floor-Plan SVG Management */}
        {selectedBuilding && (
          <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  Floors in {selectedBuilding.name} ({floors.length})
                </h3>
              </div>
              <button
                type="button"
                onClick={openAddFloor}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Floor
              </button>
            </div>

            {floorFormOpen && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  floorSaveMutation.mutate();
                }}
                className="flex flex-col gap-3 rounded-xl border border-indigo-200 dark:border-indigo-900 bg-indigo-50/40 dark:bg-slate-950 p-4 sm:flex-row sm:items-end"
              >
                <div className="w-full sm:w-36">
                  <label
                    htmlFor="floor-number-input"
                    className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
                  >
                    Floor Number *
                  </label>
                  <input
                    id="floor-number-input"
                    type="number"
                    required
                    step={1}
                    value={fNumber}
                    onChange={(e) => setFNumber(e.target.value)}
                    placeholder="e.g. -1, 0, 1"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
                  />
                </div>
                <div className="flex-1">
                  <label
                    htmlFor="floor-label-input"
                    className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
                  >
                    Floor Label *
                  </label>
                  <input
                    id="floor-label-input"
                    type="text"
                    required
                    maxLength={80}
                    value={fLabel}
                    onChange={(e) => setFLabel(e.target.value)}
                    placeholder="e.g. Basement 1, Ground Floor, Third Floor"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
                  />
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setFloorFormOpen(false);
                      setEditingFloor(null);
                    }}
                    className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs font-semibold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={floorSaveMutation.isPending}
                    className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {editingFloor ? "Save Floor" : "Create Floor"}
                  </button>
                </div>
              </form>
            )}

            <div className="flex flex-wrap gap-2">
              {floors.map((fl) => {
                const isSelected = fl.id === selectedFloorId;
                return (
                  <div
                    key={fl.id}
                    className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs ${
                      isSelected
                        ? "border-indigo-500 bg-indigo-50 text-indigo-900 dark:bg-indigo-950/60 dark:text-indigo-200"
                        : "border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-700 dark:text-slate-200"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedFloorId(fl.id)}
                      className="font-semibold"
                    >
                      {shortFloorBadge(fl.floor_number)} — {fl.label} ({fl.room_count})
                      {!fl.is_active && " [Inactive]"}
                    </button>
                    <button
                      type="button"
                      onClick={() => openEditFloor(fl)}
                      aria-label={`Edit ${fl.label}`}
                      className="rounded p-0.5 text-slate-400 hover:bg-white hover:text-slate-700"
                    >
                      <Pencil className="h-3 w-3" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleToggleFloor(fl)}
                      className="text-[10px] font-semibold text-amber-700 dark:text-amber-400 hover:underline"
                    >
                      {fl.is_active ? "Off" : "On"}
                    </button>
                  </div>
                );
              })}
            </div>

            {/* Floor-Plan SVG Upload Strip */}
            {selectedFloor && (
              <form
                onSubmit={handleSvgUpload}
                className="flex flex-col gap-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/50 p-4 md:flex-row md:items-center md:justify-between"
              >
                <div className="space-y-0.5">
                  <p className="text-xs font-bold text-slate-800 dark:text-slate-200">
                    Floor-Plan SVG for {selectedFloor.label}
                  </p>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    {selectedFloor.has_floor_plan
                      ? `Stored: ${selectedFloor.svg_filename}`
                      : "No SVG uploaded yet."}{" "}
                    • Sanitized .svg only (max 2 MB).
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".svg,image/svg+xml"
                    aria-label="Choose floor-plan SVG file"
                    onChange={(e) => setSvgFile(e.target.files?.[0] ?? null)}
                    className="text-xs text-slate-600 dark:text-slate-300 file:mr-2 file:rounded-lg file:border file:border-slate-300 file:bg-white file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-slate-700"
                  />
                  <button
                    type="submit"
                    disabled={svgUploadMutation.isPending || !svgFile}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 dark:bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-700 disabled:opacity-40"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    {svgUploadMutation.isPending ? "Uploading..." : "Upload / Replace SVG"}
                  </button>
                  {selectedFloor.has_floor_plan && (
                    <Link
                      to={`/campus-map?building=${selectedBuilding.code}&floor=${selectedFloor.floor_number}`}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50"
                    >
                      Preview
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  )}
                </div>
              </form>
            )}
          </section>
        )}

        {/* 3. Rooms Management Table */}
        {selectedFloor && (
          <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Rooms on {selectedFloor.label} ({filteredRooms.length} / {rooms.length})
              </h3>
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative">
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                  <input
                    type="search"
                    value={roomSearch}
                    onChange={(e) => setRoomSearch(e.target.value)}
                    placeholder="Filter rooms..."
                    aria-label="Filter rooms"
                    className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 py-1.5 pl-8 pr-3 text-xs"
                  />
                </div>
                <select
                  value={roomStatusFilter}
                  onChange={(e) =>
                    setRoomStatusFilter(e.target.value as "all" | "active" | "inactive")
                  }
                  aria-label="Filter rooms by status"
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
                >
                  <option value="all">All statuses</option>
                  <option value="active">Active only</option>
                  <option value="inactive">Inactive only</option>
                </select>
                <button
                  type="button"
                  onClick={() => {
                    setRoomModalMode("create");
                    setEditingRoom(null);
                    setRoomModalError(null);
                    setRoomModalOpen(true);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Room
                </button>
              </div>
            </div>

            {floorDetailQuery.isLoading ? (
              <p className="text-sm text-slate-500">Loading rooms...</p>
            ) : filteredRooms.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-500">No rooms match this filter.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-[11px] uppercase tracking-wider text-slate-500">
                      <th className="py-2 pr-3">Code</th>
                      <th className="py-2 pr-3">Display Name</th>
                      <th className="py-2 pr-3">Type</th>
                      <th className="py-2 pr-3">SVG ID</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {filteredRooms.map((room) => {
                      const meta = ROOM_TYPE_META[room.room_type];
                      return (
                        <tr key={room.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                          <td className="py-2.5 pr-3 font-mono font-semibold text-slate-700 dark:text-slate-300">
                            {room.room_number}
                          </td>
                          <td className="py-2.5 pr-3 font-semibold text-slate-900 dark:text-white">
                            {room.name}
                          </td>
                          <td className="py-2.5 pr-3">
                            <span
                              className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-semibold ${meta.badgeClass}`}
                            >
                              {meta.label}
                            </span>
                          </td>
                          <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-500">
                            {room.svg_element_id || (
                              <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-sans font-semibold text-amber-800">
                                Unmapped
                              </span>
                            )}
                          </td>
                          <td className="py-2.5 pr-3">
                            <span
                              className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                room.is_active
                                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                                  : "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                              }`}
                            >
                              {room.is_active ? "Active" : "Inactive"}
                            </span>
                          </td>
                          <td className="py-2.5 text-right">
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => {
                                  setRoomModalMode("edit");
                                  setEditingRoom(room);
                                  setRoomModalError(null);
                                  setRoomModalOpen(true);
                                }}
                                className="rounded-md border border-slate-200 dark:border-slate-700 px-2 py-1 font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
                              >
                                Edit
                              </button>
                              <button
                                type="button"
                                onClick={() => handleToggleRoom(room)}
                                className={`rounded-md px-2 py-1 font-semibold ${
                                  room.is_active
                                    ? "border border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100"
                                    : "border border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                                }`}
                              >
                                {room.is_active ? "Deactivate" : "Reactivate"}
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        )}
      </div>

      <CampusMapRoomModal
        open={roomModalOpen}
        mode={roomModalMode}
        floorLabel={
          selectedBuilding && selectedFloor
            ? `${selectedBuilding.name} — ${selectedFloor.label}`
            : ""
        }
        initialRoom={editingRoom}
        departments={departmentsQuery.data ?? []}
        svgElements={svgElementsQuery.data ?? []}
        hasFloorPlanSvg={Boolean(selectedFloor?.has_floor_plan)}
        isSubmitting={roomSaveMutation.isPending}
        errorMessage={roomModalError}
        onClose={() => {
          setRoomModalOpen(false);
          setEditingRoom(null);
          setRoomModalError(null);
        }}
        onSubmit={(payload) => roomSaveMutation.mutate(payload)}
      />
    </AppLayout>
  );
}
