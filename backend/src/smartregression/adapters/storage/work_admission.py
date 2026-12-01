"""One shared admission view; a live AI child borrows its architecture parent's slot."""


def active_work(tx, *, parent=None):
    return (
        tx.execute(
            "SELECT owner_id FROM smartregression.web_runs WHERE status IN ('queued','running') "
            "UNION ALL SELECT owner_id FROM smartregression.web_repository_jobs "
            "WHERE status IN ('queued','reading','parsing','summarizing') "
            "UNION ALL SELECT owner_id FROM smartregression.web_ai_requests "
            "WHERE status IN ('queued','running') "
            "UNION ALL SELECT j.owner_id FROM smartregression.web_architecture_jobs j "
            "WHERE j.status IN ('queued','running') "
            "AND COALESCE(j.lease_until,j.updated_at+interval '180 seconds')>now() "
            "AND (CAST(:parent AS uuid) IS NULL OR j.id<>CAST(:parent AS uuid)) "
            "AND NOT EXISTS (SELECT 1 FROM smartregression.web_architecture_job_steps s "
            "JOIN smartregression.web_ai_requests a ON a.id=s.ai_request_id "
            "WHERE s.job_id=j.id AND a.status IN ('queued','running'))",
            parent=parent,
        )
        .scalars()
        .all()
    )
