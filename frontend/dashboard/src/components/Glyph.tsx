import { amountSvg, roadSvg } from '../palette/svg';

/** The SVG is built from palette.json only, never from data sent by a service. */
export const Amount = ({ id, scale }: { id: string; scale?: number }) => (
  <span
    className="grid w-6 shrink-0 place-items-center"
    dangerouslySetInnerHTML={{ __html: amountSvg(id, scale) }}
  />
);
export const RoadLine = ({ id }: { id: string }) => (
  <span className="shrink-0" dangerouslySetInnerHTML={{ __html: roadSvg(id) }} />
);
