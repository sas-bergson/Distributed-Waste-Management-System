import paletteJson from "../../../../services/map/style/palette.json";

export type RoadCondition = "good" | "degraded" | "unpaved" | "impassable";
export type RoadPattern = "solid" | "dashed" | "dotted" | "cross-hatch";

export interface RoadStyle {
  id: RoadCondition;
  label: string;
  range_label: string;
  stroke: string;
  width: number;
  pattern: RoadPattern;
  dash: number[] | null;
  hatch_width?: number;
  hatch_gap?: number;
  order: number;
}

interface RoadPalette {
  defaults: {
    basemap_reference: string;
    legend_text: string;
    legend_background: string;
    min_graphic_contrast: number;
    min_text_contrast: number;
  };
  road_conditions: RoadStyle[];
  road_casing: {
    stroke: string;
    opacity: number;
    extra_width: number;
  };
}

export const palette = paletteJson as RoadPalette;

export function getRoadStyle(condition: RoadCondition): RoadStyle {
  const style = palette.road_conditions.find((road) => road.id === condition);
  if (!style) {
    throw new RangeError(`No road style is configured for "${condition}".`);
  }
  return style;
}

export function getRoadDashArray(style: RoadStyle): string | undefined {
  return style.dash?.join(" ");
}
