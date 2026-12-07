import { useId } from "react";
import {
  getRoadDashArray,
  getRoadStyle,
  palette,
  type RoadCondition,
} from "./road-style";

export interface RoadPath {
  id: string;
  condition: RoadCondition;
  /** SVG path data projected into the overlay's viewBox by the host map. */
  d: string;
}

export interface RoadLayerProps {
  roads: RoadPath[];
  viewBox: string;
  width?: number | string;
  height?: number | string;
  className?: string;
}

export function RoadLayer({
  roads,
  viewBox,
  width = "100%",
  height = "100%",
  className,
}: RoadLayerProps) {
  const hatchId = `road-hatch-${useId().replace(/:/g, "")}`;
  const impassable = getRoadStyle("impassable");
  const hatchGap = impassable.hatch_gap ?? 3;
  const hatchTileSize = hatchGap * 2;

  return (
    <svg
      aria-label="Road conditions map layer"
      className={className}
      height={height}
      role="group"
      viewBox={viewBox}
      width={width}
    >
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
            stroke={impassable.stroke}
            strokeWidth={impassable.hatch_width ?? 1}
          />
        </pattern>
      </defs>
      {roads.map((road) => {
        const style = getRoadStyle(road.condition);
        const dashArray = getRoadDashArray(style);

        return (
          <g
            aria-label={`Road ${road.id}: ${style.label}`}
            key={road.id}
            role="img"
          >
            <title>{`${style.label} road`}</title>
            <path
              d={road.d}
              fill="none"
              opacity={palette.road_casing.opacity}
              stroke={palette.road_casing.stroke}
              strokeWidth={style.width + palette.road_casing.extra_width}
            />
            <path
              d={road.d}
              fill="none"
              stroke={style.stroke}
              strokeDasharray={dashArray}
              strokeLinecap={style.pattern === "dotted" ? "round" : undefined}
              strokeWidth={style.width}
            />
            {style.pattern === "cross-hatch" && (
              <path
                d={road.d}
                fill="none"
                stroke={`url(#${hatchId})`}
                strokeWidth={style.width}
              />
            )}
          </g>
        );
      })}
    </svg>
  );
}
