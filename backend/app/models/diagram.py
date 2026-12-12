import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class NetworkDiagram(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "network_diagrams"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("buildings.id", ondelete="SET NULL"), index=True
    )
    floor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("floors.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )

    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    diagram_type: Mapped[str] = mapped_column(
        String(32), default="logical", nullable=False
    )  # physical | logical
    nodes_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    edges_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    viewport_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_autosaved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    versions: Mapped[list["DiagramVersion"]] = relationship(
        back_populates="diagram",
        cascade="all, delete-orphan",
        order_by="DiagramVersion.version_number.desc()",
    )


class DiagramVersion(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "diagram_versions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    diagram_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("network_diagrams.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    change_note: Mapped[str | None] = mapped_column(String(255))
    nodes_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    edges_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    viewport_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    diagram: Mapped["NetworkDiagram"] = relationship(back_populates="versions")
