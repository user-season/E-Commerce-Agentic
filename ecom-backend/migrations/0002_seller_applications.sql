-- Forward-only PostgreSQL upgrade for legacy seller_application schemas.
-- Preserves IDs/application rows and backfills only missing business_type values.
DO $$
DECLARE
    has_applicant_id BOOLEAN;
    has_user_id BOOLEAN;
BEGIN
    SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'seller_applications' AND column_name = 'applicant_id') INTO has_applicant_id;
    SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'seller_applications' AND column_name = 'user_id') INTO has_user_id;

    IF NOT has_applicant_id AND has_user_id THEN
        ALTER TABLE seller_applications RENAME COLUMN user_id TO applicant_id;
        has_applicant_id := TRUE;
    END IF;
    IF has_applicant_id AND has_user_id THEN
        RAISE EXCEPTION 'seller_applications contains both applicant_id and user_id; reconcile their values before migration';
    END IF;
    IF NOT has_applicant_id THEN
        RAISE EXCEPTION 'seller_applications must contain applicant_id or legacy user_id';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'seller_applications' AND column_name = 'business_type') THEN
        ALTER TABLE seller_applications ADD COLUMN business_type VARCHAR(20);
    END IF;
END $$;

UPDATE seller_applications SET business_type = 'individual' WHERE business_type IS NULL;
ALTER TABLE seller_applications ALTER COLUMN business_type SET NOT NULL;
ALTER TABLE seller_applications ALTER COLUMN applicant_id SET NOT NULL;

ALTER TABLE seller_applications
    ADD COLUMN IF NOT EXISTS reviewed_by UUID,
    ADD COLUMN IF NOT EXISTS rejection_reason TEXT,
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;

DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'seller_applications'::regclass
          AND contype = 'f'
          AND conkey = ARRAY[(SELECT attnum FROM pg_attribute WHERE attrelid = 'seller_applications'::regclass AND attname = 'applicant_id')]::smallint[]
          AND confrelid = 'users'::regclass
    ) THEN
        ALTER TABLE seller_applications ADD CONSTRAINT fk_seller_applications_applicant_id_users
            FOREIGN KEY (applicant_id) REFERENCES users(id);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'seller_applications'::regclass AND conname = 'fk_seller_applications_reviewed_by_users') THEN
        ALTER TABLE seller_applications ADD CONSTRAINT fk_seller_applications_reviewed_by_users
            FOREIGN KEY (reviewed_by) REFERENCES users(id);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'seller_applications'::regclass AND conname = 'ck_seller_applications_status') THEN
        ALTER TABLE seller_applications ADD CONSTRAINT ck_seller_applications_status
            CHECK (status IN ('pending', 'approved', 'rejected')) NOT VALID;
        ALTER TABLE seller_applications VALIDATE CONSTRAINT ck_seller_applications_status;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'seller_applications'::regclass AND conname = 'ck_seller_applications_business_type') THEN
        ALTER TABLE seller_applications ADD CONSTRAINT ck_seller_applications_business_type
            CHECK (business_type IN ('individual', 'company')) NOT VALID;
        ALTER TABLE seller_applications VALIDATE CONSTRAINT ck_seller_applications_business_type;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_seller_applications_applicant_id ON seller_applications(applicant_id);
CREATE INDEX IF NOT EXISTS ix_seller_applications_reviewed_by ON seller_applications(reviewed_by);
