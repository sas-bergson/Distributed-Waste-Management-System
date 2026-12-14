import { useId } from "react";
import {
  getRoadDashArray,
  palette,
  type RoadStyle,
} from "./road-style";

export interface MapLegendProps {
  className?: string;
}

function RoadLine({ style, hatchId }: { style: RoadStyle; hatchId: string }) {
  const dashArray = getRoadDashArray(style);
  const impassable = style.pattern === "cross-hatch";
  const hatchGap = style.hatch_gap ?? 3;
  const hatchTileSize = hatchGap * 2;

  return (
    <svg aria-hidden="true" height="16" viewBox="0 0 48 16" width="48">
      {impassable && (
        <defs>
          <pattern
            height={hatchTileSize}
            id={hatchId}
            patternUnits="userSpaceOnUse"
            width={hatchTileSize}
          >
            <path
              d={`M 0 0 L ${hatchTileSize} ${hatchTileSize} M 0 ${hatchTileSize} L ${hatchTileSize} 0`}
              fill="none"
              stroke={style.stroke}
              strokeWidth={style.hatch_width ?? 1}
            />
          </pattern>
        </defs>
      )}
      <path
        d="M 1 8 L 47 8"
        fill="none"
        opacity={palette.road_casing.opacity}
        stroke={palette.road_casing.stroke}
        strokeWidth={style.width + palette.road_casing.extra_width}
      />
      <path
        d="M 1 8 L 47 8"
        fill="none"
        stroke={style.stroke}
        strokeDasharray={dashArray}
        strokeLinecap={style.pattern === "dotted" ? "round" : undefined}
        strokeWidth={style.width}
      />
      {impassable && (
        <path
          d="M 1 8 L 47 8"
          fill="none"
          stroke={`url(#${hatchId})`}
          strokeWidth={style.width}
        />
      )}
    </svg>
  );
}

export function MapLegend({ className }: MapLegendProps) {
  const idPrefix = `legend-hatch-${useId().replace(/:/g, "")}`;
  const roadStyles = [...palette.road_conditions].sort(
    (first, second) => first.order - second.order,
  );

  return (
    <aside
      aria-label="Map legend"
      className={className}
      style={{
        backgroundColor: palette.defaults.legend_background,
        color: palette.defaults.legend_text,
      }}
    >
      <h2>Road condition</h2>
      <ul>
        {roadStyles.map((style) => (
          <li key={style.id}>
            <RoadLine
              hatchId={`${idPrefix}-${style.id}`}
              style={style}
            />
            <span>{style.label}</span>
            <span>{style.range_label}</span>
          </li>
        ))}
      </ul>
    </aside>
  );
}
