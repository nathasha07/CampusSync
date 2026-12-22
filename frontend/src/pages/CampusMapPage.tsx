import { useCallback, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import {
  ArrowLeft,
  Building2,
  ChevronRight,
  Info,
  Layers,
  Loader2,
  MapPin,
  Search,
  Users,
  X,
} from "lucide-react";
import { InteractiveSvgViewer } from "../components/InteractiveSvgViewer";
import { AppLayout } from "../layouts/AppLayout";
import { extractApiErrorMessage } from "../services/apiClient";
import {
  fetchBuildingFloors,
  fetchCampusOverview,
  fetchFloorDetail,
  fetchFloorSvgText,
  fetchOverviewSvgText,
  searchCampusRooms,
} from "../services/campusMapService";
import {
  OVERVIEW_LANDMARKS,
  ROOM_TYPE_META,
  type CampusBuildingSummary,
  type CampusLandmarkInfo,
  type CampusRoom,
  type CampusRoomWithContext,
  type RoomType,
} from "../types/campusMap";

function shortFloorBadge(floorNumber: number): string {
  if (floorNumber === 0) return "GF";
  if (floorNumber > 0) return `${floorNumber}F`;
  return `B${Math.abs(floorNumber)}`;
}

const ROOM_TYPE_FILTER_OPTIONS: RoomType[] = [
  "CLASSROOM",
  "LAB",
  "LIBRARY",
  "SEMINAR_HALL",
  "AUDITORIUM",
  "FACULTY_ROOM",
  "OFFICE",
  "COMMON_ROOM",
  "RESTROOM",
  "OTHER",
];

export function CampusMapPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const buildingParam = searchParams.get("building")?.toUpperCase() || null;
  const floorParamRaw = searchParams.get("floor");
  const floorParam = floorParamRaw !== null ? Number(floorParamRaw) : null;
  const roomParam = searchParams.get("room") || null;

  const [selectedLandmark, setSelectedLandmark] = useState<CampusLandmarkInfo | null>(null);
  const [searchInput, setSearchInput] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [searchBuildingFilter, setSearchBuildingFilter] = useState<string>("");
  const [searchTypeFilter, setSearchTypeFilter] = useState<RoomType | "">("");
  const [searchOpen, setSearchOpen] = useState(false);

  // Debounce search query cleanly (200ms)
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
    }, 200);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  // 1. Overview metadata + active buildings
  const overviewQuery = useQuery({
    queryKey: ["campus-map", "overview"],
    queryFn: fetchCampusOverview,
    staleTime: 60_000,
  });

  const buildings = overviewQuery.data?.buildings ?? [];

  const activeBuilding: CampusBuildingSummary | null = useMemo(() => {
    if (!buildingParam) return null;
    return buildings.find((b) => b.code.toUpperCase() === buildingParam) ?? null;
  }, [buildingParam, buildings]);

  // 2. Overview SVG text (fetched only when overview is shown)
  const overviewSvgQuery = useQuery({
    queryKey: ["campus-map", "overview-svg"],
    queryFn: fetchOverviewSvgText,
    enabled: Boolean(overviewQuery.data?.has_overview_svg) && !activeBuilding,
    staleTime: 60_000,
  });

  // 3. Floors for selected building
  const floorsQuery = useQuery({
    queryKey: ["campus-map", "floors", activeBuilding?.id],
    queryFn: () => fetchBuildingFloors(activeBuilding!.id),
    enabled: Boolean(activeBuilding),
    staleTime: 60_000,
  });

  const floors = useMemo(() => {
    const list = floorsQuery.data ?? [];
    return [...list].sort((a, b) => a.floor_number - b.floor_number);
  }, [floorsQuery.data]);

  const activeFloor = useMemo(() => {
    if (floors.length === 0) return null;
    if (floorParam !== null && !Number.isNaN(floorParam)) {
      const matched = floors.find((f) => f.floor_number === floorParam);
      if (matched) return matched;
    }
    return floors.find((f) => f.floor_number === 0) ?? floors[0];
  }, [floorParam, floors]);

  // 4. Active floor detail (includes rooms)
  const floorDetailQuery = useQuery({
    queryKey: ["campus-map", "floor-detail", activeFloor?.id],
    queryFn: () => fetchFloorDetail(activeFloor!.id),
    enabled: Boolean(activeFloor),
    staleTime: 60_000,
  });

  const floorRooms = floorDetailQuery.data?.rooms ?? [];

  // 5. Active floor SVG text
  const floorSvgQuery = useQuery({
    queryKey: ["campus-map", "floor-svg", activeFloor?.id],
    queryFn: () => fetchFloorSvgText(activeFloor!.id),
    enabled: Boolean(activeFloor?.has_floor_plan),
    staleTime: 60_000,
  });

  const selectedRoom: CampusRoom | null = useMemo(() => {
    if (!roomParam) return null;
    return floorRooms.find((r) => r.svg_element_id === roomParam) ?? null;
  }, [floorRooms, roomParam]);

  // 6. Global room search
  const searchEnabled =
    debouncedQuery.length >= 2 || Boolean(searchBuildingFilter) || Boolean(searchTypeFilter);
  const searchQuery = useQuery({
    queryKey: ["campus-map", "search", debouncedQuery, searchBuildingFilter, searchTypeFilter],
    queryFn: () =>
      searchCampusRooms({
        q: debouncedQuery,
        building_id: searchBuildingFilter || undefined,
        room_type: searchTypeFilter || undefined,
      }),
    enabled: searchEnabled,
  });
  const searchResults = searchQuery.data ?? [];

  // Navigation helpers (synced to URL params)
  const goToOverview = useCallback(() => {
    setSelectedLandmark(null);
    setSearchParams({}, { replace: false });
  }, [setSearchParams]);

  const goToBuilding = useCallback(
    (code: string, floorNumber?: number, roomSvgId?: string | null) => {
      setSelectedLandmark(null);
      const next = new URLSearchParams();
      next.set("building", code.toUpperCase());
      if (floorNumber !== undefined) next.set("floor", String(floorNumber));
      if (roomSvgId) next.set("room", roomSvgId);
      setSearchParams(next, { replace: false });
    },
    [setSearchParams]
  );

  const selectRoomOnCurrentFloor = useCallback(
    (svgElementId: string) => {
      if (!activeBuilding || !activeFloor) return;
      const next = new URLSearchParams();
      next.set("building", activeBuilding.code);
      next.set("floor", String(activeFloor.floor_number));
      next.set("room", svgElementId);
      setSearchParams(next, { replace: true });
    },
    [activeBuilding, activeFloor, setSearchParams]
  );

  const handleSelectSearchResult = useCallback(
    (room: CampusRoomWithContext) => {
      if (!room.building || !room.floor) return;
      setSearchOpen(false);
      goToBuilding(room.building.code, room.floor.floor_number, room.svg_element_id);
    },
    [goToBuilding]
  );

  // Interactive SVG ID maps
  const buildingBySvgId = useMemo(() => {
    const map = new Map<string, CampusBuildingSummary>();
    for (const b of buildings) {
      if (b.campus_svg_element_id) map.set(b.campus_svg_element_id, b);
    }
    return map;
  }, [buildings]);

  const overviewInteractiveIds = useMemo(() => {
    const ids = new Set<string>(buildingBySvgId.keys());
    for (const key of Object.keys(OVERVIEW_LANDMARKS)) {
      ids.add(key);
    }
    return ids;
  }, [buildingBySvgId]);

  const roomBySvgId = useMemo(() => {
    const map = new Map<string, CampusRoom>();
    for (const r of floorRooms) {
      if (r.svg_element_id) map.set(r.svg_element_id, r);
    }
    return map;
  }, [floorRooms]);

  const floorInteractiveIds = useMemo(() => new Set(roomBySvgId.keys()), [roomBySvgId]);

  const handleOverviewElementSelect = useCallback(
    (svgId: string) => {
      const building = buildingBySvgId.get(svgId);
      if (building) {
        goToBuilding(building.code);
        return;
      }
      const landmark = OVERVIEW_LANDMARKS[svgId];
      if (landmark) {
        setSelectedLandmark(landmark);
      }
    },
    [buildingBySvgId, goToBuilding]
  );

  const getOverviewTooltip = useCallback(
    (svgId: string): string | null => {
      const b = buildingBySvgId.get(svgId);
      if (b) {
        return `${b.name} — ${b.floor_count} floor${b.floor_count === 1 ? "" : "s"}, ${b.room_count} rooms (click to explore)`;
      }
      const lm = OVERVIEW_LANDMARKS[svgId];
      if (lm) {
        return `${lm.name} (${lm.category})`;
      }
      return null;
    },
    [buildingBySvgId]
  );

  const getFloorTooltip = useCallback(
    (svgId: string): string | null => {
      const r = roomBySvgId.get(svgId);
      if (!r) return null;
      return `${r.name} • ${ROOM_TYPE_META[r.room_type]?.label ?? r.room_type}`;
    },
    [roomBySvgId]
  );

  const clearSearch = () => {
    setSearchInput("");
    setDebouncedQuery("");
    setSearchBuildingFilter("");
    setSearchTypeFilter("");
    setSearchOpen(false);
  };

  const accentColor = activeBuilding?.accent_color || "#4f46e5";

  return (
    <AppLayout title="Campus Map">
      <div className="space-y-5">
        {/* Top Header + Global Room Search Bar */}
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 sm:p-5 shadow-sm">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                COET Interactive Campus Navigator
              </h2>
              <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400">
                Explore campus buildings, switch indoor floors (including basements), and jump straight to any classroom, lab, or library.
              </p>
            </div>
            {activeBuilding && (
              <button
                type="button"
                onClick={goToOverview}
                className="inline-flex items-center gap-1.5 self-start rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back to Campus Overview
              </button>
            )}
          </div>

          {/* Search & Filters */}
          <div className="relative mt-4 flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={searchInput}
                onChange={(e) => {
                  setSearchInput(e.target.value);
                  setSearchOpen(true);
                }}
                onFocus={() => setSearchOpen(true)}
                placeholder='Search rooms (e.g. "COET Library", "CS1", "DSP Lab", "Seminar Hall")'
                aria-label="Search campus rooms"
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 py-2.5 pl-9 pr-9 text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
              {(searchInput || searchBuildingFilter || searchTypeFilter) && (
                <button
                  type="button"
                  onClick={clearSearch}
                  aria-label="Clear search"
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>

            <select
              value={searchBuildingFilter}
              onChange={(e) => {
                setSearchBuildingFilter(e.target.value);
                setSearchOpen(true);
              }}
              aria-label="Filter search by building"
              className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2.5 text-sm text-slate-700 dark:text-slate-200 focus:border-indigo-500 focus:outline-none"
            >
              <option value="">All buildings</option>
              {buildings.map((b) => (
                <option key={b.id} value={String(b.id)}>
                  {b.name}
                </option>
              ))}
            </select>

            <select
              value={searchTypeFilter}
              onChange={(e) => {
                setSearchTypeFilter(e.target.value as RoomType | "");
                setSearchOpen(true);
              }}
              aria-label="Filter search by room type"
              className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2.5 text-sm text-slate-700 dark:text-slate-200 focus:border-indigo-500 focus:outline-none"
            >
              <option value="">All room types</option>
              {ROOM_TYPE_FILTER_OPTIONS.map((rt) => (
                <option key={rt} value={rt}>
                  {ROOM_TYPE_META[rt].label}
                </option>
              ))}
            </select>

            {/* Search Results Popover */}
            {searchOpen && searchEnabled && (
              <div className="absolute left-0 right-0 top-full z-30 mt-2 max-h-80 overflow-y-auto rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl">
                <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 px-3.5 py-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    {searchQuery.isFetching
                      ? "Searching..."
                      : `${searchResults.length} matching room${searchResults.length === 1 ? "" : "s"}`}
                  </span>
                  <button
                    type="button"
                    onClick={() => setSearchOpen(false)}
                    className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                  >
                    Close
                  </button>
                </div>
                {searchQuery.isError ? (
                  <p className="px-4 py-3 text-xs text-rose-600">
                    {extractApiErrorMessage(searchQuery.error, "Failed to search campus rooms.")}
                  </p>
                ) : searchResults.length === 0 && !searchQuery.isFetching ? (
                  <p className="px-4 py-6 text-center text-sm text-slate-500">
                    No rooms matched your search.
                  </p>
                ) : (
                  <ul className="divide-y divide-slate-100 dark:divide-slate-800">
                    {searchResults.map((room) => {
                      const meta = ROOM_TYPE_META[room.room_type];
                      return (
                        <li key={room.id}>
                          <button
                            type="button"
                            onClick={() => handleSelectSearchResult(room)}
                            className="flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left hover:bg-indigo-50/70 dark:hover:bg-slate-800"
                          >
                            <div className="min-w-0">
                              <p className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                                {room.name}
                              </p>
                              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                                <span
                                  className="mr-1.5 inline-block h-2 w-2 rounded-full"
                                  style={{
                                    backgroundColor: room.building?.accent_color || "#4f46e5",
                                  }}
                                />
                                {room.building?.name} • {room.floor?.label} ({room.room_number})
                              </p>
                            </div>
                            <span
                              className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${meta.badgeClass}`}
                            >
                              {meta.label}
                            </span>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            )}
          </div>
        </section>

        {/* Breadcrumb & Building / Floor Tabs */}
        {activeBuilding && (
          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-4 py-3 shadow-sm">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <nav aria-label="Campus map breadcrumb" className="flex flex-wrap items-center gap-1.5 text-sm">
                <button
                  type="button"
                  onClick={goToOverview}
                  className="font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                >
                  Campus Overview
                </button>
                <ChevronRight className="h-4 w-4 text-slate-400" />
                <span className="inline-flex items-center gap-1.5 font-bold text-slate-900 dark:text-white">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: accentColor }}
                  />
                  {activeBuilding.name}
                </span>
                {activeFloor && (
                  <>
                    <ChevronRight className="h-4 w-4 text-slate-400" />
                    <span className="font-medium text-slate-600 dark:text-slate-300">
                      {activeFloor.label}
                    </span>
                  </>
                )}
              </nav>

              {/* Floor selector tabs */}
              <div
                role="tablist"
                aria-label="Select floor"
                className="flex flex-wrap items-center gap-1.5"
              >
                <Layers className="mr-1 h-4 w-4 text-slate-400" />
                {floors.map((floor) => {
                  const isActive = activeFloor?.id === floor.id;
                  return (
                    <button
                      key={floor.id}
                      type="button"
                      role="tab"
                      aria-selected={isActive}
                      onClick={() => goToBuilding(activeBuilding.code, floor.floor_number)}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
                        isActive
                          ? "border-transparent text-white shadow-sm"
                          : "border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700"
                      }`}
                      style={isActive ? { backgroundColor: accentColor } : undefined}
                    >
                      {shortFloorBadge(floor.floor_number)} — {floor.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </section>
        )}

        {/* Main Split Layout: Map Stage + Contextual Side Panel */}
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1fr_320px]">
          {/* Left: Interactive SVG Stage */}
          <div className="min-w-0">
            {overviewQuery.isLoading ? (
              <div className="flex h-96 items-center justify-center rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
                <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
                <span className="ml-2 text-sm text-slate-500">Loading COET Campus Map...</span>
              </div>
            ) : overviewQuery.isError ? (
              <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
                {extractApiErrorMessage(overviewQuery.error, "Failed to load campus map overview.")}
              </div>
            ) : !activeBuilding ? (
              overviewSvgQuery.isLoading ? (
                <div className="flex h-96 items-center justify-center rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
                  <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
                  <span className="ml-2 text-sm text-slate-500">Loading campus overview map...</span>
                </div>
              ) : overviewSvgQuery.isError || !overviewSvgQuery.data ? (
                <div className="rounded-2xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800">
                  Campus overview map is not available right now. Use the building list on the right to browse indoor floor plans.
                </div>
              ) : (
                <InteractiveSvgViewer
                  svgText={overviewSvgQuery.data}
                  interactiveIds={overviewInteractiveIds}
                  selectedId={selectedLandmark?.id ?? null}
                  highlightColor="#4f46e5"
                  resetKey="overview"
                  canvasBg="#f5f8f2"
                  getTooltip={getOverviewTooltip}
                  onElementSelect={handleOverviewElementSelect}
                  ariaLabel="COET Campus Overview Map"
                />
              )
            ) : floorsQuery.isLoading || floorSvgQuery.isLoading ? (
              <div className="flex h-96 items-center justify-center rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
                <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
                <span className="ml-2 text-sm text-slate-500">Loading indoor floor plan...</span>
              </div>
            ) : !activeFloor || !activeFloor.has_floor_plan || !floorSvgQuery.data ? (
              <div className="rounded-2xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800">
                No indoor floor plan SVG is uploaded for this floor yet.
              </div>
            ) : (
              <InteractiveSvgViewer
                svgText={floorSvgQuery.data}
                interactiveIds={floorInteractiveIds}
                selectedId={selectedRoom?.svg_element_id ?? roomParam}
                highlightColor={accentColor}
                resetKey={`floor-${activeFloor.id}`}
                canvasBg="#f8fafc"
                getTooltip={getFloorTooltip}
                onElementSelect={selectRoomOnCurrentFloor}
                ariaLabel={`${activeBuilding.name} ${activeFloor.label} floor plan`}
              />
            )}
          </div>

          {/* Right: Building Directory / Landmark Info / Room Details */}
          <aside className="space-y-4">
            {!activeBuilding ? (
              <>
                {selectedLandmark && (
                  <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span
                          className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white"
                          style={{ backgroundColor: selectedLandmark.accent }}
                        >
                          <Info className="h-3 w-3" />
                          {selectedLandmark.category}
                        </span>
                        <h3 className="mt-2 text-base font-bold text-slate-900 dark:text-white">
                          {selectedLandmark.name}
                        </h3>
                      </div>
                      <button
                        type="button"
                        onClick={() => setSelectedLandmark(null)}
                        aria-label="Close landmark details"
                        className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                      {selectedLandmark.description}
                    </p>
                  </div>
                )}

                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm">
                  <div className="mb-3 flex items-center gap-2">
                    <Building2 className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      Campus Buildings ({buildings.length})
                    </h3>
                  </div>
                  <div className="space-y-2">
                    {buildings.map((b) => (
                      <button
                        key={b.id}
                        type="button"
                        onClick={() => goToBuilding(b.code)}
                        className="flex w-full items-center justify-between gap-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/50 p-3 text-left transition-colors hover:border-indigo-300 hover:bg-indigo-50/50 dark:hover:bg-slate-800"
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <span
                            className="h-3 w-3 shrink-0 rounded-full"
                            style={{ backgroundColor: b.accent_color || "#4f46e5" }}
                          />
                          <div className="min-w-0">
                            <p className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                              {b.name}
                            </p>
                            <p className="text-[11px] text-slate-500 dark:text-slate-400">
                              {b.floor_count} floors • {b.room_count} rooms
                            </p>
                          </div>
                        </div>
                        <ChevronRight className="h-4 w-4 shrink-0 text-slate-400" />
                      </button>
                    ))}
                  </div>
                </div>
              </>
            ) : (
              <>
                {/* Selected Room Details Card */}
                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm">
                  {selectedRoom ? (
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <span
                          className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                            ROOM_TYPE_META[selectedRoom.room_type].badgeClass
                          }`}
                        >
                          {ROOM_TYPE_META[selectedRoom.room_type].label}
                        </span>
                        <button
                          type="button"
                          onClick={() => goToBuilding(activeBuilding.code, activeFloor?.floor_number)}
                          aria-label="Clear room selection"
                          className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                        >
                          <X className="h-4 w-4" />
                        </button>
                      </div>
                      <h3 className="mt-2.5 text-base font-bold text-slate-900 dark:text-white">
                        {selectedRoom.name}
                      </h3>
                      <p className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-slate-500 dark:text-slate-400">
                        <MapPin className="h-3.5 w-3.5" />
                        {activeBuilding.name} • {activeFloor?.label}
                      </p>

                      <dl className="mt-3 space-y-1.5 border-t border-slate-100 dark:border-slate-800 pt-3 text-xs">
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-500">Room Code</dt>
                          <dd className="font-mono font-semibold text-slate-800 dark:text-slate-200">
                            {selectedRoom.room_number}
                          </dd>
                        </div>
                        {selectedRoom.department && (
                          <div className="flex justify-between gap-2">
                            <dt className="text-slate-500">Department</dt>
                            <dd className="font-semibold text-slate-800 dark:text-slate-200">
                              {selectedRoom.department.name}
                            </dd>
                          </div>
                        )}
                        {selectedRoom.capacity !== null && (
                          <div className="flex justify-between gap-2">
                            <dt className="inline-flex items-center gap-1 text-slate-500">
                              <Users className="h-3 w-3" /> Capacity
                            </dt>
                            <dd className="font-semibold text-slate-800 dark:text-slate-200">
                              {selectedRoom.capacity} seats
                            </dd>
                          </div>
                        )}
                      </dl>

                      {selectedRoom.description && (
                        <p className="mt-3 rounded-lg bg-slate-50 dark:bg-slate-950 p-2.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                          {selectedRoom.description}
                        </p>
                      )}
                    </div>
                  ) : (
                    <div className="py-3 text-center">
                      <MapPin className="mx-auto h-6 w-6 text-slate-300 dark:text-slate-600" />
                      <p className="mt-2 text-xs font-semibold text-slate-700 dark:text-slate-200">
                        Select any room on the floor plan
                      </p>
                      <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                        Click a highlighted shape or pick from the list below to view room details.
                      </p>
                    </div>
                  )}
                </div>

                {/* Rooms on Current Floor List */}
                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm">
                  <div className="mb-2.5 flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      {activeFloor ? `${activeFloor.label} Rooms` : "Rooms"}
                    </h3>
                    <span className="rounded-full bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                      {floorRooms.length}
                    </span>
                  </div>
                  <div className="max-h-80 space-y-1.5 overflow-y-auto pr-1">
                    {floorRooms.map((room) => {
                      const isSelected = selectedRoom?.id === room.id;
                      const meta = ROOM_TYPE_META[room.room_type];
                      return (
                        <button
                          key={room.id}
                          type="button"
                          onClick={() =>
                            room.svg_element_id && selectRoomOnCurrentFloor(room.svg_element_id)
                          }
                          className={`flex w-full items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-left text-xs transition-colors ${
                            isSelected
                              ? "border-indigo-400 bg-indigo-50 text-indigo-900 dark:border-indigo-500 dark:bg-indigo-950/60 dark:text-indigo-200"
                              : "border-transparent hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                          }`}
                        >
                          <div className="flex min-w-0 items-center gap-2">
                            <span className={`h-2 w-2 shrink-0 rounded-full ${meta.dotClass}`} />
                            <span className="truncate font-semibold">{room.name}</span>
                          </div>
                          <span className="shrink-0 font-mono text-[10px] text-slate-400">
                            {meta.label}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </>
            )}
          </aside>
        </div>
      </div>
    </AppLayout>
  );
}
