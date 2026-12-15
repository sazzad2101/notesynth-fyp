"""
Administrator pages, rebuilt minimal (6 Dec 2026): To do, one page per university, Usage with storage, and the
email log. See services/adminviews.py and services/maillog.py. Included by api/main.py.
"""
from fastapi import APIRouter, Depends

from ..services import adminviews as AV, maillog as ML
from .main import get_db, me

router = APIRouter()


@router.get("/admin/todo")
def admin_todo(u=Depends(me), db=Depends(get_db)):
    return AV.todo(db, u)


@router.get("/admin/usage/overview")
def admin_usage_overview(u=Depends(me), db=Depends(get_db)):
    return AV.usage(db, u)


@router.get("/admin/universities/{inst_id}/detail")
def admin_university_detail(inst_id: int, u=Depends(me), db=Depends(get_db)):
    return AV.university(db, u, inst_id)


@router.get("/admin/emails")
def admin_emails(u=Depends(me), db=Depends(get_db)):
    return ML.summary(db, u)


@router.get("/admin/emails/list")
def admin_emails_list(institution_id: int | None = None, kind: str = "", status: str = "", q: str = "",
                      u=Depends(me), db=Depends(get_db)):
    return ML.listing(db, u, institution_id, kind, status, q)


@router.get("/admin/emails/{log_id}")
def admin_email(log_id: int, u=Depends(me), db=Depends(get_db)):
    return ML.one(db, u, log_id)


@router.post("/admin/emails/{log_id}/resend")
def admin_email_resend(log_id: int, u=Depends(me), db=Depends(get_db)):
    return ML.resend(db, u, log_id)


@router.post("/admin/emails/{log_id}/dismiss")
def admin_email_dismiss(log_id: int, u=Depends(me), db=Depends(get_db)):
    return ML.dismiss(db, u, log_id)
