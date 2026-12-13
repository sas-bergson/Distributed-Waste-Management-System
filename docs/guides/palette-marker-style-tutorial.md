# Map Palette and Marker Style Tutorial

## 1. Introduction

This tutorial explains the map palette and marker styling requirements of the Distributed Waste Management System (DWMS).

The feature supports Objective 2: producing a colour-coded map of waste volume and road condition.

The map uses two separate visual dimensions:
- Marker fill colour represents the estimated amount of waste.
- Road line colour and pattern represent road accessibility.

The purpose is to help operators identify waste locations, understand their severity, and determine whether collection vehicles can access them.

## 2. Feature Overview

The Map Service applies the palette and road-condition styling when rendering waste locations and road segments.

The Palette and Style Configuration provides a single, versioned source of truth for map colours.

The feature must:
- Display waste amount using defined marker colours.
- Display road accessibility using line colours and patterns.
- Use marker size and shape as additional visual indicators.
- Display a legend for both dimensions on every map view.
- Represent old reports as stale data.
- Remain understandable without relying on colour alone.

## 3. Waste Amount Colour Classification

Waste amount is represented using marker fill colour.

| Waste category | Estimated range | Colour | Hex code |
|---|---:|---|---|
| Empty / clear | 0–10% | Green | #2E7D32 |
| Low | 11–40% | Light amber | #F9A825 |
| Moderate | 41–70% | Orange | #EF6C00 |
| High | 71–90% | Red | #C62828 |
| Overflow | Above 90% or flagged | Deep purple | #6A1B9A |
| Unknown / stale | No report for more than 7 days | Grey, 50% opacity | #9E9E9E |

The estimated waste amount determines the appropriate category.

A report flagged as overflow must use the overflow category.

Reports older than the configured time-to-live (TTL) must be represented as stale rather than displaying an outdated waste level as current.

## 4. Road Condition Styling

Road accessibility is represented using the colour and pattern of the road segment.

| Road condition | Line style | Colour | Hex code |
|---|---|---|---|
| Good / paved | Solid, 3 px | Dark green | #1B5E20 |
| Degraded | Dashed, 3 px | Dark amber | #F57F17 |
| Unpaved / dirt track | Dotted, 3 px | Brown | #6D4C41 |
| Impassable / blocked | Cross-hatch overlay | Dark red | #B71C1C |

Road styling must make accessibility information distinguishable from waste amount markers.

The line pattern provides additional information so that users do not have to rely only on colour.

## 5. Marker Size and Shape Encoding

Marker size and shape must provide redundant visual information about waste amount.

This means that users should be able to distinguish waste categories even when colours are difficult to identify.

The README requires marker size and shape encoding but does not prescribe exact dimensions or individual shapes for each category.

The implementation team should define and document the exact size and shape mapping consistently with the approved palette configuration.

## 6. Accessibility Requirements

The map must remain understandable to users with colour-vision deficiencies and when printed in greyscale.

The following requirements apply:

- Waste amount must use both marker colour and additional visual encoding.
- Road condition must use both line colour and line pattern.
- The legend must be visible on every map view.
- Both waste amount and road condition must be understandable without hovering.
- Visual distinctions must not depend on colour alone.

## 7. Palette Configuration

The palette must have a single source of truth at:

`services/map/style/palette.json`

This configuration stores the colours and styling information used by the Map Service.

The palette must be versioned so that map styling can be reproduced consistently.

Changes to the palette require an Architecture Decision Record (ADR) under:

`docs/architecture/adr/`

Components should use the configured palette rather than introducing separate hardcoded colour values.

## 8. Legend Requirements

A legend is mandatory on every map view.

It must explain both visual dimensions:

**Waste amount legend**
- Empty / clear
- Low
- Moderate
- High
- Overflow
- Unknown / stale

**Road condition legend**
- Good / paved
- Degraded
- Unpaved / dirt track
- Impassable / blocked

The legend must clearly communicate the meaning of marker colours, road colours, and line patterns.

Users must be able to understand the map without hovering over individual markers or road segments.

## 9. Stale Data Representation

Data freshness is important because an old report may no longer represent the current waste situation.

A report older than the configured TTL must be displayed as stale.

The README specifies that reports older than seven days should be greyed out using:

- Colour: Grey
- Hex code: #9E9E9E
- Opacity: 50%

Stale reports must not continue to display a colour that suggests their old waste amount is still accurate.

The TTL should be configurable so that the system can apply the appropriate freshness rule.

## 10. Integration with the Map Service

The Map Service is responsible for serving viewport-scoped GeoJSON or map tiles and applying the palette and road-condition styling.

The Palette and Style Configuration supplies the styling information used by the Map Service.

The expected integration process is:

1. Retrieve waste locations and relevant road-condition information.
2. Determine the waste amount category for each location.
3. Apply the corresponding marker fill colour.
4. Apply the required marker size and shape encoding.
5. Apply the appropriate colour and line pattern to road segments.
6. Check report freshness and apply stale styling where necessary.
7. Display the map with its mandatory legend.

Viewport queries should use spatial indexing so that map rendering remains efficient as the number of waste locations increases.

## 11. Testing and Validation

The following scenarios should be used to validate the feature.

| Test | Scenario | Expected result |
|---|---|---|
| 1 | Waste amount is between 0–10% | Green marker is displayed. |
| 2 | Waste amount is between 11–40% | Light amber marker is displayed. |
| 3 | Waste amount is between 41–70% | Orange marker is displayed. |
| 4 | Waste amount is between 71–90% | Red marker is displayed. |
| 5 | Waste amount is above 90% or flagged | Deep purple overflow marker is displayed. |
| 6 | Report is older than seven days | Marker is greyed out at 50% opacity. |
| 7 | Road condition is good / paved | Solid dark green road line is displayed. |
| 8 | Road condition is degraded | Dashed dark amber road line is displayed. |
| 9 | Road condition is unpaved | Dotted brown road line is displayed. |
| 10 | Road is impassable / blocked | Dark red cross-hatch overlay is displayed. |
| 11 | Map is viewed without hovering | Both legends remain understandable. |
| 12 | Map is viewed in greyscale | Marker shapes, sizes, and road patterns still provide distinctions. |

Testing should also verify that:

- Palette values are obtained from the central configuration.
- Map styling remains consistent across different map views.
- Stale reports do not appear as current waste conditions.
- The legend accurately reflects the map styling.
- Viewport-scoped loading does not unnecessarily retrieve all waste locations.

These are proposed validation scenarios. Actual test execution and results should be recorded by the testing contributor.

## 12. References

1. Distributed Waste Management System README.md.
2. Map & Color Palette Specification.
3. Project Objective 2: Produce a colour-coded map of waste volume and road condition.
4. Palette configuration: `services/map/style/palette.json`.
5. Architecture Decision Records: `docs/architecture/adr/`.
