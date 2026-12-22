import {
  createElement,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
  type WheelEvent,
} from "react";
import { RotateCcw, ZoomIn, ZoomOut } from "lucide-react";

const SVG_NAMESPACE = "http://www.w3.org/2000/svg";
const ALLOWED_NAMESPACES = new Set(["", SVG_NAMESPACE]);

// Mirrors backend/app/utils/uploads.py SAFE_SVG_TAGS
const SAFE_SVG_TAGS = new Set([
  "svg",
  "g",
  "rect",
  "circle",
  "ellipse",
  "line",
  "polyline",
  "polygon",
  "path",
  "text",
  "tspan",
  "title",
  "desc",
]);

// Mirrors backend/app/utils/uploads.py SAFE_SVG_ATTRS mapped to React SVG props
const ATTR_NAME_MAP: Record<string, string> = {
  viewbox: "viewBox",
  width: "width",
  height: "height",
  x: "x",
  y: "y",
  x1: "x1",
  y1: "y1",
  x2: "x2",
  y2: "y2",
  cx: "cx",
  cy: "cy",
  r: "r",
  rx: "rx",
  ry: "ry",
  d: "d",
  points: "points",
  fill: "fill",
  "fill-opacity": "fillOpacity",
  "fill-rule": "fillRule",
  "clip-rule": "clipRule",
  stroke: "stroke",
  "stroke-width": "strokeWidth",
  "stroke-opacity": "strokeOpacity",
  "stroke-dasharray": "strokeDasharray",
  "stroke-linecap": "strokeLinecap",
  "stroke-linejoin": "strokeLinejoin",
  opacity: "opacity",
  transform: "transform",
  id: "id",
  class: "className",
  "font-size": "fontSize",
  "font-family": "fontFamily",
  "font-weight": "fontWeight",
  "text-anchor": "textAnchor",
  "dominant-baseline": "dominantBaseline",
  dx: "dx",
  dy: "dy",
  "letter-spacing": "letterSpacing",
  role: "role",
  "aria-label": "aria-label",
  preserveaspectratio: "preserveAspectRatio",
  "vector-effect": "vectorEffect",
  "data-room-id": "data-room-id",
  "data-building-id": "data-building-id",
  version: "version",
};

const SAFE_STYLE_PROP_MAP: Record<string, keyof CSSProperties> = {
  fill: "fill",
  "fill-opacity": "fillOpacity",
  "fill-rule": "fillRule",
  "clip-rule": "clipRule",
  stroke: "stroke",
  "stroke-width": "strokeWidth",
  "stroke-opacity": "strokeOpacity",
  "stroke-dasharray": "strokeDasharray",
  "stroke-dashoffset": "strokeDashoffset",
  "stroke-linecap": "strokeLinecap",
  "stroke-linejoin": "strokeLinejoin",
  opacity: "opacity",
  "font-size": "fontSize",
  "font-family": "fontFamily",
  "font-weight": "fontWeight",
  "font-style": "fontStyle",
  "text-anchor": "textAnchor",
  "dominant-baseline": "dominantBaseline",
  "letter-spacing": "letterSpacing",
  cursor: "cursor",
  display: "display",
  visibility: "visibility",
};

const UNSAFE_VALUE_RE =
  /(javascript:|vbscript:|data:|expression\(|@import|url\(|behavior:|-moz-binding)/i;
const ASCII_WS_CTRL_RE = /[\x00-\x20\x7f]+/g;
const CSS_FUNC_RE = /([a-zA-Z_-]+)\s*\(/g;
const SAFE_CSS_FUNCS = new Set(["rgb", "rgba", "hsl", "hsla"]);

function isSafeValue(raw: string): boolean {
  const normalized = raw.replace(ASCII_WS_CTRL_RE, "").replace(/\s+/g, "");
  return !UNSAFE_VALUE_RE.test(raw) && !UNSAFE_VALUE_RE.test(normalized);
}

function parseSafeStyle(rawStyle: string): CSSProperties | null {
  if (
    rawStyle.includes("\\") ||
    rawStyle.includes("/*") ||
    rawStyle.includes("*/") ||
    /[@{}<>]/.test(rawStyle)
  ) {
    return null;
  }
  const styleObj: Record<string, string> = {};
  for (const decl of rawStyle.split(";")) {
    const trimmed = decl.trim();
    if (!trimmed) continue;
    const colonIdx = trimmed.indexOf(":");
    if (colonIdx === -1) return null;
    const prop = trimmed.slice(0, colonIdx).trim().toLowerCase();
    const val = trimmed.slice(colonIdx + 1).trim();
    const reactKey = SAFE_STYLE_PROP_MAP[prop];
    if (!reactKey || !isSafeValue(val)) return null;
    for (const m of val.matchAll(CSS_FUNC_RE)) {
      if (!SAFE_CSS_FUNCS.has(m[1].toLowerCase())) return null;
    }
    styleObj[reactKey] = val;
  }
  return styleObj as CSSProperties;
}

function parseSvgDocument(svgText: string): { root: Element | null; error: string | null } {
  if (!svgText || !svgText.trim()) {
    return { root: null, error: "Empty SVG content." };
  }
  if (/<!\s*(DOCTYPE|ENTITY|ELEMENT|ATTLIST)|<\?\s*xml-stylesheet/i.test(svgText)) {
    return { root: null, error: "Unsafe XML declaration rejected." };
  }
  const parser = new DOMParser();
  const doc = parser.parseFromString(svgText, "image/svg+xml");
  if (doc.querySelector("parsererror")) {
    return { root: null, error: "Unable to parse SVG map." };
  }
  const root = doc.documentElement;
  if (!root || root.localName.toLowerCase() !== "svg") {
    return { root: null, error: "Root XML element is not <svg>." };
  }
  const rootNs = root.namespaceURI ?? "";
  if (!ALLOWED_NAMESPACES.has(rootNs)) {
    return { root: null, error: "Disallowed XML namespace in SVG." };
  }
  return { root, error: null };
}

interface InteractiveSvgViewerProps {
  svgText: string;
  /** Element IDs that respond to click/hover/keyboard activation. */
  interactiveIds: Set<string>;
  /** Currently selected or search-highlighted element ID. */
  selectedId?: string | null;
  /** Subtle accent color for selection/hover glow. */
  highlightColor?: string;
  /** Reset zoom/pan when this key changes (e.g. overview vs floor ID). */
  resetKey: string | number;
  /** Light background matching the illustrated SVG palette. */
  canvasBg?: string;
  /** Optional tooltip text lookup for hovered ID. */
  getTooltip?: (elementId: string) => string | null;
  onElementSelect?: (elementId: string) => void;
  ariaLabel?: string;
}

const MIN_ZOOM = 0.6;
const MAX_ZOOM = 4.0;
const ZOOM_STEP = 0.25;
const DRAG_THRESHOLD_PX = 5;

export function InteractiveSvgViewer({
  svgText,
  interactiveIds,
  selectedId = null,
  highlightColor = "#4f46e5",
  resetKey,
  canvasBg = "#f8fafc",
  getTooltip,
  onElementSelect,
  ariaLabel = "Interactive campus map",
}: InteractiveSvgViewerProps) {
  const [scale, setScale] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const dragStartRef = useRef<{
    clientX: number;
    clientY: number;
    originX: number;
    originY: number;
  } | null>(null);
  const didDragRef = useRef(false);

  // Reset viewport when switching maps (overview <-> floor or floor A <-> floor B)
  useEffect(() => {
    setScale(1);
    setPan({ x: 0, y: 0 });
    setHoveredId(null);
  }, [resetKey]);

  const parsed = useMemo(() => parseSvgDocument(svgText), [svgText]);

  const handleReset = useCallback(() => {
    setScale(1);
    setPan({ x: 0, y: 0 });
  }, []);

  const handleZoomIn = useCallback(() => {
    setScale((prev) => Math.min(MAX_ZOOM, Number((prev + ZOOM_STEP).toFixed(2))));
  }, []);

  const handleZoomOut = useCallback(() => {
    setScale((prev) => Math.max(MIN_ZOOM, Number((prev - ZOOM_STEP).toFixed(2))));
  }, []);

  const handleWheel = useCallback((e: WheelEvent<HTMLDivElement>) => {
    e.preventDefault();
    const delta = e.deltaY < 0 ? 0.18 : -0.18;
    setScale((prev) => Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Number((prev + delta).toFixed(2)))));
  }, []);

  const handlePointerDown = useCallback(
    (e: PointerEvent<HTMLDivElement>) => {
      if (e.button !== 0) return;
      dragStartRef.current = {
        clientX: e.clientX,
        clientY: e.clientY,
        originX: pan.x,
        originY: pan.y,
      };
      didDragRef.current = false;
      setIsDragging(true);
    },
    [pan.x, pan.y]
  );

  const handlePointerMove = useCallback((e: PointerEvent<HTMLDivElement>) => {
    const start = dragStartRef.current;
    if (!start) return;
    const dx = e.clientX - start.clientX;
    const dy = e.clientY - start.clientY;
    if (Math.hypot(dx, dy) > DRAG_THRESHOLD_PX) {
      didDragRef.current = true;
    }
    setPan({ x: start.originX + dx, y: start.originY + dy });
  }, []);

  const handlePointerEnd = useCallback(() => {
    dragStartRef.current = null;
    setIsDragging(false);
  }, []);

  const convertNode = useCallback(
    (node: Node, key: string, parentInteractiveState: "none" | "hover" | "selected"): ReactNode => {
      if (node.nodeType === Node.TEXT_NODE) {
        return node.textContent;
      }
      if (node.nodeType !== Node.ELEMENT_NODE) {
        return null;
      }

      const el = node as Element;
      const ns = el.namespaceURI ?? "";
      if (!ALLOWED_NAMESPACES.has(ns)) return null;

      const tag = el.localName.toLowerCase();
      if (!SAFE_SVG_TAGS.has(tag)) return null;

      const props: Record<string, unknown> = { key };
      let elemId: string | null = null;
      let styleProp: CSSProperties = {};

      for (const attr of Array.from(el.attributes)) {
        // Reject namespaced attributes (e.g., xlink:href, xml:base)
        if (attr.namespaceURI) continue;
        const lower = attr.name.toLowerCase();
        if (
          lower === "xmlns" ||
          lower.startsWith("on") ||
          lower === "href" ||
          lower === "src" ||
          lower === "action" ||
          lower === "formaction"
        ) {
          continue;
        }
        if (lower === "style") {
          const parsedStyle = parseSafeStyle(attr.value);
          if (parsedStyle) styleProp = { ...styleProp, ...parsedStyle };
          continue;
        }
        const reactAttr = ATTR_NAME_MAP[lower];
        if (!reactAttr) continue;
        if (!isSafeValue(attr.value)) continue;
        if (lower === "id") elemId = attr.value;
        props[reactAttr] = attr.value;
      }

      const isRootSvg = tag === "svg";
      if (isRootSvg) {
        // Let the responsive container size the SVG cleanly while preserving viewBox
        props.width = "100%";
        props.height = "100%";
        props.className = "block w-full h-full select-none";
        props["aria-label"] = ariaLabel;
      }

      const isInteractive = Boolean(elemId && interactiveIds.has(elemId));
      const isSelected = Boolean(elemId && selectedId === elemId);
      const isHovered = Boolean(elemId && hoveredId === elemId);

      let nextState: "none" | "hover" | "selected" = parentInteractiveState;
      if (isInteractive && elemId) {
        nextState = isSelected ? "selected" : isHovered ? "hover" : "none";
        props.role = "button";
        props.tabIndex = 0;
        styleProp = {
          ...styleProp,
          cursor: isDragging ? "grabbing" : "pointer",
          transition: "filter 140ms ease, opacity 140ms ease",
          outline: "none",
        };
        if (isSelected) {
          styleProp.filter = `drop-shadow(0 0 9px ${highlightColor})`;
        } else if (isHovered) {
          styleProp.filter = `drop-shadow(0 0 6px ${highlightColor}88)`;
        }

        const capturedId = elemId;
        props.onClick = () => {
          if (didDragRef.current) return;
          onElementSelect?.(capturedId);
        };
        props.onMouseEnter = () => setHoveredId(capturedId);
        props.onMouseLeave = () =>
          setHoveredId((prev) => (prev === capturedId ? null : prev));
        props.onKeyDown = (e: KeyboardEvent<SVGElement>) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onElementSelect?.(capturedId);
          }
        };
      }

      // Highlight outline directly on selected/hovered shape children
      if (
        !isInteractive &&
        parentInteractiveState !== "none" &&
        (tag === "rect" || tag === "path" || tag === "polygon" || tag === "circle")
      ) {
        if (parentInteractiveState === "selected") {
          const prevW = parseFloat(String(props.strokeWidth ?? "1.5"));
          if (!Number.isNaN(prevW) && props.stroke && props.stroke !== "none") {
            props.stroke = highlightColor;
            props.strokeWidth = String(Math.max(prevW + 1.4, 3));
          }
        } else if (parentInteractiveState === "hover") {
          const prevW = parseFloat(String(props.strokeWidth ?? "1.5"));
          if (!Number.isNaN(prevW) && props.stroke && props.stroke !== "none") {
            props.strokeWidth = String(prevW + 0.8);
          }
        }
      }

      if (Object.keys(styleProp).length > 0) {
        props.style = styleProp;
      }

      const children = Array.from(el.childNodes).map((child, idx) =>
        convertNode(child, `${key}-${idx}`, nextState)
      );

      return createElement(tag, props, children.length > 0 ? children : undefined);
    },
    [
      ariaLabel,
      highlightColor,
      hoveredId,
      interactiveIds,
      isDragging,
      onElementSelect,
      selectedId,
    ]
  );

  const svgElement = useMemo(() => {
    if (!parsed.root) return null;
    return convertNode(parsed.root, "svg-root", "none");
  }, [parsed.root, convertNode]);

  const tooltipText = hoveredId && getTooltip ? getTooltip(hoveredId) : null;

  if (parsed.error || !svgElement) {
    return (
      <div className="flex items-center justify-center rounded-xl border border-rose-200 bg-rose-50 px-4 py-12 text-sm text-rose-700">
        {parsed.error || "Unable to render SVG map."}
      </div>
    );
  }

  return (
    <div
      className="relative overflow-hidden rounded-xl border border-slate-200 shadow-inner"
      style={{ backgroundColor: canvasBg, touchAction: "none" }}
      onWheel={handleWheel}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerEnd}
      onPointerLeave={handlePointerEnd}
    >
      {/* Floating Zoom / Pan / Reset controls */}
      <div
        className="absolute right-3 top-3 z-10 flex items-center gap-1 rounded-lg border border-slate-200 bg-white/95 p-1 shadow-sm backdrop-blur"
        onPointerDown={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={handleZoomOut}
          aria-label="Zoom out"
          title="Zoom out"
          disabled={scale <= MIN_ZOOM}
          className="rounded-md p-1.5 text-slate-700 hover:bg-slate-100 disabled:opacity-40"
        >
          <ZoomOut className="h-4 w-4" />
        </button>
        <span className="min-w-[42px] text-center text-[11px] font-semibold text-slate-600 tabular-nums">
          {Math.round(scale * 100)}%
        </span>
        <button
          type="button"
          onClick={handleZoomIn}
          aria-label="Zoom in"
          title="Zoom in"
          disabled={scale >= MAX_ZOOM}
          className="rounded-md p-1.5 text-slate-700 hover:bg-slate-100 disabled:opacity-40"
        >
          <ZoomIn className="h-4 w-4" />
        </button>
        <span className="mx-0.5 h-4 w-px bg-slate-200" />
        <button
          type="button"
          onClick={handleReset}
          aria-label="Reset view"
          title="Reset view"
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Reset</span>
        </button>
      </div>

      {/* Hover Tooltip Pill */}
      {tooltipText && (
        <div className="pointer-events-none absolute left-3 top-3 z-10 max-w-[70%] rounded-lg border border-slate-200 bg-white/95 px-2.5 py-1.5 text-xs font-semibold text-slate-800 shadow-sm backdrop-blur">
          {tooltipText}
        </div>
      )}

      {/* Transform Viewport */}
      <div
        className={`flex items-center justify-center p-2 sm:p-3 ${
          isDragging ? "cursor-grabbing" : "cursor-grab"
        }`}
        style={{
          minHeight: "420px",
          maxHeight: "72vh",
          transform: `translate(${pan.x}px, ${pan.y}px) scale(${scale})`,
          transformOrigin: "center center",
          transition: isDragging ? "none" : "transform 160ms ease-out",
        }}
      >
        {svgElement}
      </div>

      {/* Subtle interaction hint */}
      <div className="pointer-events-none absolute bottom-2 left-3 rounded-md bg-white/85 px-2 py-0.5 text-[10px] font-medium text-slate-500">
        Scroll to zoom • Drag to pan • Click highlighted areas for details
      </div>
    </div>
  );
}
