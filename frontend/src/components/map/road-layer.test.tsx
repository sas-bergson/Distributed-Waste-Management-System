import { render, screen } from "@testing-library/react";
import { RoadLayer } from "./road-layer";
import { getRoadStyle, palette } from "./road-style";

describe("RoadLayer", () => {
  it("uses palette tokens for road color, dash, and casing", () => {
    const degraded = getRoadStyle("degraded");
    render(
      <RoadLayer
        roads={[{ id: "road-1", condition: "degraded", d: "M 0 0 L 20 20" }]}
        viewBox="0 0 100 100"
      />,
    );

    const roadGroup = screen.getByRole("img", { name: "Road road-1: Degraded" });
    const paths = roadGroup.querySelectorAll("path");

    expect(roadGroup).not.toBeNull();
    expect(paths[0].getAttribute("stroke")).toBe(palette.road_casing.stroke);
    expect(paths[1].getAttribute("stroke")).toBe(degraded.stroke);
    expect(paths[1].getAttribute("stroke-dasharray")).toBe(
      degraded.dash?.join(" "),
    );
    expect(paths[0].getAttribute("stroke-width")).toBe(
      String(degraded.width + palette.road_casing.extra_width),
    );
  });

  it("renders a cross-hatch overlay for impassable roads", () => {
    const impassable = getRoadStyle("impassable");
    render(
      <RoadLayer
        roads={[{ id: "road-2", condition: "impassable", d: "M 0 0 L 20 20" }]}
        viewBox="0 0 100 100"
      />,
    );

    const hatchPattern = document.querySelector("pattern");
    const hatchPath = screen
      .getByRole("img", { name: "Road road-2: Impassable / blocked" })
      .querySelector('path[stroke^="url("]');

    expect(hatchPattern?.getAttribute("width")).toBe(
      String((impassable.hatch_gap ?? 3) * 2),
    );
    expect(hatchPath).not.toBeNull();
  });

  it("labels the map overlay for assistive technology", () => {
    render(<RoadLayer roads={[]} viewBox="0 0 100 100" />);
    expect(
      screen.getByRole("group", { name: "Road conditions map layer" }),
    ).not.toBeNull();
  });
});
