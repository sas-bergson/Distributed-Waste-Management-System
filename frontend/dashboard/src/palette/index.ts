import raw from '@palette';

/** The palette specification (Feature 25). Components never contain its colours. */
export type BucketId = 'empty' | 'low' | 'moderate' | 'high' | 'overflow' | 'unknown';
export type RoadId = 'good' | 'degraded' | 'unpaved' | 'impassable';

export interface Bucket {
  id: BucketId;
  label: string;
  range_label: string;
  fill: string;
  opacity: number;
  outline: string;
  size: number;
  glyph: string;
  order: number;
}
export interface Road {
  id: RoadId;
  label: string;
  stroke: string;
  width: number;
  pattern: string;
  dash: number[] | null;
  order: number;
}

const byOrder = <T extends { order: number }>(a: T, b: T) => a.order - b.order;

export const buckets = ([...raw.amount_buckets] as Bucket[]).sort(byOrder);
export const roads = ([...raw.road_conditions] as Road[]).sort(byOrder);
export const baseMap = raw.defaults.basemap_reference;
export const staleAfterMs = raw.staleness.ttl_hours * 3600e3;

const bucketById = new Map(buckets.map((b) => [b.id, b]));
const roadById = new Map(roads.map((r) => [r.id, r]));
export const bucketOf = (id: string): Bucket => bucketById.get(id as BucketId) ?? buckets.at(-1)!;
export const roadOf = (id: string): Road | undefined => roadById.get(id as RoadId);
