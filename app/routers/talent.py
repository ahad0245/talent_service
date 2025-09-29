import logging
import os
from datetime import datetime, timedelta, timezone
from typing import List
from uuid import uuid4

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status


from ..database import db
from ..models.talent_profile import (
    TalentEducation,
    TalentEducationCreate,
    TalentProject,
    TalentProjectCreate,
    TalentReference,
    TalentReferenceCreate,
    TalentSkill,
    TalentSkillCreate,
    TalentWorkHistory,
    TalentWorkHistoryCreate,
)

from ..models.talent import (
    Talent,
    TalentCreate,
    TalentUpdate,
    TalentLogin,
    TalentSignupRequest,
    TalentSignupResponse,
    TalentAuthResponse,
)
from ..crud.talent import talent_crud
from ..crud.talent_profile import talent_profile_crud
from ..auth import create_access_token, get_current_active_user
from ..services.email import email_service

logger = logging.getLogger(__name__)

EMAIL_VERIFICATION_EXP_MINUTES = int(os.getenv("EMAIL_VERIFICATION_EXP_MINUTES", "1440"))
EMAIL_VERIFICATION_LINK_BASE = os.getenv("EMAIL_VERIFICATION_LINK_BASE", "")
TERMS_DEFAULT_VERSION = os.getenv("TERMS_DEFAULT_VERSION", "latest")



def _build_verification_link(token: str) -> str:
    if EMAIL_VERIFICATION_LINK_BASE:
        if "{token}" in EMAIL_VERIFICATION_LINK_BASE:
            return EMAIL_VERIFICATION_LINK_BASE.replace("{token}", token)
        separator = '&' if '?' in EMAIL_VERIFICATION_LINK_BASE else '?'
        base = EMAIL_VERIFICATION_LINK_BASE.rstrip('/')
        return f"{base}{separator}token={token}"
    return f"/talent/verify-email/{token}"

# --- CORRECTED: Remove the router-wide dependency ---
router = APIRouter(
    prefix="/talent",
    tags=["Talent"]
)




async def _persist_profile_segments(
    conn: asyncpg.Connection,
    talent_id: int,
    payload,
) -> dict:
    profile_updates = {}

    def _maybe_iter(name):
        value = getattr(payload, name, None)
        if value:
            return list(value)
        return []

    try:
        educations = _maybe_iter("educations")
        if educations:
            profile_updates["educations"] = [
                await talent_profile_crud.create_education(conn, talent_id, education)
                for education in educations
            ]

        work_history = _maybe_iter("work_history")
        if work_history:
            profile_updates["work_history"] = [
                await talent_profile_crud.create_work_history(conn, talent_id, record)
                for record in work_history
            ]

        skills = _maybe_iter("skills")
        if skills:
            profile_updates["skills"] = [
                await talent_profile_crud.create_skill(conn, talent_id, skill)
                for skill in skills
            ]

        projects = _maybe_iter("projects")
        if projects:
            profile_updates["projects"] = [
                await talent_profile_crud.create_project(conn, talent_id, project)
                for project in projects
            ]

        references = _maybe_iter("references")
        if references:
            profile_updates["references"] = [
                await talent_profile_crud.create_reference(conn, talent_id, reference)
                for reference in references
            ]
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(
            "Failed to persist profile sections for talent %s: %s", talent_id, exc
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store extended talent profile data.",
        ) from exc

    return profile_updates



async def _authenticate_talent_user(
    credentials: TalentLogin,
    request: Request,
    conn: asyncpg.Connection,
) -> TalentAuthResponse:
    talent_record_dict = await talent_crud.get_talent_by_email(conn, credentials.email)
    if not talent_record_dict or not talent_crud.verify_password(
        credentials.password, talent_record_dict["login_password"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    if not talent_record_dict.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Talent account is inactive",
        )

    client_host = request.client.host if request.client else None
    await talent_crud.update_last_login(conn, talent_record_dict["talent_id"], client_host)

    access_token = create_access_token(data={"sub": str(talent_record_dict["talent_id"])})
    return TalentAuthResponse(access_token=access_token)


@router.post(
    "/signup",
    response_model=TalentSignupResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new talent user",
)
async def signup_talent_user(
    signup: TalentSignupRequest,
    request: Request,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    existing_talent = await talent_crud.get_talent_by_email(conn, signup.email)
    if existing_talent:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A talent account with this email already exists.",
        )

    terms_version = signup.terms_version or TERMS_DEFAULT_VERSION
    accepted_terms_at = datetime.now(timezone.utc)

    talent_payload = TalentCreate(
        first_name=signup.first_name,
        last_name=signup.last_name,
        email=signup.email,
        login_password=signup.password,
        mobile_phone=signup.phone_number,
        talent_status="Pending Verification",
        is_active=False,
    )

    try:
        new_talent = await talent_crud.create_talent(
            conn,
            talent_payload,
            created_by_user="talent_signup_api",
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error creating talent during signup flow: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error.",
        ) from exc

    profile_updates = await _persist_profile_segments(conn, new_talent.talent_id, signup)
    if profile_updates:
        talent_data = new_talent.model_dump()
        talent_data.update(profile_updates)
        new_talent = Talent(**talent_data)

    verification_token = uuid4()
    expires_at = accepted_terms_at + timedelta(minutes=EMAIL_VERIFICATION_EXP_MINUTES)

    try:
        await talent_crud.create_email_verification_entry(
            conn,
            talent_id=new_talent.talent_id,
            token=verification_token,
            expires_at=expires_at,
            terms_version=terms_version,
            accepted_terms_at=accepted_terms_at,
            created_by_user="talent_signup_api",
        )
    except Exception as exc:
        logger.exception("Failed to persist email verification entry for talent ID %s: %s", new_talent.talent_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to prepare email verification token.",
        ) from exc

    verification_link = _build_verification_link(str(verification_token))
    minutes_until_expiry = EMAIL_VERIFICATION_EXP_MINUTES

    subject = "Verify your Talent Service account"
    body_text = f"""Hi {new_talent.first_name},

Thanks for signing up. Please confirm your email address by opening the link below:
{verification_link}

This link expires in {minutes_until_expiry} minutes. If you did not request access, you can safely ignore this message.
"""
    body_html = f"""<p>Hi {new_talent.first_name},</p>
<p>Thanks for signing up. Please confirm your email address by selecting the link below:</p>
<p><a href="{verification_link}">Verify my account</a></p>
<p>This link expires in {minutes_until_expiry} minutes. If you did not request access, you can safely ignore this message.</p>
"""

    try:
        await email_service.send_email(
            subject=subject,
            recipients=[str(new_talent.email)],
            body_text=body_text,
            body_html=body_html,
        )
    except RuntimeError as exc:
        logger.error("Email service misconfigured: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Email service is not configured. Contact support.",
        ) from exc
    except Exception as exc:
        logger.exception("Failed to send verification email to %s: %s", new_talent.email, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send verification email. Please try again later.",
        ) from exc

    detail_message = (
        f"Verification email sent to {new_talent.email}."
        f" Please complete verification within {minutes_until_expiry} minutes to activate your account."
    )

    return TalentSignupResponse(
        talent_id=new_talent.talent_id,
        first_name=new_talent.first_name,
        last_name=new_talent.last_name,
        email=new_talent.email,
        phone_number=new_talent.mobile_phone,
        terms_version=terms_version,
        requires_email_verification=True,
        detail=detail_message,
    )



# --- PUBLIC ROUTE: Create Talent ---
@router.post(
    "/",
    response_model=Talent,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new talent record"
)
async def create_talent(
    talent: TalentCreate,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    created_by_user = "talent_creator_api"
    try:
        new_talent = await talent_crud.create_talent(conn, talent, created_by_user)
        profile_updates = await _persist_profile_segments(conn, new_talent.talent_id, talent)
        if profile_updates:
            talent_data = new_talent.model_dump()
            talent_data.update(profile_updates)
            new_talent = Talent(**talent_data)
        return new_talent
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error.")

# --- PUBLIC ROUTE: Talent Login ---
@router.post(
    "/login",
    summary="Authenticate a talent user and get JWT token",
    response_model=TalentAuthResponse,
)
async def login_talent_user_for_access_token(
    credentials: TalentLogin,
    request: Request,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await _authenticate_talent_user(credentials, request, conn)


@router.post(
    "/signin",
    summary="Alias for talent login endpoint",
    response_model=TalentAuthResponse,
)
async def signin_talent_user(
    credentials: TalentLogin,
    request: Request,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await _authenticate_talent_user(credentials, request, conn)

@router.get(
    "/verify-email/{verification_token}",
    summary="Verify a talent user's email address",
    response_model=TalentAuthResponse,
)
async def verify_talent_email(
    verification_token: str,
    request: Request,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    talent_id = await talent_crud.consume_email_verification_token(conn, verification_token)
    if not talent_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification token is invalid or expired.",
        )

    talent_record = await talent_crud.mark_talent_as_verified(
        conn,
        talent_id=talent_id,
        updated_by_user="talent_email_verification",
    )
    if not talent_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Talent account not found for verification.",
        )

    client_host = request.client.host if request.client else None
    await talent_crud.update_last_login(conn, talent_id, client_host)

    access_token = create_access_token(data={"sub": str(talent_id)})
    return TalentAuthResponse(access_token=access_token)


# --- PROTECTED ROUTES: Apply security individually ---
@router.get(
    "/",
    response_model=List[Talent],
    summary="Retrieve all talent records",
    dependencies=[Depends(get_current_active_user)]
)
async def read_talent(
    limit: int = 100, offset: int = 0, conn: asyncpg.Connection = Depends(db.get_connection)
):
    return await talent_crud.get_all_talent(conn, limit, offset)

@router.get(
    "/{talent_id}",
    response_model=Talent,
    summary="Retrieve a talent record by ID",
    dependencies=[Depends(get_current_active_user)]
)
async def read_talent_by_id(
    talent_id: int,
    include_profile: bool = Query(False, description="Include education, skills, projects, references, and work history"),
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    talent_record = await talent_crud.get_talent_by_id(conn, talent_id)
    if talent_record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Talent not found.")

    if include_profile:
        profile_data = await talent_profile_crud.load_full_profile(conn, talent_id)
        talent_data = talent_record.model_dump()
        talent_data.update(profile_data)
        return Talent(**talent_data)

    return talent_record




@router.get(
    "/{talent_id}/education",
    response_model=List[TalentEducation],
    summary="List talent education entries",
    dependencies=[Depends(get_current_active_user)],
)
async def list_talent_education(
    talent_id: int,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.list_education(conn, talent_id)


@router.post(
    "/{talent_id}/education",
    response_model=TalentEducation,
    status_code=status.HTTP_201_CREATED,
    summary="Add an education entry",
    dependencies=[Depends(get_current_active_user)],
)
async def create_talent_education(
    talent_id: int,
    payload: TalentEducationCreate,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.create_education(conn, talent_id, payload)


@router.get(
    "/{talent_id}/work-history",
    response_model=List[TalentWorkHistory],
    summary="List talent work history entries",
    dependencies=[Depends(get_current_active_user)],
)
async def list_talent_work_history(
    talent_id: int,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.list_work_history(conn, talent_id)


@router.post(
    "/{talent_id}/work-history",
    response_model=TalentWorkHistory,
    status_code=status.HTTP_201_CREATED,
    summary="Add a work history entry",
    dependencies=[Depends(get_current_active_user)],
)
async def create_talent_work_history(
    talent_id: int,
    payload: TalentWorkHistoryCreate,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.create_work_history(conn, talent_id, payload)


@router.get(
    "/{talent_id}/skills",
    response_model=List[TalentSkill],
    summary="List talent skills",
    dependencies=[Depends(get_current_active_user)],
)
async def list_talent_skills(
    talent_id: int,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.list_skills(conn, talent_id)


@router.post(
    "/{talent_id}/skills",
    response_model=TalentSkill,
    status_code=status.HTTP_201_CREATED,
    summary="Add a skill entry",
    dependencies=[Depends(get_current_active_user)],
)
async def create_talent_skill(
    talent_id: int,
    payload: TalentSkillCreate,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.create_skill(conn, talent_id, payload)


@router.get(
    "/{talent_id}/projects",
    response_model=List[TalentProject],
    summary="List talent projects",
    dependencies=[Depends(get_current_active_user)],
)
async def list_talent_projects(
    talent_id: int,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.list_projects(conn, talent_id)


@router.post(
    "/{talent_id}/projects",
    response_model=TalentProject,
    status_code=status.HTTP_201_CREATED,
    summary="Add a project entry",
    dependencies=[Depends(get_current_active_user)],
)
async def create_talent_project(
    talent_id: int,
    payload: TalentProjectCreate,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.create_project(conn, talent_id, payload)


@router.get(
    "/{talent_id}/references",
    response_model=List[TalentReference],
    summary="List talent references",
    dependencies=[Depends(get_current_active_user)],
)
async def list_talent_references(
    talent_id: int,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.list_references(conn, talent_id)


@router.post(
    "/{talent_id}/references",
    response_model=TalentReference,
    status_code=status.HTTP_201_CREATED,
    summary="Add a reference entry",
    dependencies=[Depends(get_current_active_user)],
)
async def create_talent_reference(
    talent_id: int,
    payload: TalentReferenceCreate,
    conn: asyncpg.Connection = Depends(db.get_connection),
):
    return await talent_profile_crud.create_reference(conn, talent_id, payload)

# (Add dependencies=[Depends(get_current_active_user)] to your PUT and DELETE routes as well)








