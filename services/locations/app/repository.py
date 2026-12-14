"""Storage of waste reports. The routes only talk to `ReportRepository`."""

import base64
import binascii
import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, Protocol
from uuid import UUID

from fastapi import Depends
from sqlalchemy import Select, delete, func, select, text, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_session
from app.idempotency import IdempotencyInProgress, IdempotencyKeyReuse, same_fingerprint
from app.models import IdempotencyKeyRow, WasteReportRow
from app.schemas import (
    AmountBucket,
    LocationSource,
    Report,
    Reporter,
    ReporterRole,
    ReportStatus,
    WasteType,
)


@dataclass(frozen=True)
class NewReport:
    tenant_id: str
    latitude: float
    longitude: float
    accuracy_m: float | None
    location_source: LocationSource
    amount_bucket: AmountBucket
    waste_type: WasteType
    description: str | None
    reporter_id: str
    reporter_role: ReporterRole
    observed_at: datetime


@dataclass(frozen=True)
class BBox:
    lat_min: float
    lon_min: float
    lat_max: float
    lon_max: float


@dataclass(frozen=True)
class Cursor:
    """Position after the last report of a page (newest-first order)."""

    created_at: datetime
    id: UUID

    def encode(self) -> str:
        raw = json.dumps({"c": self.created_at.isoformat(), "i": str(self.id)})
        return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")

    @classmethod
    def decode(cls, value: str) -> "Cursor":
        """Raises ValueError on anything that isn't a cursor we issued."""
        try:
            raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
            data = json.loads(raw)
            return cls(created_at=datetime.fromisoformat(data["c"]), id=UUID(data["i"]))
        except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
            raise ValueError("not a valid cursor") from None


@dataclass(frozen=True)
class ReportFilters:
    bbox: BBox | None = None
    amount_buckets: list[AmountBucket] = field(default_factory=list)
    waste_types: list[WasteType] = field(default_factory=list)
    statuses: list[ReportStatus] = field(default_factory=list)
    updated_since: datetime | None = None
    cursor: Cursor | None = None
    limit: int = 100


class ReportRepository(Protocol):
    """`tenant_id=None` means every district (admin)."""

    def create(self, new: NewReport) -> Report: ...

    def create_idempotent(
        self, new: NewReport, key: str, fingerprint: str, ttl_seconds: int, lock_timeout_ms: int
    ) -> tuple[Report, bool]:
        """Create the report at most once per (district, reporter, key).

        Returns `(report, replayed)`. Raises `IdempotencyKeyReuse` if the key was used with a
        different request, `IdempotencyInProgress` if the first attempt is still running.
        """
        ...

    def purge_expired_idempotency_keys(self, batch: int = 1000) -> int:
        """Delete up to `batch` expired keys; returns how many."""
        ...

    def get(self, report_id: UUID, tenant_id: str | None) -> Report | None: ...

    def list(self, filters: ReportFilters, tenant_id: str | None) -> list[Report]:
        """Newest first, at most `filters.limit + 1` items (the extra one means "more pages")."""
        ...

    def update(
        self,
        report_id: UUID,
        tenant_id: str | None,
        expected_version: int,
        changes: dict[str, object],
    ) -> Report | None:
        """Compare-and-set: applies only if the stored version is still `expected_version`."""
        ...

    def ping(self) -> bool: ...


_ROW_COLUMNS = (
    WasteReportRow,
    func.ST_Y(WasteReportRow.location).label("latitude"),
    func.ST_X(WasteReportRow.location).label("longitude"),
)


def _to_report(row: WasteReportRow, latitude: float, longitude: float) -> Report:
    return Report(
        id=row.id,
        tenant_id=row.tenant_id,
        latitude=latitude,
        longitude=longitude,
        accuracy_m=row.accuracy_m,
        location_source=LocationSource(row.location_source),
        amount_bucket=AmountBucket(row.amount_bucket),
        waste_type=WasteType(row.waste_type),
        description=row.description,
        status=ReportStatus(row.status),
        reporter=Reporter(id=row.reporter_id, role=ReporterRole(row.reporter_role)),
        observed_at=row.observed_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        version=row.version,
    )


def _in_tenant(stmt: Select[Any], tenant_id: str | None) -> Select[Any]:
    return stmt if tenant_id is None else stmt.where(WasteReportRow.tenant_id == tenant_id)


def build_list_query(filters: ReportFilters, tenant_id: str | None) -> Select[Any]:
    stmt = _in_tenant(select(*_ROW_COLUMNS), tenant_id)
    if filters.bbox:
        b = filters.bbox
        envelope = func.ST_MakeEnvelope(b.lon_min, b.lat_min, b.lon_max, b.lat_max, 4326)
        stmt = stmt.where(func.ST_Intersects(WasteReportRow.location, envelope))  # GiST index
    if filters.amount_buckets:
        stmt = stmt.where(WasteReportRow.amount_bucket.in_(filters.amount_buckets))
    if filters.waste_types:
        stmt = stmt.where(WasteReportRow.waste_type.in_(filters.waste_types))
    if filters.statuses:
        stmt = stmt.where(WasteReportRow.status.in_(filters.statuses))
    if filters.updated_since:
        stmt = stmt.where(WasteReportRow.updated_at > filters.updated_since)
    if filters.cursor:
        position = (filters.cursor.created_at, filters.cursor.id)
        stmt = stmt.where(tuple_(WasteReportRow.created_at, WasteReportRow.id) < position)
    return stmt.order_by(WasteReportRow.created_at.desc(), WasteReportRow.id.desc()).limit(
        filters.limit + 1
    )


class SqlReportRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, new: NewReport) -> Report:
        row = self._row(new)
        self._session.add(row)
        self._session.commit()
        report = self.get(row.id, new.tenant_id)
        assert report is not None  # just inserted
        return report

    def create_idempotent(
        self, new: NewReport, key: str, fingerprint: str, ttl_seconds: int, lock_timeout_ms: int
    ) -> tuple[Report, bool]:
        """One transaction: claim the key, insert the report, commit both or neither.

        Why this is exactly-once: `INSERT ... ON CONFLICT DO NOTHING` on the primary key makes
        PostgreSQL arbitrate. If another transaction is mid-way through the same key, we block on
        its row until it commits (then we replay) or rolls back (then we win). No application
        lock, no second store, nothing to expire or leak when a replica dies mid-request.
        """
        session = self._session
        report_id = uuid.uuid4()
        try:
            # SET LOCAL does not accept bind parameters; the value is an int we validated
            session.execute(text(f"SET LOCAL lock_timeout = {int(lock_timeout_ms)}"))
            # An expired key is as good as absent: free it so this request can reuse it
            session.execute(
                delete(IdempotencyKeyRow).where(
                    IdempotencyKeyRow.tenant_id == new.tenant_id,
                    IdempotencyKeyRow.reporter_id == new.reporter_id,
                    IdempotencyKeyRow.key == key,
                    IdempotencyKeyRow.expires_at <= func.now(),
                )
            )
            claimed = session.execute(
                pg_insert(IdempotencyKeyRow)
                .values(
                    tenant_id=new.tenant_id,
                    reporter_id=new.reporter_id,
                    key=key,
                    fingerprint=fingerprint,
                    report_id=report_id,
                    expires_at=func.now() + text(f"interval '{int(ttl_seconds)} seconds'"),
                )
                .on_conflict_do_nothing(index_elements=["tenant_id", "reporter_id", "key"])
                .returning(IdempotencyKeyRow.key)
            ).first()

            if claimed is None:
                return self._replay(new, key, fingerprint)

            session.add(self._row(new, report_id))
            session.commit()  # key and report become visible together
        except DBAPIError as exc:
            session.rollback()
            if _is_lock_timeout(exc):
                raise IdempotencyInProgress from None
            raise
        except BaseException:
            session.rollback()
            raise
        report = self.get(report_id, new.tenant_id)
        assert report is not None  # just committed
        return report, False

    def _replay(self, new: NewReport, key: str, fingerprint: str) -> tuple[Report, bool]:
        stored = self._session.execute(
            select(IdempotencyKeyRow.fingerprint, IdempotencyKeyRow.report_id).where(
                IdempotencyKeyRow.tenant_id == new.tenant_id,
                IdempotencyKeyRow.reporter_id == new.reporter_id,
                IdempotencyKeyRow.key == key,
            )
        ).one()
        self._session.rollback()  # nothing was written; release the transaction
        if not same_fingerprint(stored.fingerprint, fingerprint):
            raise IdempotencyKeyReuse
        report = self.get(stored.report_id, new.tenant_id)
        if report is None:  # key rows cascade with their report, so this is a broken invariant
            raise RuntimeError("idempotency key points at a missing report")
        return report, True

    def purge_expired_idempotency_keys(self, batch: int = 1000) -> int:
        expired = (
            select(
                IdempotencyKeyRow.tenant_id, IdempotencyKeyRow.reporter_id, IdempotencyKeyRow.key
            )
            .where(IdempotencyKeyRow.expires_at <= func.now())
            .limit(batch)
            .with_for_update(skip_locked=True)
            .subquery()
        )
        result = self._session.execute(
            delete(IdempotencyKeyRow).where(
                tuple_(
                    IdempotencyKeyRow.tenant_id,
                    IdempotencyKeyRow.reporter_id,
                    IdempotencyKeyRow.key,
                ).in_(select(expired))
            )
        )
        self._session.commit()
        return result.rowcount or 0

    @staticmethod
    def _row(new: NewReport, report_id: UUID | None = None) -> WasteReportRow:
        return WasteReportRow(
            id=report_id or uuid.uuid4(),
            tenant_id=new.tenant_id,
            location=func.ST_SetSRID(func.ST_MakePoint(new.longitude, new.latitude), 4326),
            accuracy_m=new.accuracy_m,
            location_source=new.location_source.value,
            amount_bucket=new.amount_bucket.value,
            waste_type=new.waste_type.value,
            description=new.description,
            reporter_id=new.reporter_id,
            reporter_role=new.reporter_role.value,
            observed_at=new.observed_at,
        )

    def get(self, report_id: UUID, tenant_id: str | None) -> Report | None:
        stmt = _in_tenant(select(*_ROW_COLUMNS).where(WasteReportRow.id == report_id), tenant_id)
        found = self._session.execute(stmt).first()
        return _to_report(*found) if found else None

    def list(self, filters: ReportFilters, tenant_id: str | None) -> list[Report]:
        return [_to_report(*r) for r in self._session.execute(build_list_query(filters, tenant_id))]

    def update(
        self,
        report_id: UUID,
        tenant_id: str | None,
        expected_version: int,
        changes: dict[str, object],
    ) -> Report | None:
        values = {name: getattr(v, "value", v) for name, v in changes.items()}
        stmt = (
            update(WasteReportRow)
            .where(WasteReportRow.id == report_id, WasteReportRow.version == expected_version)
            .values(**values, version=WasteReportRow.version + 1, updated_at=func.now())
            .returning(WasteReportRow.id)
        )
        if tenant_id is not None:
            stmt = stmt.where(WasteReportRow.tenant_id == tenant_id)
        # One atomic UPDATE ... WHERE version = n: two concurrent writers can't both win
        updated = self._session.execute(stmt).first()
        self._session.commit()
        return self.get(report_id, tenant_id) if updated else None

    def ping(self) -> bool:
        try:
            self._session.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            return False


def _is_lock_timeout(exc: DBAPIError) -> bool:
    """PostgreSQL SQLSTATE 55P03 (lock_not_available), raised when lock_timeout expires."""
    return getattr(exc.orig, "sqlstate", None) == "55P03"


def get_repository(session: Annotated[Session, Depends(get_session)]) -> Iterator[ReportRepository]:
    yield SqlReportRepository(session)


Repository = Annotated[ReportRepository, Depends(get_repository)]
