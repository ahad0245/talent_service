from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field


class TalentEducationBase(BaseModel):
    institution_name: str = Field(..., max_length=255)
    degree: str = Field(..., max_length=255)
    field_of_study: Optional[str] = Field(None, max_length=255)
    location: Optional[str] = Field(None, max_length=255)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    currently_enrolled: bool = False
    description: Optional[str] = None
    degree_image_url: Optional[str] = Field(None, max_length=512)


class TalentEducationCreate(TalentEducationBase):
    pass


class TalentEducation(TalentEducationBase):
    education_id: int
    talent_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TalentWorkHistoryBase(BaseModel):
    job_title: str = Field(..., max_length=255)
    company_name: str = Field(..., max_length=255)
    location: Optional[str] = Field(None, max_length=255)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    currently_employed: bool = False
    summary: Optional[str] = None


class TalentWorkHistoryCreate(TalentWorkHistoryBase):
    pass


class TalentWorkHistory(TalentWorkHistoryBase):
    work_history_id: int
    talent_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TalentSkillBase(BaseModel):
    category: Optional[str] = Field(None, max_length=255)
    skill_name: str = Field(..., max_length=255)
    proficiency_level: Optional[str] = Field(None, max_length=255)
    years_experience: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None


class TalentSkillCreate(TalentSkillBase):
    pass


class TalentSkill(TalentSkillBase):
    skill_id: int
    talent_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TalentProjectBase(BaseModel):
    project_name: str = Field(..., max_length=255)
    description: Optional[str] = None
    project_date: Optional[date] = None
    relevant_link: Optional[str] = Field(None, max_length=512)
    for_whom: Optional[str] = Field(None, max_length=255)


class TalentProjectCreate(TalentProjectBase):
    pass


class TalentProject(TalentProjectBase):
    project_id: int
    talent_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TalentReferenceBase(BaseModel):
    full_name: str = Field(..., max_length=255)
    email: str = Field(..., max_length=255)
    phone_contact: Optional[str] = Field(None, max_length=50)
    job_title: Optional[str] = Field(None, max_length=255)
    company: Optional[str] = Field(None, max_length=255)
    relationship: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None


class TalentReferenceCreate(TalentReferenceBase):
    pass


class TalentReference(TalentReferenceBase):
    reference_id: int
    talent_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
