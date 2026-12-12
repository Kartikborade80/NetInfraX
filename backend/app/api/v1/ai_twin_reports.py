import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.rbac import require_permission, resolve_organization_id, user_has_permission
from app.db.session import get_db
from app.models.intelligence import AiConversation, AiMessage, GeneratedReport, ReportSchedule
from app.models.user import User
from app.schemas.intelligence import (
    AiAskRequest,
    AiConversationOut,
    GeneratedReportOut,
    ReportGenerateRequest,
    ReportScheduleCreate,
    ReportScheduleOut,
    WhatIfSimulationRequest,
)
from app.services.ai_assistant import (
    answer_with_rag,
    detect_network_anomalies,
    predictive_maintenance_recommendations,
)
from app.services.audit import extract_client_ip, record_audit_log
from app.services.digital_twin import get_digital_twin_state, simulate_what_if
from app.services.reports_generator import REPORT_TYPES, build_report_dataset, render_report_bytes
from app.services.storage import read_bytes, upload_bytes

router = APIRouter(tags=["AI Network Assistant, Digital Twin & Reports"])


# --- AI Network Assistant ---


@router.get("/ai/conversations", response_model=list[AiConversationOut])
def list_ai_conversations(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(AiConversation)
            .options(joinedload(AiConversation.messages))
            .where(
                AiConversation.organization_id == org_id,
                AiConversation.user_id == current_user.id,
            )
            .order_by(AiConversation.updated_at.desc())
            .limit(20)
        )
        .unique()
        .all()
    )


@router.post("/ai/ask")
def ask_ai_assistant(
    payload: AiAskRequest,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    if payload.conversation_id:
        conv = db.scalar(
            select(AiConversation).where(
                AiConversation.id == payload.conversation_id,
                AiConversation.organization_id == org_id,
                AiConversation.user_id == current_user.id,
            )
        )
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    else:
        conv = AiConversation(
            organization_id=org_id,
            user_id=current_user.id,
            title=payload.question[:80],
        )
        db.add(conv)
        db.flush()

    db.add(
        AiMessage(
            organization_id=org_id,
            conversation_id=conv.id,
            role="user",
            content=payload.question,
        )
    )

    include_configs = user_has_permission(current_user, "configs:read")
    rag_res = answer_with_rag(
        db,
        org_id=org_id,
        question=payload.question,
        include_configs=include_configs,
    )
    conv.provider_used = rag_res["provider_used"]

    assistant_msg = AiMessage(
        organization_id=org_id,
        conversation_id=conv.id,
        role="assistant",
        content=rag_res["answer"],
        citations_json=rag_res["citations"],
        provider_used=rag_res["provider_used"],
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": str(conv.id),
        "answer": assistant_msg.content,
        "citations": assistant_msg.citations_json,
        "provider_used": assistant_msg.provider_used,
    }


@router.get("/ai/insights")
def get_ai_anomalies_and_predictions(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    return {
        "configured_provider": get_settings().AI_PROVIDER,
        "anomalies": detect_network_anomalies(db, org_id),
        "predictive_recommendations": predictive_maintenance_recommendations(db, org_id),
    }


# --- Network Digital Twin & What-If ---


@router.get("/digital-twin/state")
def digital_twin_state(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("diagrams:read")),
    db: Session = Depends(get_db),
):
    return get_digital_twin_state(db, org_id)


@router.post("/digital-twin/simulate")
def digital_twin_what_if(
    payload: WhatIfSimulationRequest,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("diagrams:read")),
    db: Session = Depends(get_db),
):
    link_fails = [(pair[0], pair[1]) for pair in payload.failed_link_pairs if len(pair) == 2]
    link_adds = [(pair[0], pair[1]) for pair in payload.added_redundant_links if len(pair) == 2]
    return simulate_what_if(
        db,
        org_id,
        failed_device_ids=payload.failed_device_ids,
        failed_link_pairs=link_fails,
        added_redundant_links=link_adds,
    )


# --- Reports & Documentation ---


@router.get("/reports/types")
def list_report_types(_: User = Depends(require_permission("reports:read"))):
    return {"types": REPORT_TYPES}


@router.get("/reports", response_model=list[GeneratedReportOut])
def list_generated_reports(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(GeneratedReport)
            .where(GeneratedReport.organization_id == org_id)
            .order_by(GeneratedReport.created_at.desc())
            .limit(50)
        ).all()
    )


@router.post("/reports/generate", response_model=GeneratedReportOut, status_code=status.HTTP_201_CREATED)
def generate_report(
    payload: ReportGenerateRequest,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    valid_keys = {r["key"] for r in REPORT_TYPES}
    if payload.report_type not in valid_keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported report type")

    dataset = build_report_dataset(db, org_id, payload.report_type)
    raw_bytes, content_type = render_report_bytes(dataset, payload.export_format)
    settings = get_settings()
    key = f"{org_id}/reports/{payload.report_type}_{uuid.uuid4().hex[:8]}.{payload.export_format}"
    storage_key = upload_bytes(settings.S3_BUCKET_REPORTS, key, raw_bytes, content_type)

    rep = GeneratedReport(
        organization_id=org_id,
        created_by_id=current_user.id,
        report_type=payload.report_type,
        title=dataset["title"],
        export_format=payload.export_format,
        storage_key=storage_key,
        size_bytes=len(raw_bytes),
    )
    db.add(rep)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="report.generated",
        resource_type="report",
        resource_id=rep.id,
        summary=f"Generated {payload.export_format.upper()} report '{rep.title}'",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(rep)
    return rep


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    rep = db.scalar(
        select(GeneratedReport).where(
            GeneratedReport.id == report_id, GeneratedReport.organization_id == org_id
        )
    )
    if not rep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    data = read_bytes(rep.storage_key)
    if data is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report binary missing")
    mime_map = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv": "text/csv",
    }
    return Response(
        content=data,
        media_type=mime_map.get(rep.export_format, "application/octet-stream"),
        headers={"Content-Disposition": f'attachment; filename="{rep.report_type}.{rep.export_format}"'},
    )


@router.get("/reports/schedules", response_model=list[ReportScheduleOut])
def list_report_schedules(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(ReportSchedule)
            .where(ReportSchedule.organization_id == org_id)
            .order_by(ReportSchedule.name)
        ).all()
    )


@router.post("/reports/schedules", response_model=ReportScheduleOut, status_code=status.HTTP_201_CREATED)
def create_report_schedule(
    payload: ReportScheduleCreate,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    sched = ReportSchedule(
        organization_id=org_id,
        created_by_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return sched


@router.delete("/reports/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report_schedule(
    schedule_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(ReportSchedule).where(
            ReportSchedule.id == schedule_id, ReportSchedule.organization_id == org_id
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")
    db.delete(row)
    db.commit()
