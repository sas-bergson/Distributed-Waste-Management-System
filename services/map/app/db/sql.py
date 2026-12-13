import re

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def quote_identifier(name: str) -> str:
    """Allow only plain SQL identifiers so the schema and table cannot be injected."""
    if not _IDENTIFIER.fullmatch(name):
        raise ValueError(f"invalid SQL identifier: {name!r}")
    return name


def build_viewport_sql(schema: str, table: str) -> str:
    """Bounding-box query. The GiST index on geom is what makes this index-backed."""
    schema_name = quote_identifier(schema)
    table_name = quote_identifier(table)
    return f"""
SELECT
    id::text AS id,
    amount_bucket,
    waste_type,
    road_condition,
    reported_at,
    ST_AsGeoJSON(geom)::text AS geometry
FROM {schema_name}.{table_name}
WHERE ST_Intersects(
    geom,
    ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326)
)
LIMIT :limit
"""
