from pydantic import BaseModel, EmailStr, Field, model_validator
from typing import Optional, List, Dict, Any
from .talent_profile import (
    TalentEducation,
    TalentEducationCreate,
    TalentWorkHistory,
    TalentWorkHistoryCreate,
    TalentSkill,
    TalentSkillCreate,
    TalentProject,
    TalentProjectCreate,
    TalentReference,
    TalentReferenceCreate,
)
from datetime import datetime
import json # For handling custom_fields (JSON string)

# This class defines a data model for storing information about talents, including personal details,
# contact information, social media profiles, and various settings.
class TalentBase(BaseModel):
    first_name: str = Field(..., max_length=255)
    last_name: str = Field(..., max_length=255)
    headline: Optional[str] = Field(None, max_length=255, description="Short description of the talent.")
    country: Optional[str] = Field(None, max_length=255)
    address_1: Optional[str] = Field(None, max_length=255)
    address_2: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=255)
    state_province_region: Optional[str] = Field(None, max_length=255)
    zip_postal_code: Optional[str] = Field(None, max_length=20)
    home_office: Optional[str] = Field(None, max_length=255)
    geo_location: Optional[str] = Field(None, max_length=255) # Corrected typo from DDL
    school_district: Optional[str] = Field(None, max_length=255)
    mobile_phone: Optional[str] = Field(None, max_length=20) # Corrected typo from DDL
    work_phone: Optional[str] = Field(None, max_length=20)
    home_phone: Optional[str] = Field(None, max_length=20)
    email: EmailStr = Field(..., description="Primary email address of the talent, used for login.") # Assumed NOT NULL UNIQUE for login
    email_2: Optional[EmailStr] = Field(None, description="Secondary email address of the talent.")
    ssn: Optional[str] = Field(None, max_length=255, description="Social Security Number (if applicable).")
    employment_type: Optional[str] = Field(None, max_length=50, description="Employment type (e.g., 'Full-Time', 'Part-Time').")
    linked_in_profile: Optional[str] = Field(None, max_length=255)
    facebook_profile: Optional[str] = Field(None, max_length=255)
    twitter_profile: Optional[str] = Field(None, max_length=255)
    instagram_profile: Optional[str] = Field(None, max_length=255)
    youtube_profile: Optional[str] = Field(None, max_length=255)
    tiktok_profile: Optional[str] = Field(None, max_length=255)
    pinterest_profile: Optional[str] = Field(None, max_length=255)
    skype_id: Optional[str] = Field(None, max_length=255)
    whatsapp_number: Optional[str] = Field(None, max_length=20)
    wechat_id: Optional[str] = Field(None, max_length=255)
    viber_id: Optional[str] = Field(None, max_length=255)
    signal_id: Optional[str] = Field(None, max_length=255)
    telegram_username: Optional[str] = Field(None, max_length=255)
    discord_username: Optional[str] = Field(None, max_length=255)
    github: Optional[str] = Field(None, max_length=255)
    personal_site: Optional[str] = Field(None, max_length=255)
    custom_fields: Optional[str] = Field(None, description="Custom fields in JSON string format.") # Expected as JSON string
    talent_status: Optional[str] = Field("Active", max_length=50, description="Status of the talent.")
    applicant_tags: Optional[str] = Field(None, description="Comma-separated tags.")
    details_notes: Optional[str] = Field(None, description="Additional details or notes.")
    industry_experience: Optional[str] = Field(None, description="Comma-separated industry experience values.") # Changed to string
    applicant_source: Optional[str] = Field(None, max_length=255)
    certification: Optional[str] = Field(None, description="Comma-separated certifications.")
    add_to_hotlist: Optional[bool] = Field(False)
    is_active: Optional[bool] = Field(True)
    is_deleted: Optional[bool] = Field(False)
    online_applicant: Optional[bool] = Field(False)
    show_contact_info: Optional[bool] = Field(True)
    show_personal_info: Optional[bool] = Field(True)
    show_social_media_info: Optional[bool] = Field(True)

# The `TalentCreate` class defines attributes for creating a talent profile, including email and login
# password requirements.
class TalentCreate(TalentBase):
    email: EmailStr = Field(..., description="Primary email address of the talent, used for login.") # Re-assert NOT NULL for creation
    login_password: str = Field(..., min_length=8, description="Password for talent login.")
    educations: Optional[List[TalentEducationCreate]] = None
    work_history: Optional[List[TalentWorkHistoryCreate]] = None
    skills: Optional[List[TalentSkillCreate]] = None
    projects: Optional[List[TalentProjectCreate]] = None
    references: Optional[List[TalentReferenceCreate]] = None

class TalentUpdate(TalentBase):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = Field(None, description="Primary email address of the talent.") # Can be updated
    login_password: Optional[str] = Field(None, min_length=8, description="New password for talent login.")

class Talent(TalentBase):
    talent_id: int
    created_date_time: Optional[datetime]
    created_by: Optional[str] = Field(None, max_length=255)
    updated_date_time: Optional[datetime]
    updated_by: Optional[str] = Field(None, max_length=255)
    educations: Optional[List[TalentEducation]] = None
    work_history: Optional[List[TalentWorkHistory]] = None
    skills: Optional[List[TalentSkill]] = None
    projects: Optional[List[TalentProject]] = None
    references: Optional[List[TalentReference]] = None

    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }
        # Custom validator for custom_fields (if it's JSON string in DB)
        @classmethod
        def __get_validators__(cls):
            yield cls.validate_custom_fields

        @classmethod
        def validate_custom_fields(cls, v):
            if isinstance(v, str):
                try:
                    return json.loads(v) # Parse JSON string to Python dict on read
                except json.JSONDecodeError:
                    raise ValueError("Custom fields is not valid JSON string.")
            if isinstance(v, dict): # Allow dict input as well
                return v
            if v is None: # Allow None
                return None
            raise ValueError("Custom fields must be a valid JSON string, dictionary, or None.")

# For login requests specific to this service
class TalentLogin(BaseModel):
    email: EmailStr
    password: str


class TalentSignupRequest(BaseModel):
    first_name: str = Field(..., max_length=255)
    last_name: str = Field(..., max_length=255)
    phone_number: str = Field(..., max_length=20)
    email: EmailStr
    password: str = Field(..., min_length=8)
    confirm_password: str = Field(..., min_length=8)
    accept_terms: bool = Field(..., description="User must accept the latest terms and conditions.")
    terms_version: Optional[str] = Field(
        None,
        max_length=32,
        description="Identifier for the terms version accepted by the user.",
    )

    @model_validator(mode="after")
    def validate_passwords_and_terms(self):
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match.")
        if not self.accept_terms:
            raise ValueError("Terms and conditions must be accepted.")
        return self


class TalentAuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TalentSignupResponse(BaseModel):
    talent_id: int
    first_name: str
    last_name: str
    email: EmailStr
    phone_number: str | None = None
    terms_version: Optional[str] = None
    requires_email_verification: bool = True
    detail: str


