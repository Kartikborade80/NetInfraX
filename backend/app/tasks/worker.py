from datetime import UTC, datetime

from celery import Celery
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.intelligence import ReportSchedule
from app.models.monitoring_config import BackupSchedule
from app.services.reports_generator import build_report_dataset, render_report_bytes
from app.services.storage import upload_bytes

settings = get_settings()

celery_app = Celery(
    "netinfrax_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)
celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "netinfrax-check-backup-schedules": {
            "task": "netinfrax.check_backup_schedules",
            "schedule": 60.0,
        },
        "netinfrax-run-scheduled-reports": {
            "task": "netinfrax.run_scheduled_reports",
            "schedule": 900.0,
        },
    },
)


@celery_app.task(name="netinfrax.run_scheduled_reports")
def run_scheduled_reports() -> dict:
    generated = 0
    with SessionLocal() as db:
        schedules = list(
            db.scalars(select(ReportSchedule).where(ReportSchedule.is_enabled.is_(True))).all()
        )
        for sched in schedules:
            dataset = build_report_dataset(db, sched.organization_id, sched.report_type)
            content, content_type = render_report_bytes(dataset, sched.export_format)
            key = f"{sched.organization_id}/scheduled_reports/{sched.report_type}.{sched.export_format}"
            upload_bytes(settings.S3_BUCKET_REPORTS, key, content, content_type)
            sched.last_sent_at = datetime.now(UTC)
            generated += 1
        db.commit()
    return {"reports_generated": generated}


@celery_app.task(name="netinfrax.check_backup_schedules")
def check_backup_schedules() -> dict:
    with SessionLocal() as db:
        count = len(
            list(db.scalars(select(BackupSchedule).where(BackupSchedule.is_enabled.is_(True))).all())
        )
    return {"active_backup_schedules": count}
