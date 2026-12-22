// Shared chart styling: the colours, the diagonal hatch used for area fills and
// empty bar tracks, and the dark tooltip surface. SVG attributes can't read CSS
// variables, so these mirror the tokens in index.css.

import { useId } from "react";

export const CHART = {
  blue: "#2563eb",
  graphite: "#272625",
  muted: "#c9c6bd",
  grid: "rgb(39 38 37 / 0.09)",
  axis: "#5e5d58",
  warning: "#d97706",
  cursor: "rgb(37 99 235 / 0.07)",
  series: ["#2563eb", "#272625", "#d97706", "#0f766e", "#7c3aed", "#db2777", "#0891b2", "#65a30d"],
};

export const TOOLTIP_CLASS = "rounded-2xl bg-graphite px-3.5 py-2.5 text-xs text-paper shadow-overlay";

/** An SVG-safe id, unique per chart instance. */
export const useSvgId = (prefix: string) => `${prefix}-${useId().replace(/:/g, "")}`;

/** Place inside <defs>, then fill a shape with url(#id). */
export function HatchPattern({ id, color, opacity = 0.3, wash = 0 }: {
  id: string;
  color: string;
  /** Strength of the stripes. */
  opacity?: number;
  /** Strength of the flat tint behind them. */
  wash?: number;
}) {
  return (
    <pattern id={id} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      {wash > 0 && <rect width="6" height="6" fill={color} fillOpacity={wash} />}
      <rect width="2" height="6" fill={color} fillOpacity={opacity} />
    </pattern>
  );
}
