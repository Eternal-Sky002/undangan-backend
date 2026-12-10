from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Invitation, RSVP
from app.schemas import (
    InvitationCreate,
    InvitationResponse,
    InvitationUpdate,
    RSVPCreate,
    RSVPResponse,
    RSVPUpdate,
)

router = APIRouter(prefix="/api")


def get_invitation_or_404(db: Session, slug: str) -> Invitation:
    invitation = db.scalar(select(Invitation).where(Invitation.slug == slug))
    if invitation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Undangan tidak ditemukan.")
    return invitation


def get_rsvp_or_404(db: Session, rsvp_id: int) -> RSVP:
    rsvp = db.scalar(
        select(RSVP).where(RSVP.id == rsvp_id)
    )
    if rsvp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RSVP tidak ditemukan.")
    return rsvp


def build_invitation_message(invitation: Invitation, invitation_base_url: str) -> str:
    invitation_url = f"{invitation_base_url}/{invitation.slug}"
    return (
        "Kepada Yth.\n"
        "Bapak/Ibu/Saudara/i\n\n"
        "Assalamu'alaikum warahmatullahi wabarakatuh\n\n"
        f"Dengan penuh kebahagiaan, kami mengundang *{invitation.name}* "
        "untuk hadir di acara pernikahan kami.\n\n"
        f"Info lengkap dari acara bisa ditemukan di:\n"
        f"{invitation_url}\n\n"
        "Merupakan suatu kehormatan dan kebahagiaan bagi kami apabila "
        "Bapak/Ibu/Saudara/i berkenan hadir.\n\n"
        "Terima kasih atas perhatian dan doa restunya.\n\n"
        "Wassalamu'alaikum warahmatullahi wabarakatuh"
    )


def invitation_response(
    invitation: Invitation, invitation_base_url: str
) -> InvitationResponse:
    return InvitationResponse(
        id=invitation.id,
        name=invitation.name,
        slug=invitation.slug,
        created_at=invitation.created_at,
        updated_at=invitation.updated_at,
        invitation_message=build_invitation_message(invitation, invitation_base_url),
    )


@router.post(
    "/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_invitation(
    payload: InvitationCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    invitation = Invitation(name=payload.name, slug=payload.slug)
    db.add(invitation)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Slug undangan sudah digunakan."
        ) from None
    db.refresh(invitation)
    return invitation_response(invitation, request.app.state.invitation_base_url)


@router.get("/invitations", response_model=list[InvitationResponse])
def list_invitations(request: Request, db: Session = Depends(get_db)):
    invitations = db.scalars(
        select(Invitation).order_by(Invitation.created_at.desc())
    ).all()
    return [
        invitation_response(invitation, request.app.state.invitation_base_url)
        for invitation in invitations
    ]


@router.get("/invitations/{slug}", response_model=InvitationResponse)
def read_invitation(slug: str, request: Request, db: Session = Depends(get_db)):
    invitation = get_invitation_or_404(db, slug)
    return invitation_response(invitation, request.app.state.invitation_base_url)


@router.get(
    "/invitations/{slug}/message",
    response_class=PlainTextResponse,
)
def read_invitation_message(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
):
    invitation = get_invitation_or_404(db, slug)
    return build_invitation_message(invitation, request.app.state.invitation_base_url)


@router.patch("/invitations/{slug}", response_model=InvitationResponse)
def update_invitation(
    slug: str,
    payload: InvitationUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    invitation = get_invitation_or_404(db, slug)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(invitation, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Slug undangan sudah digunakan."
        ) from None
    db.refresh(invitation)
    return invitation_response(invitation, request.app.state.invitation_base_url)


@router.delete("/invitations/{slug}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invitation(slug: str, db: Session = Depends(get_db)):
    invitation = get_invitation_or_404(db, slug)
    db.delete(invitation)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/rsvps",
    response_model=RSVPResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_rsvp(payload: RSVPCreate, db: Session = Depends(get_db)):
    rsvp = RSVP(**payload.model_dump())
    db.add(rsvp)
    db.commit()
    db.refresh(rsvp)
    return rsvp


@router.get("/rsvps", response_model=list[RSVPResponse])
def list_rsvps(db: Session = Depends(get_db)):
    return db.scalars(
        select(RSVP)
        .order_by(RSVP.created_at.desc())
    ).all()


@router.get("/rsvps/{rsvp_id}", response_model=RSVPResponse)
def read_rsvp(rsvp_id: int, db: Session = Depends(get_db)):
    return get_rsvp_or_404(db, rsvp_id)


@router.patch("/rsvps/{rsvp_id}", response_model=RSVPResponse)
def update_rsvp(
    rsvp_id: int, payload: RSVPUpdate, db: Session = Depends(get_db)
):
    rsvp = get_rsvp_or_404(db, rsvp_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rsvp, field, value)
    db.commit()
    db.refresh(rsvp)
    return rsvp


@router.delete(
    "/rsvps/{rsvp_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_rsvp(rsvp_id: int, db: Session = Depends(get_db)):
    rsvp = get_rsvp_or_404(db, rsvp_id)
    db.delete(rsvp)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
