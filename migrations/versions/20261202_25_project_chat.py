"""Project conversations v2 with snapshot references and revocable consent."""

from alembic import op

revision = "20261202_25"
down_revision = "20261201_24"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE TABLE smartregression.web_chat_contexts (\n\tid UU"
        "ID NOT NULL, \n\towner_id UUID NOT NULL, \n\tproject_id UUI"
        "D NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAU"
        "LT now() NOT NULL, \n\tcommit TEXT NOT NULL, \n\tcontext_ha"
        "sh TEXT NOT NULL, \n\tmanifest JSONB NOT NULL, \n\tPRIMARY "
        "KEY (id), \n\tFOREIGN KEY(owner_id, project_id) REFERENCE"
        "S smartregression.web_projects (owner_id, id) ON DELETE"
        " RESTRICT ON UPDATE RESTRICT, \n\tUNIQUE (owner_id, proje"
        "ct_id, id), \n\tUNIQUE (owner_id, project_id, commit, con"
        "text_hash)\n)"
    )
    op.execute(
        "CREATE TABLE smartregression.web_chat_threads (\n\tid UUI"
        "D NOT NULL, \n\towner_id UUID NOT NULL, \n\tproject_id UUID"
        " NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAUL"
        "T now() NOT NULL, \n\tcommit TEXT NOT NULL, \n\tcontext_has"
        "h TEXT NOT NULL, \n\ttitle TEXT NOT NULL, \n\tidempotency_k"
        "ey TEXT NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(own"
        "er_id, project_id) REFERENCES smartregression.web_proje"
        "cts (owner_id, id) ON DELETE RESTRICT ON UPDATE RESTRIC"
        "T, \n\tUNIQUE (owner_id, project_id, id), \n\tUNIQUE (owner"
        "_id, project_id, idempotency_key)\n)"
    )
    op.execute(
        "CREATE TABLE smartregression.web_chat_consents (\n\tid UU"
        "ID NOT NULL, \n\towner_id UUID NOT NULL, \n\tproject_id UUI"
        "D NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAU"
        "LT now() NOT NULL, \n\tcommit TEXT NOT NULL, \n\tcontext_ha"
        "sh TEXT NOT NULL, \n\tallow_source BOOLEAN NOT NULL, \n\tre"
        "voked_at TIMESTAMP WITH TIME ZONE, \n\tPRIMARY KEY (id), "
        "\n\tFOREIGN KEY(owner_id, project_id) REFERENCES smartreg"
        "ression.web_projects (owner_id, id) ON DELETE RESTRICT "
        "ON UPDATE RESTRICT, \n\tUNIQUE (owner_id, project_id, id)"
        "\n)"
    )
    op.execute(
        "CREATE TABLE smartregression.web_chat_messages (\n\tid UU"
        "ID NOT NULL, \n\towner_id UUID NOT NULL, \n\tproject_id UUI"
        "D NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAU"
        "LT now() NOT NULL, \n\tthread_id UUID NOT NULL, \n\tconsent"
        "_id UUID NOT NULL, \n\tquestion TEXT NOT NULL, \n\tinput_di"
        "gest TEXT NOT NULL, \n\tidempotency_key TEXT NOT NULL, \n\t"
        "ai_id UUID NOT NULL, \n\tanswer JSONB, \n\tevidence JSONB N"
        "OT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(owner_id, pr"
        "oject_id) REFERENCES smartregression.web_projects (owne"
        "r_id, id) ON DELETE RESTRICT ON UPDATE RESTRICT, \n\tUNIQ"
        "UE (owner_id, project_id, id), \n\tFOREIGN KEY(owner_id, "
        "project_id, thread_id) REFERENCES smartregression.web_c"
        "hat_threads (owner_id, project_id, id) ON DELETE RESTRI"
        "CT ON UPDATE RESTRICT, \n\tFOREIGN KEY(owner_id, project_"
        "id, consent_id) REFERENCES smartregression.web_chat_con"
        "sents (owner_id, project_id, id) ON DELETE RESTRICT ON "
        "UPDATE RESTRICT, \n\tUNIQUE (owner_id, project_id, thread"
        "_id, idempotency_key), \n\tCHECK (length(question) BETWEE"
        "N 1 AND 2000), \n\tFOREIGN KEY(ai_id) REFERENCES smartreg"
        "ression.web_ai_requests (id) ON DELETE RESTRICT ON UPDA"
        "TE RESTRICT\n)"
    )

    op.execute("ALTER TABLE smartregression.web_ai_requests ADD COLUMN chat_context_id UUID")
    op.execute("""ALTER TABLE smartregression.web_ai_requests
        ADD CONSTRAINT fk_web_ai_chat_context FOREIGN KEY(owner_id,project_id,chat_context_id)
        REFERENCES smartregression.web_chat_contexts(owner_id,project_id,id)
        ON UPDATE RESTRICT ON DELETE RESTRICT""")
    op.execute(
        "DO $$ DECLARE constraint_name text; BEGIN\n        FOR c"
        "onstraint_name IN SELECT conname FROM pg_constraint\n   "
        "       WHERE conrelid='smartregression.web_ai_requests'"
        "::regclass AND contype='c'\n          AND pg_get_constra"
        "intdef(oid) LIKE '%snapshot_config%'\n        LOOP EXECU"
        "TE format('ALTER TABLE smartregression.web_ai_requests "
        "DROP CONSTRAINT %I', constraint_name); END LOOP;\n    EN"
        "D $$"
    )
    op.execute("""ALTER TABLE smartregression.web_ai_requests ADD CONSTRAINT ck_web_ai_context_kind
        CHECK ((chat_context_id IS NULL AND (
            (run_id IS NOT NULL AND action='commit' AND scope_key='run:'||run_id::text
             AND snapshot_commit IS NULL AND snapshot_config IS NULL)
            OR (run_id IS NULL AND action<>'commit' AND snapshot_commit IS NOT NULL
             AND snapshot_config IS NOT NULL AND context_hash IS NOT NULL)))
            OR (chat_context_id IS NOT NULL AND run_id IS NULL AND action='chat'
             AND scope_key LIKE 'chat-v2:%' AND snapshot_commit IS NULL
             AND snapshot_config IS NULL AND context_hash IS NOT NULL))""")

    op.execute("ALTER TABLE smartregression.web_chat_messages ADD COLUMN error_code TEXT")


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
