"""Municipal events and publication revisions."""

from alembic import op

revision = "7e62b8a41f0d"
down_revision = "d31bf590ac24"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE events (
            id UUID NOT NULL,
            slug VARCHAR(120) NOT NULL,
            status VARCHAR(20) DEFAULT 'draft' NOT NULL,
            revision INTEGER DEFAULT '1' NOT NULL,
            published_version INTEGER,
            created_by_id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            CONSTRAINT pk_events PRIMARY KEY (id),
            CONSTRAINT ck_events_status CHECK (status IN (
                'draft','submitted','under_review','returned','rejected','approved','unpublished','cancelled'
            )),
            CONSTRAINT ck_events_revision CHECK (revision > 0),
            CONSTRAINT ck_events_slug CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
            CONSTRAINT uq_events_slug UNIQUE (slug),
            CONSTRAINT fk_events_created_by_id_users FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE RESTRICT
        )
    """)
    op.execute("CREATE INDEX ix_events_status ON events (status)")
    op.execute("""
        CREATE TABLE event_revisions (
            id UUID NOT NULL,
            event_id UUID NOT NULL,
            number INTEGER NOT NULL,
            parent_event_id UUID,
            category VARCHAR(30) NOT NULL,
            start_at TIMESTAMP WITH TIME ZONE NOT NULL,
            end_at TIMESTAMP WITH TIME ZONE NOT NULL,
            timezone VARCHAR(80) NOT NULL,
            venue VARCHAR(200) NOT NULL,
            place_id UUID,
            latitude DOUBLE PRECISION NOT NULL,
            longitude DOUBLE PRECISION NOT NULL,
            organizer VARCHAR(200) NOT NULL,
            contact VARCHAR(254),
            accessibility VARCHAR(12) NOT NULL,
            free BOOLEAN NOT NULL,
            price NUMERIC(8, 2),
            verification_source VARCHAR(500) NOT NULL,
            attendance VARCHAR(10) NOT NULL,
            visit_minutes INTEGER,
            windows JSONB NOT NULL,
            contributors JSONB NOT NULL,
            is_demo BOOLEAN DEFAULT 'false' NOT NULL,
            approved_by_id UUID,
            approved_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            CONSTRAINT pk_event_revisions PRIMARY KEY (id),
            CONSTRAINT uq_event_revisions_event_id_number UNIQUE (event_id, number),
            CONSTRAINT ck_event_revisions_different_parent CHECK (parent_event_id <> event_id),
            CONSTRAINT ck_event_revisions_time_order CHECK (end_at > start_at),
            CONSTRAINT ck_event_revisions_coordinates
                CHECK (latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180),
            CONSTRAINT ck_event_revisions_price CHECK (price IS NULL OR (price >= 0 AND NOT free)),
            CONSTRAINT ck_event_revisions_attendance
                CHECK (attendance IN ('fixed','flexible') AND (attendance <> 'flexible' OR visit_minutes IS NOT NULL)),
            CONSTRAINT fk_event_revisions_event_id_events
                FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE RESTRICT,
            CONSTRAINT fk_event_revisions_parent_event_id_events
                FOREIGN KEY(parent_event_id) REFERENCES events (id) ON DELETE RESTRICT,
            CONSTRAINT fk_event_revisions_place_id_places
                FOREIGN KEY(place_id) REFERENCES places (id) ON DELETE RESTRICT,
            CONSTRAINT fk_event_revisions_approved_by_id_users
                FOREIGN KEY(approved_by_id) REFERENCES users (id) ON DELETE RESTRICT
        )
    """)
    op.execute("CREATE INDEX ix_event_revisions_discovery ON event_revisions (category, start_at, end_at)")
    op.execute("""
        CREATE TABLE event_translations (
            revision_id UUID NOT NULL,
            locale VARCHAR(2) NOT NULL,
            title VARCHAR(200) NOT NULL,
            summary VARCHAR(300) NOT NULL,
            description TEXT NOT NULL,
            accessibility_notes TEXT,
            CONSTRAINT pk_event_translations PRIMARY KEY (revision_id, locale),
            CONSTRAINT ck_event_translations_locale CHECK (locale IN ('sq','en')),
            CONSTRAINT fk_event_translations_revision_id_event_revisions
                FOREIGN KEY(revision_id) REFERENCES event_revisions (id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE event_photos (
            id UUID NOT NULL,
            revision_id UUID NOT NULL,
            storage_id UUID NOT NULL,
            credit VARCHAR(200) NOT NULL,
            rights_confirmed BOOLEAN NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            CONSTRAINT pk_event_photos PRIMARY KEY (id),
            CONSTRAINT fk_event_photos_revision_id_event_revisions
                FOREIGN KEY(revision_id) REFERENCES event_revisions (id) ON DELETE RESTRICT
        )
    """)
    op.execute("CREATE INDEX ix_event_photos_revision_id ON event_photos (revision_id)")
    op.execute("""
        ALTER TABLE events ADD CONSTRAINT fk_events_id_event_revisions
            FOREIGN KEY(id, published_version) REFERENCES event_revisions (event_id, number)
    """)

    op.execute("""
        CREATE TABLE event_decisions (
            id UUID NOT NULL,
            event_id UUID NOT NULL,
            version_id UUID NOT NULL,
            officer_id UUID NOT NULL,
            action VARCHAR(20) NOT NULL,
            status VARCHAR(20) NOT NULL,
            note TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            CONSTRAINT pk_event_decisions PRIMARY KEY (id),
            CONSTRAINT fk_event_decisions_event_id_events
                FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE RESTRICT,
            CONSTRAINT fk_event_decisions_version_id_event_revisions
                FOREIGN KEY(version_id) REFERENCES event_revisions (id) ON DELETE RESTRICT,
            CONSTRAINT fk_event_decisions_officer_id_users
                FOREIGN KEY(officer_id) REFERENCES users (id) ON DELETE RESTRICT
        )
    """)
    op.execute("CREATE INDEX ix_event_decisions_event_id ON event_decisions (event_id)")
    op.execute("""
        CREATE TRIGGER event_decisions_immutable
            BEFORE UPDATE OR DELETE ON event_decisions FOR EACH ROW
            EXECUTE FUNCTION protect_business_submission_version()
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE events IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM events) THEN
                RAISE EXCEPTION 'Cannot downgrade while event data exists';
            END IF;
        END $$
    """)
    op.drop_constraint("fk_events_id_event_revisions", "events", type_="foreignkey")
    op.drop_table("event_decisions")
    op.drop_table("event_photos")
    op.drop_table("event_translations")
    op.drop_table("event_revisions")
    op.drop_table("events")
