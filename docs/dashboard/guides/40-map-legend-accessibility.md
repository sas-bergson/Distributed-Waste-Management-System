# Map Legend and Accessibility

## Purpose

This page explains how to read the map legend when you cannot rely on colour, and how to use the map with a keyboard or a screen reader. For the full guide to the map and its filters, see the Map View and Filters guide (Feature 40).

## Reading the legend in greyscale

The map never uses colour alone. Every waste marker also has a shape and a size, so you can read the fill level in greyscale or if you have difficulty telling colours apart. Markers get bigger as the fill level goes up.

| Fill level | Fill range | Shape | Size (px) |
| :--- | :--- | :--- | :--- |
| Clear | 0-10 % | Circle | 10 |
| Low | 11-40 % | Triangle | 12 |
| Moderate | 41-70 % | Square | 14 |
| High | 71-90 % | Diamond | 16 |
| Overflow | Over 90 % or flagged | Hexagon | 18 |
| Unknown / stale | No report in the last 168 hours | Hollow circle (grey, half transparent) | 10 |

Roads also use a line pattern, not only a colour:

| Road condition | Line pattern |
| :--- | :--- |
| Good / paved | Solid |
| Degraded | Dashed |
| Unpaved / dirt track | Dotted |
| Impassable / blocked | Cross-hatch (slightly thicker line) |

## Keyboard navigation

- Pan and zoom the map with the + and - keys and the arrow keys.
- Move between the visible locations with Tab, and open one with Enter.

## What screen readers announce

Updated counts on the map are announced through a polite live region (`aria-live="polite"`), so a screen reader reads them out without interrupting what it is already saying.

Other screen reader behaviour has not been documented yet.
