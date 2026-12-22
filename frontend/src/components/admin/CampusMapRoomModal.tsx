import { useEffect, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import type { Department } from "../../types/admin";
import { ROOM_TYPE_META, type CampusRoom, type RoomType } from "../../types/campusMap";
import type { RoomPayload, SvgElementInfo } from "../../services/adminCampusMapService";

interface CampusMapRoomModalProps {
  open: boolean;
  mode: "create" | "edit";
  floorLabel: string;
  initialRoom?: CampusRoom | null;
  departments: Department[];
  svgElements: SvgElementInfo[];
  hasFloorPlanSvg: boolean;
  isSubmitting: boolean;
  errorMessage: string | null;
  onClose: () => void;
  onSubmit: (
    payload: Required<Pick<RoomPayload, "room_number" | "name" | "room_type">> & RoomPayload
  ) => void;
}

const ROOM_TYPE_OPTIONS: RoomType[] = [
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

export function CampusMapRoomModal({
  open,
  mode,
  floorLabel,
  initialRoom,
  departments,
  svgElements,
  hasFloorPlanSvg,
  isSubmitting,
  errorMessage,
  onClose,
  onSubmit,
}: CampusMapRoomModalProps) {
  const [roomNumber, setRoomNumber] = useState("");
  const [name, setName] = useState("");
  const [roomType, setRoomType] = useState<RoomType>("CLASSROOM");
  const [departmentId, setDepartmentId] = useState<string>("");
  const [svgElementId, setSvgElementId] = useState("");
  const [capacity, setCapacity] = useState("");
  const [description, setDescription] = useState("");
  const [isActive, setIsActive] = useState(true);

  useEffect(() => {
    if (!open) return;
    if (mode === "edit" && initialRoom) {
      setRoomNumber(initialRoom.room_number);
      setName(initialRoom.name);
      setRoomType(initialRoom.room_type);
      setDepartmentId(initialRoom.department_id ? String(initialRoom.department_id) : "");
      setSvgElementId(initialRoom.svg_element_id || "");
      setCapacity(initialRoom.capacity !== null ? String(initialRoom.capacity) : "");
      setDescription(initialRoom.description || "");
      setIsActive(initialRoom.is_active);
    } else {
      setRoomNumber("");
      setName("");
      setRoomType("CLASSROOM");
      setDepartmentId("");
      setSvgElementId("");
      setCapacity("");
      setDescription("");
      setIsActive(true);
    }
  }, [open, mode, initialRoom]);

  if (!open) return null;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const parsedCapacity = capacity.trim() === "" ? null : Number(capacity.trim());
    onSubmit({
      room_number: roomNumber.trim(),
      name: name.trim(),
      room_type: roomType,
      department_id: departmentId ? Number(departmentId) : null,
      svg_element_id: svgElementId.trim() || null,
      capacity: parsedCapacity !== null && !Number.isNaN(parsedCapacity) ? parsedCapacity : null,
      description: description.trim() || null,
      is_active: isActive,
    });
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="room-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
    >
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 px-5 py-4">
          <div>
            <h3 id="room-modal-title" className="text-base font-bold text-slate-900 dark:text-white">
              {mode === "edit" ? "Edit Room" : "Add Room"}
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">{floorLabel}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close room modal"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5 max-h-[75vh] overflow-y-auto">
          {errorMessage && (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/50 px-3 py-2 text-xs text-rose-700 dark:text-rose-300"
            >
              {errorMessage}
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="room-number-input"
                className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
              >
                Room Number / Code *
              </label>
              <input
                id="room-number-input"
                type="text"
                required
                maxLength={40}
                value={roomNumber}
                onChange={(e) => setRoomNumber(e.target.value)}
                placeholder="e.g. ADMIN-1F-LIB"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="room-type-select"
                className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
              >
                Room Type *
              </label>
              <select
                id="room-type-select"
                value={roomType}
                onChange={(e) => setRoomType(e.target.value as RoomType)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 focus:border-indigo-500 focus:outline-none"
              >
                {ROOM_TYPE_OPTIONS.map((rt) => (
                  <option key={rt} value={rt}>
                    {ROOM_TYPE_META[rt].label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="room-name-input"
              className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
            >
              Display Name *
            </label>
            <input
              id="room-name-input"
              type="text"
              required
              maxLength={150}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Central Library / COET Library"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="room-dept-select"
                className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
              >
                Department (optional)
              </label>
              <select
                id="room-dept-select"
                value={departmentId}
                onChange={(e) => setDepartmentId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 focus:border-indigo-500 focus:outline-none"
              >
                <option value="">None (Unassigned)</option>
                {departments.map((d) => (
                  <option key={d.id} value={String(d.id)}>
                    {d.name} ({d.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="room-capacity-input"
                className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
              >
                Capacity (optional)
              </label>
              <input
                id="room-capacity-input"
                type="number"
                min={0}
                step={1}
                value={capacity}
                onChange={(e) => setCapacity(e.target.value)}
                placeholder="e.g. 60"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="room-svg-element-select"
              className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
            >
              Mapped SVG Element ID (optional)
            </label>
            {hasFloorPlanSvg && svgElements.length > 0 ? (
              <select
                id="room-svg-element-select"
                value={svgElementId}
                onChange={(e) => setSvgElementId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm font-mono text-slate-900 dark:text-slate-100 focus:border-indigo-500 focus:outline-none"
              >
                <option value="">Unmapped (no SVG highlight)</option>
                {svgElements.map((el) => {
                  const mappedToOther =
                    el.mapped_room && el.mapped_room.room_id !== initialRoom?.id;
                  return (
                    <option key={el.id} value={el.id} disabled={Boolean(mappedToOther)}>
                      {el.id} ({el.tag})
                      {el.mapped_room
                        ? mappedToOther
                          ? ` — mapped to ${el.mapped_room.room_number}`
                          : " — current"
                        : ""}
                    </option>
                  );
                })}
              </select>
            ) : (
              <input
                id="room-svg-element-select"
                type="text"
                maxLength={80}
                value={svgElementId}
                onChange={(e) => setSvgElementId(e.target.value)}
                placeholder="Upload a floor SVG to pick from detected IDs"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm font-mono text-slate-900 dark:text-slate-100 focus:border-indigo-500 focus:outline-none"
              />
            )}
          </div>

          <div>
            <label
              htmlFor="room-description-input"
              className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
            >
              Description / Notes (optional)
            </label>
            <textarea
              id="room-description-input"
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional accessibility, location, or usage note"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 dark:text-slate-300">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            Active (visible to students in Campus Map &amp; Search)
          </label>

          <div className="flex items-center justify-end gap-2 border-t border-slate-200 dark:border-slate-800 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 dark:border-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {isSubmitting ? "Saving..." : mode === "edit" ? "Save Changes" : "Create Room"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
