import asyncpg
import uuid
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from passlib.context import CryptContext

from ..models.talent import Talent, TalentCreate, TalentUpdate, TalentLogin
from ..services.app_user_sync import app_user_sync_service # <--- ADD THIS LINE for syncing with application users

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# The APPLICATION_USER_SERVICE_URL is now loaded and validated within app_user_sync_service
# No need to load it directly here or create httpx.AsyncClient here.


class TalentCRUD:
    @staticmethod
    def get_password_hash(password: str) -> str:
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    async def create_talent(
        self,
        conn: asyncpg.Connection,
        talent_data: TalentCreate,
        created_by_user: str
    ) -> Talent:
        # Note: Your DDL does not have a separate login_password for talent,
        # but the Pydantic model and login flow implies it.
        # It is assumed 'login_password' exists in the talent table.
        hashed_password = self.get_password_hash(talent_data.login_password)

        current_utc_time = datetime.now(timezone.utc)

        query = """
        INSERT INTO "click-hr".talent (
            first_name, last_name, headline, country, address_1, address_2, city,
            state_province_region, zip_postal_code, home_office, geo_location, school_district,
            mobile_phone, work_phone, home_phone, email, email_2, ssn, employment_type,
            linked_in_profile, facebook_profile, twitter_profile, instagram_profile,
            youtube_profile, tiktok_profile, pinterest_profile, skype_id, whatsapp_number,
            wechat_id, viber_id, signal_id, telegram_username, discord_username, github,
            personal_site, custom_fields, talent_status, applicant_tags, details_notes,
            industry_experience, applicant_source, certification, add_to_hotlist, is_active,
            is_deleted, online_applicant, created_date_time, show_contact_info,
            show_personal_info, show_social_media_info, created_by, updated_date_time, updated_by,
            login_password -- Assuming login_password column exists for password hash
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
            $11, $12, $13, $14, $15, $16, $17, $18, $19, $20,
            $21, $22, $23, $24, $25, $26, $27, $28, $29, $30,
            $31, $32, $33, $34, $35, $36, $37, $38, $39, $40,
            $41, $42, $43, $44, $45, $46, $47, $48, $49, $50, $51, $52,
            $53 , $54 -- For login_password
        ) RETURNING
            talent_id, first_name, last_name, headline, country, address_1, address_2, city,
            state_province_region, zip_postal_code, home_office, geo_location, school_district,
            mobile_phone, work_phone, home_phone, email, email_2, ssn, employment_type,
            linked_in_profile, facebook_profile, twitter_profile, instagram_profile,
            youtube_profile, tiktok_profile, pinterest_profile, skype_id, whatsapp_number,
            wechat_id, viber_id, signal_id, telegram_username, discord_username, github,
            personal_site, custom_fields, talent_status, applicant_tags, details_notes,
            industry_experience, applicant_source, certification, add_to_hotlist, is_active,
            is_deleted, online_applicant, created_date_time, show_contact_info,
            show_personal_info, show_social_media_info, created_by, updated_date_time, updated_by;
        """
        # For custom_fields, it's a JSON string in the DB, so stringify if it's a dict.
        # Pydantic model now expects str, so it should already be a string.
        custom_fields_value = talent_data.custom_fields
        # For industry_experience, it's a string in the DB.
        industry_experience_value = talent_data.industry_experience

        values = (
            talent_data.first_name, talent_data.last_name, talent_data.headline, talent_data.country,
            talent_data.address_1, talent_data.address_2, talent_data.city, talent_data.state_province_region,
            talent_data.zip_postal_code, talent_data.home_office, talent_data.geo_location, talent_data.school_district,
            talent_data.mobile_phone, talent_data.work_phone, talent_data.home_phone, talent_data.email,
            talent_data.email_2, talent_data.ssn, talent_data.employment_type, talent_data.linked_in_profile,
            talent_data.facebook_profile, talent_data.twitter_profile, talent_data.instagram_profile,
            talent_data.youtube_profile, talent_data.tiktok_profile, talent_data.pinterest_profile,
            talent_data.skype_id, talent_data.whatsapp_number, talent_data.wechat_id, talent_data.viber_id,
            talent_data.signal_id, talent_data.telegram_username, talent_data.discord_username,
            talent_data.github, talent_data.personal_site, custom_fields_value, talent_data.talent_status,
            talent_data.applicant_tags, talent_data.details_notes, industry_experience_value,
            talent_data.applicant_source, talent_data.certification, talent_data.add_to_hotlist,
            talent_data.is_active, talent_data.is_deleted, talent_data.online_applicant,
            current_utc_time, talent_data.show_contact_info, talent_data.show_personal_info,
            talent_data.show_social_media_info, created_by_user, current_utc_time, created_by_user,
            hashed_password # <--- For login_password
        )
        try:
            record = await conn.fetchrow(query, *values)
            if not record:
                raise ValueError("Failed to create talent: No record returned from DB.")

            new_talent = Talent(**record)
            logger.info(f"Created talent with ID: {new_talent.talent_id}")

            # --- Create entry in application_users table via API call ---
            # try:
            #     await app_user_sync_service.create_app_user_entry(
            #         user_id=new_talent.talent_id,
            #         user_type="candidate", # This service creates 'candidate' type users
            #         username=new_talent.email.split('@')[0], # Example username
            #         users_email=str(new_talent.email),
            #         company_id=None, # Talent users typically don't have a company_id here
            #         company_name=None,
            #         status=new_talent.talent_status # Inherit status from talent
            #     )
            #     logger.info(f"Successfully synced talent {new_talent.email} to application_users table.")
            # except Exception as sync_e:
            #     logger.error(f"Failed to sync talent {new_talent.email} to application_users table: {sync_e}", exc_info=True)
            #     pass

            return new_talent
        except asyncpg.exceptions.UniqueViolationError:
            logger.warning(f"Attempted to create talent with duplicate email: {talent_data.email}")
            raise ValueError(f"Talent with email '{talent_data.email}' already exists.")
        except Exception as e:
            logger.exception(f"Error creating talent: {e}", exc_info=True)
            raise

    async def get_talent_by_id(self, conn: asyncpg.Connection, talent_id: int) -> Optional[Talent]:
        query = """
        SELECT
            talent_id, first_name, last_name, headline, country, address_1, address_2, city,
            state_province_region, zip_postal_code, home_office, geo_location, school_district,
            mobile_phone, work_phone, home_phone, email, email_2, ssn, employment_type,
            linked_in_profile, facebook_profile, twitter_profile, instagram_profile,
            youtube_profile, tiktok_profile, pinterest_profile, skype_id, whatsapp_number,
            wechat_id, viber_id, signal_id, telegram_username, discord_username, github,
            personal_site, custom_fields, talent_status, applicant_tags, details_notes,
            industry_experience, applicant_source, certification, add_to_hotlist, is_active,
            is_deleted, online_applicant, created_date_time, show_contact_info,
            show_personal_info, show_social_media_info, created_by, updated_date_time, updated_by
        FROM "click-hr".talent
        WHERE talent_id = $1;
        """
        try:
            record = await conn.fetchrow(query, talent_id)
            if record:
                logger.debug(f"Retrieved talent with ID: {talent_id}")
                return Talent(**record)
            logger.info(f"Talent with ID {talent_id} not found.")
            return None
        except Exception as e:
            logger.exception(f"Error retrieving talent by ID {talent_id}: {e}", exc_info=True)
            raise

    async def get_talent_by_email(self, conn: asyncpg.Connection, email: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves a single talent by their email, including login_password.
        Used internally for authentication.
        """
        # Note: Your DDL does not have a separate login_password for talent.
        # It's assumed the 'login_password' column exists in talent table based on login flow.
        query = """
        SELECT
            talent_id, first_name, last_name, email, login_password, is_active, talent_status
        FROM "click-hr".talent
        WHERE email = $1;
        """
        try:
            record = await conn.fetchrow(query, email)
            if record:
                logger.debug(f"Retrieved talent by email: {email}")
                return dict(record)
            logger.info(f"Talent with email {email} not found.")
            return None
        except Exception as e:
            logger.exception(f"Error retrieving talent by email {email}: {e}", exc_info=True)
            raise

    async def get_all_talent(
        self,
        conn: asyncpg.Connection,
        limit: int = 100,
        offset: int = 0
    ) -> List[Talent]:
        query = """
        SELECT
            talent_id, first_name, last_name, headline, country, address_1, address_2, city,
            state_province_region, zip_postal_code, home_office, geo_location, school_district,
            mobile_phone, work_phone, home_phone, email, email_2, ssn, employment_type,
            linked_in_profile, facebook_profile, twitter_profile, instagram_profile,
            youtube_profile, tiktok_profile, pinterest_profile, skype_id, whatsapp_number,
            wechat_id, viber_id, signal_id, telegram_username, discord_username, github,
            personal_site, custom_fields, talent_status, applicant_tags, details_notes,
            industry_experience, applicant_source, certification, add_to_hotlist, is_active,
            is_deleted, online_applicant, created_date_time, show_contact_info,
            show_personal_info, show_social_media_info, created_by, updated_date_time, updated_by
        FROM "click-hr".talent
        LIMIT $1 OFFSET $2;
        """
        try:
            records = await conn.fetch(query, limit, offset)
            logger.debug(f"Retrieved {len(records)} talent (limit={limit}, offset={offset}).")
            return [Talent(**record) for record in records]
        except Exception as e:
            logger.exception(f"Error retrieving all talent: {e}", exc_info=True)
            raise

    async def update_talent(
        self,
        conn: asyncpg.Connection,
        talent_id: int,
        talent_data: TalentUpdate,
        updated_by_user: str
    ) -> Optional[Talent]:
        update_fields = []
        update_values = []
        counter = 1

        data_to_update = talent_data.model_dump(exclude_unset=True, exclude_none=True)

        # Handle password separately if provided
        new_password = data_to_update.pop("login_password", None)
        if new_password:
            hashed_password = self.get_password_hash(new_password)
            update_fields.append(f"login_password = ${counter}")
            update_values.append(hashed_password)
            counter += 1

        # Handle custom_fields (JSON string)
        if "custom_fields" in data_to_update:
            custom_fields_value = data_to_update.pop("custom_fields")
            update_fields.append(f"custom_fields = ${counter}")
            update_values.append(custom_fields_value) # It's already a string from Pydantic
            counter += 1
        
        # Handle industry_experience (string)
        if "industry_experience" in data_to_update:
            industry_experience_value = data_to_update.pop("industry_experience")
            update_fields.append(f"industry_experience = ${counter}")
            update_values.append(industry_experience_value)
            counter += 1

        for field, value in data_to_update.items():
            if field in ["created_date_time", "created_by", "talent_id"]:
                continue
            update_fields.append(f"{field} = ${counter}")
            update_values.append(value)
            counter += 1

        update_fields.append(f"updated_by = ${counter}")
        update_values.append(updated_by_user)
        counter += 1

        if not update_fields:
            logger.info(f"No fields provided for update for talent ID: {talent_id}")
            return await self.get_talent_by_id(conn, talent_id)

        set_clause = ", ".join(update_fields)
        query = f"""
        UPDATE "click-hr".talent
        SET {set_clause}
        WHERE talent_id = ${counter}
        RETURNING
            talent_id, first_name, last_name, headline, country, address_1, address_2, city,
            state_province_region, zip_postal_code, home_office, geo_location, school_district,
            mobile_phone, work_phone, home_phone, email, email_2, ssn, employment_type,
            linked_in_profile, facebook_profile, twitter_profile, instagram_profile,
            youtube_profile, tiktok_profile, pinterest_profile, skype_id, whatsapp_number,
            wechat_id, viber_id, signal_id, telegram_username, discord_username, github,
            personal_site, custom_fields, talent_status, applicant_tags, details_notes,
            industry_experience, applicant_source, certification, add_to_hotlist, is_active,
            is_deleted, online_applicant, created_date_time, show_contact_info,
            show_personal_info, show_social_media_info, created_by, updated_date_time, updated_by;
        """
        update_values.append(talent_id)

        try:
            record = await conn.fetchrow(query, *update_values)
            if record:
                logger.info(f"Updated talent with ID: {talent_id}")
                return Talent(**record)
            logger.info(f"Talent with ID {talent_id} not found for update.")
            return None
        except asyncpg.exceptions.UniqueViolationError:
            logger.warning(f"Attempted to update talent {talent_id} with duplicate email.")
            raise ValueError(f"Another talent with this email already exists.")
        except Exception as e:
            logger.exception(f"Error updating talent {talent_id}: {e}", exc_info=True)
            raise

    async def delete_talent(self, conn: asyncpg.Connection, talent_id: int) -> bool:
        query = """
        DELETE FROM "click-hr".talent
        WHERE talent_id = $1
        RETURNING talent_id;
        """
        try:
            result = await conn.fetchval(query, talent_id)
            if result:
                logger.info(f"Deleted talent with ID: {talent_id}")
                return True
            logger.info(f"Talent with ID {talent_id} not found for deletion.")
            return False
        except Exception as e:
            logger.exception(f"Error deleting talent {talent_id}: {e}", exc_info=True)
            raise

    async def update_last_login(self, conn: asyncpg.Connection, talent_id: int, ip_address: Optional[str]) -> Optional[datetime]:
        """
        Updates the last_login_at timestamp for a talent.
        """
        query = """
        UPDATE "click-hr".talent
        SET last_login_at = CURRENT_TIMESTAMP
        WHERE talent_id = $1
        RETURNING last_login_at;
        """
        try:
            updated_timestamp = await conn.fetchval(query, talent_id)
            if updated_timestamp:
                logger.debug(f"Updated last_login_at for talent ID {talent_id}")
            return updated_timestamp
        except Exception as e:
            logger.error(f"Error updating last_login_at for talent ID {talent_id}: {e}", exc_info=True)
            return None


    async def create_email_verification_entry(
        self,
        conn: asyncpg.Connection,
        *,
        talent_id: int,
        token: uuid.UUID,
        expires_at: datetime,
        terms_version: Optional[str],
        accepted_terms_at: datetime,
        created_by_user: str,
    ) -> None:
        """Persist a new email verification token for a talent user."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS "click-hr".talent_email_verifications (
            token UUID PRIMARY KEY,
            talent_id INTEGER NOT NULL REFERENCES "click-hr".talent(talent_id) ON DELETE CASCADE,
            expires_at TIMESTAMPTZ NOT NULL,
            consumed_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            terms_version TEXT,
            terms_accepted_at TIMESTAMPTZ,
            created_by TEXT
        );
        """
        await conn.execute(create_table_sql)

        insert_sql = """
        INSERT INTO "click-hr".talent_email_verifications (
            token, talent_id, expires_at, terms_version, terms_accepted_at, created_by
        ) VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (token) DO NOTHING;
        """
        await conn.execute(
            insert_sql,
            token,
            talent_id,
            expires_at,
            terms_version,
            accepted_terms_at,
            created_by_user,
        )

    async def consume_email_verification_token(
        self,
        conn: asyncpg.Connection,
        token: str,
    ) -> Optional[int]:
        """Mark a verification token as used and return the associated talent ID."""
        query = """
        UPDATE "click-hr".talent_email_verifications
        SET consumed_at = CURRENT_TIMESTAMP
        WHERE token = $1::uuid
          AND consumed_at IS NULL
          AND expires_at > CURRENT_TIMESTAMP
        RETURNING talent_id;
        """
        try:
            talent_id = await conn.fetchval(query, token)
            if talent_id is None:
                logger.info("Email verification token is invalid, expired, or already used.")
            return talent_id
        except asyncpg.exceptions.UndefinedTableError:
            logger.error("Email verification table not found when consuming token.")
            return None
        except Exception as exc:
            logger.exception("Error consuming email verification token: %s", exc)
            raise

    async def mark_talent_as_verified(
        self,
        conn: asyncpg.Connection,
        talent_id: int,
        updated_by_user: str,
    ) -> Optional[Dict[str, Any]]:
        """Activate a talent user once their email has been verified."""
        query = """
        UPDATE "click-hr".talent
        SET is_active = TRUE,
            talent_status = CASE
                WHEN talent_status IS NULL OR talent_status = 'Pending Verification' THEN 'Active'
                ELSE talent_status
            END,
            updated_date_time = CURRENT_TIMESTAMP,
            updated_by = $1
        WHERE talent_id = $2
        RETURNING talent_id, email, first_name, last_name;
        """
        record = await conn.fetchrow(query, updated_by_user, talent_id)
        if record:
            logger.info("Marked talent ID %s as email-verified.", talent_id)
            return dict(record)
        logger.warning("Attempted to mark missing talent ID %s as verified.", talent_id)
        return None

talent_crud = TalentCRUD()


