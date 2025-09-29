import logging
from typing import List, Optional
from datetime import datetime, timezone

import asyncpg

from ..models.talent_profile import (
    TalentEducation,
    TalentEducationCreate,
    TalentReference,
    TalentReferenceCreate,
    TalentProject,
    TalentProjectCreate,
    TalentSkill,
    TalentSkillCreate,
    TalentWorkHistory,
    TalentWorkHistoryCreate,
)

logger = logging.getLogger(__name__)


class TalentProfileCRUD:
    _tables_initialized = {
        "education": False,
        "work_history": False,
        "skill": False,
        "project": False,
        "reference": False,
    }

    async def _ensure_table(self, conn: asyncpg.Connection, table_key: str, create_sql: str) -> None:
        if not self._tables_initialized[table_key]:
            await conn.execute(create_sql)
            self._tables_initialized[table_key] = True

    # ---- Education ----
    _EDUCATION_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS "click-hr".talent_education (
        education_id SERIAL PRIMARY KEY,
        talent_id INTEGER NOT NULL REFERENCES "click-hr".talent(talent_id) ON DELETE CASCADE,
        institution_name TEXT NOT NULL,
        degree TEXT NOT NULL,
        field_of_study TEXT,
        location TEXT,
        start_date DATE,
        end_date DATE,
        currently_enrolled BOOLEAN DEFAULT FALSE,
        description TEXT,
        degree_image_url TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ
    );
    """

    async def create_education(
        self,
        conn: asyncpg.Connection,
        talent_id: int,
        payload: TalentEducationCreate,
    ) -> TalentEducation:
        await self._ensure_table(conn, "education", self._EDUCATION_TABLE_SQL)
        query = """
        INSERT INTO "click-hr".talent_education (
            talent_id, institution_name, degree, field_of_study, location,
            start_date, end_date, currently_enrolled, description, degree_image_url
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        RETURNING education_id, talent_id, institution_name, degree, field_of_study,
                  location, start_date, end_date, currently_enrolled, description,
                  degree_image_url, created_at, updated_at;
        """
        record = await conn.fetchrow(
            query,
            talent_id,
            payload.institution_name,
            payload.degree,
            payload.field_of_study,
            payload.location,
            payload.start_date,
            payload.end_date,
            payload.currently_enrolled,
            payload.description,
            payload.degree_image_url,
        )
        logger.debug("Created education entry for talent %s", talent_id)
        return TalentEducation(**record)

    async def list_education(self, conn: asyncpg.Connection, talent_id: int) -> List[TalentEducation]:
        await self._ensure_table(conn, "education", self._EDUCATION_TABLE_SQL)
        query = """
        SELECT education_id, talent_id, institution_name, degree, field_of_study,
               location, start_date, end_date, currently_enrolled, description,
               degree_image_url, created_at, updated_at
        FROM "click-hr".talent_education
        WHERE talent_id = $1
        ORDER BY start_date NULLS LAST, created_at;
        """
        records = await conn.fetch(query, talent_id)
        return [TalentEducation(**row) for row in records]

    # ---- Work History ----
    _WORK_HISTORY_SQL = """
    CREATE TABLE IF NOT EXISTS "click-hr".talent_work_history (
        work_history_id SERIAL PRIMARY KEY,
        talent_id INTEGER NOT NULL REFERENCES "click-hr".talent(talent_id) ON DELETE CASCADE,
        job_title TEXT NOT NULL,
        company_name TEXT NOT NULL,
        location TEXT,
        start_date DATE,
        end_date DATE,
        currently_employed BOOLEAN DEFAULT FALSE,
        summary TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ
    );
    """

    async def create_work_history(
        self,
        conn: asyncpg.Connection,
        talent_id: int,
        payload: TalentWorkHistoryCreate,
    ) -> TalentWorkHistory:
        await self._ensure_table(conn, "work_history", self._WORK_HISTORY_SQL)
        query = """
        INSERT INTO "click-hr".talent_work_history (
            talent_id, job_title, company_name, location, start_date, end_date,
            currently_employed, summary
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        RETURNING work_history_id, talent_id, job_title, company_name, location,
                  start_date, end_date, currently_employed, summary, created_at, updated_at;
        """
        record = await conn.fetchrow(
            query,
            talent_id,
            payload.job_title,
            payload.company_name,
            payload.location,
            payload.start_date,
            payload.end_date,
            payload.currently_employed,
            payload.summary,
        )
        logger.debug("Created work history entry for talent %s", talent_id)
        return TalentWorkHistory(**record)

    async def list_work_history(self, conn: asyncpg.Connection, talent_id: int) -> List[TalentWorkHistory]:
        await self._ensure_table(conn, "work_history", self._WORK_HISTORY_SQL)
        query = """
        SELECT work_history_id, talent_id, job_title, company_name, location,
               start_date, end_date, currently_employed, summary, created_at, updated_at
        FROM "click-hr".talent_work_history
        WHERE talent_id = $1
        ORDER BY start_date NULLS LAST, created_at;
        """
        records = await conn.fetch(query, talent_id)
        return [TalentWorkHistory(**row) for row in records]

    # ---- Skills ----
    _SKILL_SQL = """
    CREATE TABLE IF NOT EXISTS "click-hr".talent_skills (
        skill_id SERIAL PRIMARY KEY,
        talent_id INTEGER NOT NULL REFERENCES "click-hr".talent(talent_id) ON DELETE CASCADE,
        category TEXT,
        skill_name TEXT NOT NULL,
        proficiency_level TEXT,
        years_experience NUMERIC,
        notes TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ
    );
    """

    async def create_skill(
        self,
        conn: asyncpg.Connection,
        talent_id: int,
        payload: TalentSkillCreate,
    ) -> TalentSkill:
        await self._ensure_table(conn, "skill", self._SKILL_SQL)
        query = """
        INSERT INTO "click-hr".talent_skills (
            talent_id, category, skill_name, proficiency_level, years_experience, notes
        ) VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING skill_id, talent_id, category, skill_name, proficiency_level,
                  years_experience, notes, created_at, updated_at;
        """
        record = await conn.fetchrow(
            query,
            talent_id,
            payload.category,
            payload.skill_name,
            payload.proficiency_level,
            payload.years_experience,
            payload.notes,
        )
        logger.debug("Created skill entry for talent %s", talent_id)
        return TalentSkill(**record)

    async def list_skills(self, conn: asyncpg.Connection, talent_id: int) -> List[TalentSkill]:
        await self._ensure_table(conn, "skill", self._SKILL_SQL)
        query = """
        SELECT skill_id, talent_id, category, skill_name, proficiency_level,
               years_experience, notes, created_at, updated_at
        FROM "click-hr".talent_skills
        WHERE talent_id = $1
        ORDER BY created_at;
        """
        records = await conn.fetch(query, talent_id)
        return [TalentSkill(**row) for row in records]

    # ---- Projects ----
    _PROJECT_SQL = """
    CREATE TABLE IF NOT EXISTS "click-hr".talent_projects (
        project_id SERIAL PRIMARY KEY,
        talent_id INTEGER NOT NULL REFERENCES "click-hr".talent(talent_id) ON DELETE CASCADE,
        project_name TEXT NOT NULL,
        description TEXT,
        project_date DATE,
        relevant_link TEXT,
        for_whom TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ
    );
    """

    async def create_project(
        self,
        conn: asyncpg.Connection,
        talent_id: int,
        payload: TalentProjectCreate,
    ) -> TalentProject:
        await self._ensure_table(conn, "project", self._PROJECT_SQL)
        query = """
        INSERT INTO "click-hr".talent_projects (
            talent_id, project_name, description, project_date, relevant_link, for_whom
        ) VALUES ($1, $2, $3, $4, $5, $6)
        RETURNING project_id, talent_id, project_name, description, project_date,
                  relevant_link, for_whom, created_at, updated_at;
        """
        record = await conn.fetchrow(
            query,
            talent_id,
            payload.project_name,
            payload.description,
            payload.project_date,
            payload.relevant_link,
            payload.for_whom,
        )
        logger.debug("Created project entry for talent %s", talent_id)
        return TalentProject(**record)

    async def list_projects(self, conn: asyncpg.Connection, talent_id: int) -> List[TalentProject]:
        await self._ensure_table(conn, "project", self._PROJECT_SQL)
        query = """
        SELECT project_id, talent_id, project_name, description, project_date,
               relevant_link, for_whom, created_at, updated_at
        FROM "click-hr".talent_projects
        WHERE talent_id = $1
        ORDER BY project_date NULLS LAST, created_at;
        """
        records = await conn.fetch(query, talent_id)
        return [TalentProject(**row) for row in records]

    # ---- References ----
    _REFERENCE_SQL = """
    CREATE TABLE IF NOT EXISTS "click-hr".talent_references (
        reference_id SERIAL PRIMARY KEY,
        talent_id INTEGER NOT NULL REFERENCES "click-hr".talent(talent_id) ON DELETE CASCADE,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone_contact TEXT,
        job_title TEXT,
        company TEXT,
        relationship TEXT,
        notes TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ
    );
    """

    async def create_reference(
        self,
        conn: asyncpg.Connection,
        talent_id: int,
        payload: TalentReferenceCreate,
    ) -> TalentReference:
        await self._ensure_table(conn, "reference", self._REFERENCE_SQL)
        query = """
        INSERT INTO "click-hr".talent_references (
            talent_id, full_name, email, phone_contact, job_title, company, relationship, notes
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        RETURNING reference_id, talent_id, full_name, email, phone_contact, job_title,
                  company, relationship, notes, created_at, updated_at;
        """
        record = await conn.fetchrow(
            query,
            talent_id,
            payload.full_name,
            payload.email,
            payload.phone_contact,
            payload.job_title,
            payload.company,
            payload.relationship,
            payload.notes,
        )
        logger.debug("Created reference entry for talent %s", talent_id)
        return TalentReference(**record)

    async def list_references(self, conn: asyncpg.Connection, talent_id: int) -> List[TalentReference]:
        await self._ensure_table(conn, "reference", self._REFERENCE_SQL)
        query = """
        SELECT reference_id, talent_id, full_name, email, phone_contact, job_title,
               company, relationship, notes, created_at, updated_at
        FROM "click-hr".talent_references
        WHERE talent_id = $1
        ORDER BY created_at;
        """
        records = await conn.fetch(query, talent_id)
        return [TalentReference(**row) for row in records]

    # ---- Aggregate helper ----
    async def load_full_profile(
        self,
        conn: asyncpg.Connection,
        talent_id: int,
    ) -> dict:
        profile = {
            "educations": await self.list_education(conn, talent_id),
            "work_history": await self.list_work_history(conn, talent_id),
            "skills": await self.list_skills(conn, talent_id),
            "projects": await self.list_projects(conn, talent_id),
            "references": await self.list_references(conn, talent_id),
        }
        return profile


talent_profile_crud = TalentProfileCRUD()
