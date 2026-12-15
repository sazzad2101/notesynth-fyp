"""
Activity endpoints (16 Nov 2026) - see notesynth/services/activity.py. Included by api/main.py only when activity is
switched on (NOTESYNTH_ACTIVITY, default on); delete this file and that one line to remove the feature.
"""
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from ..services import activity as ACT
from .main import get_db, me, sctx

router = APIRouter()


class PingIn(BaseModel):
    page: str = "Home page"


@router.post("/activity/guest-ping")
def guest_ping(body: PingIn, request: Request, db=Depends(get_db)):
    """A signed-out visitor's page reporting in (the interface sends it about once a minute)."""
    return ACT.guest_ping(db, sctx(request), body.page)


@router.get("/admin/activity")
def activity(u=Depends(me), db=Depends(get_db)):
    return ACT.overview(db, u)


@router.get("/admin/activity/users/{user_id}")
def activity_person(user_id: int, u=Depends(me), db=Depends(get_db)):
    return ACT.person(db, u, user_id)


@router.post("/admin/activity/sessions/{session_id}/sign-out")
def activity_sign_out(session_id: int, u=Depends(me), db=Depends(get_db)):
    return ACT.sign_out(db, u, session_id)
