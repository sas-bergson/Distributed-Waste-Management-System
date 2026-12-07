import { render, screen } from "@testing-library/react";
import { MapLegend } from "./map-legend";
import { palette } from "./road-style";

function relativeLuminance(hex: string): number {
  const channels = hex
    .slice(1)
    .match(/.{2}/g)!
    .map((channel) => parseInt(channel, 16) / 255)
    .map((channel) =>
      channel <= 0.04045
        ? channel / 12.92
        : ((channel + 0.055) / 1.055) ** 2.4,
    );

  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

function contrastRatio(first: string, second: string): number {
  const firstLuminance = relativeLuminance(first);
  const secondLuminance = relativeLuminance(second);
  return (
    (Math.max(firstLuminance, secondLuminance) + 0.05) /
    (Math.min(firstLuminance, secondLuminance) + 0.05)
  );
}

describe("MapLegend", () => {
  it("lists all road conditions in palette order with matching line styles", () => {
    render(<MapLegend />);

    const legend = screen.getByRole("complementary", { name: "Map legend" });
    const rows = legend.querySelectorAll("li");
    const labels = Array.from(rows, (row) => row.querySelector("span")?.textContent);

    expect(labels).toEqual(
      [...palette.road_conditions]
        .sort((first, second) => first.order - second.order)
        .map((road) => road.label),
    );
    expect(rows).toHaveLength(palette.road_conditions.length);

    const orderedRoads = [...palette.road_conditions].sort(
      (first, second) => first.order - second.order,
    );
    const degradedIndex = orderedRoads.findIndex(
      (road) => road.id === "degraded",
    );
    const degradedPath = rows[degradedIndex].querySelectorAll("path")[1];
    expect(degradedPath.getAttribute("stroke")).toBe(
      orderedRoads[degradedIndex].stroke,
    );
    expect(degradedPath.getAttribute("stroke-dasharray")).toBe(
      orderedRoads[degradedIndex].dash?.join(" "),
    );
  });

  it("uses the palette's accessible legend text and background colors", () => {
    render(<MapLegend />);

    const legend = screen.getByRole("complementary", { name: "Map legend" });
    const expectedColors = document.createElement("div");
    expectedColors.style.backgroundColor = palette.defaults.legend_background;
    expectedColors.style.color = palette.defaults.legend_text;
    expect(legend.style.backgroundColor).toBe(
      expectedColors.style.backgroundColor,
    );
    expect(legend.style.color).toBe(expectedColors.style.color);
    expect(screen.getByText("Good / paved")).not.toBeNull();
    expect(screen.getByText("Impassable / blocked")).not.toBeNull();
  });

  it("meets the contrast minimums declared by the palette", () => {
    expect(
      contrastRatio(
        palette.defaults.legend_text,
        palette.defaults.legend_background,
      ),
    ).toBeGreaterThanOrEqual(palette.defaults.min_text_contrast);

    for (const road of palette.road_conditions) {
      expect(
        contrastRatio(road.stroke, palette.defaults.basemap_reference),
      ).toBeGreaterThanOrEqual(palette.defaults.min_graphic_contrast);
    }
  });
});
