-- Issue #13: stage 6 reads a session's data as of its completeness instant (the calendar close
-- plus the 60 s completion wait), so INVALID interval_missing, which exists only from that
-- instant on, is final like the other terminal outcomes. This replaces the 0005 finality CHECK;
-- existing rows are validated against it, so a stored open interval_missing row stops this
-- migration. A NULL reason cannot satisfy a final branch.
ALTER TABLE reclaim_evaluation
    DROP CONSTRAINT reclaim_evaluation_finality,
    ADD CONSTRAINT reclaim_evaluation_finality CHECK (
        is_final = (
            state = 'reclaimed'
            OR (
                state = 'invalid'
                AND reason_code IS NOT NULL
                AND reason_code IN (
                    'base_broken', 'split_pending', 'split_unresolved', 'interval_missing'
                )
            )
            OR (state = 'expired' AND reason_code IS NOT NULL AND reason_code = 'session_ended')
        )
    );
