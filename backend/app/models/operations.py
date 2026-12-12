import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class NetworkCollector(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "network_collectors"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    agent_identifier: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="offline", index=True, nullable=False
    )  # online | offline | degraded
    environment_mode: Mapped[str] = mapped_column(String(30), default="production", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    host_ip: Mapped[str | None] = mapped_column(String(64))
    host_os: Mapped[str | None] = mapped_column(String(120))
    agent_version: Mapped[str] = mapped_column(String(40), default="0.1.0", nullable=False)
    queued_offline_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    capabilities_json: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)


class DeviceCredential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "device_credentials"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    protocol: Mapped[str] = mapped_column(String(32), default="ssh", nullable=False)
    ssh_port: Mapped[int] = mapped_column(Integer, default=22, nullable=False)
    username_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    password_encrypted: Mapped[str | None] = mapped_column(Text)
    private_key_encrypted: Mapped[str | None] = mapped_column(Text)
    enable_secret_encrypted: Mapped[str | None] = mapped_column(Text)
    snmp_version: Mapped[str] = mapped_column(String(16), default="v3", nullable=False)
    snmp_v3_user_encrypted: Mapped[str | None] = mapped_column(Text)
    snmp_v3_auth_encrypted: Mapped[str | None] = mapped_column(Text)
    snmp_v3_priv_encrypted: Mapped[str | None] = mapped_column(Text)
    vendor_driver: Mapped[str | None] = mapped_column(String(64))


class DiscoveryScope(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "discovery_scopes"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    collector_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("network_collectors.id", ondelete="SET NULL"), index=True
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("branches.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    cidr_ranges: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    protocols: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)  # snmpv3, lldp, cdp, ssh, icmp
    schedule_cron: Mapped[str] = mapped_column(String(64), default="manual", nullable=False)
    is_authorized: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    snmpv3_username_encrypted: Mapped[str | None] = mapped_column(Text)
    snmpv3_auth_protocol: Mapped[str | None] = mapped_column(String(24))
    snmpv3_priv_protocol: Mapped[str | None] = mapped_column(String(24))
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DiscoveryRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "discovery_runs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    scope_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("discovery_scopes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    collector_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("network_collectors.id", ondelete="SET NULL"), index=True
    )
    triggered_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(
        String(32), default="queued", index=True, nullable=False
    )  # queued | running | completed | failed
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    discovered_devices_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_devices_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    disconnected_devices_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unverified_links_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(Text)

    neighbors: Mapped[list["DiscoveredNeighbor"]] = relationship(
        back_populates="discovery_run", cascade="all, delete-orphan"
    )


class DiscoveredNeighbor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "discovered_neighbors"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    discovery_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("discovery_runs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    local_device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL")
    )
    remote_device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL")
    )
    local_hostname: Mapped[str] = mapped_column(String(160), nullable=False)
    local_port: Mapped[str | None] = mapped_column(String(120))
    remote_hostname: Mapped[str] = mapped_column(String(160), nullable=False)
    remote_ip: Mapped[str | None] = mapped_column(String(64))
    remote_port: Mapped[str | None] = mapped_column(String(120))
    protocol: Mapped[str] = mapped_column(String(24), default="lldp", nullable=False)  # lldp | cdp | snmp
    verification_status: Mapped[str] = mapped_column(
        String(32), default="verified", nullable=False
    )  # verified | needs_verification | dismissed
    confidence_note: Mapped[str | None] = mapped_column(String(255))

    discovery_run: Mapped["DiscoveryRun"] = relationship(back_populates="neighbors")


class TroubleshootingTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "troubleshooting_tasks"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    collector_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("network_collectors.id", ondelete="SET NULL"), index=True
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL"), index=True
    )
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    operation: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # ping | traceroute | dns_lookup | connectivity_test | interface_status
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True, nullable=False)
    output_text: Mapped[str | None] = mapped_column(Text)
    result_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SshSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ssh_sessions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    collector_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("network_collectors.id", ondelete="SET NULL")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_email: Mapped[str] = mapped_column(String(255), nullable=False)
    is_read_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active | closed | timed_out
    timeout_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    activity_logs: Mapped[list["SshActivityLog"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="SshActivityLog.created_at.desc()"
    )


class SshActivityLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ssh_activity_logs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ssh_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    command: Mapped[str] = mapped_column(Text, nullable=False)
    was_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    output_preview: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    session: Mapped["SshSession"] = relationship(back_populates="activity_logs")
