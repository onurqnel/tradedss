-- 0004_closed_bar_readiness.sql: the ordering rule decided with #4 and added to
-- make_bar_revision by issue #11 (a closed revision is ready no earlier than its interval
-- ends), mirrored in the schema so a row written past the constructor cannot be a "closed"
-- bar usable before its close. Same rules as 0001: no transaction control here.
ALTER TABLE bar_revision ADD CONSTRAINT bar_revision_closed_readiness CHECK (
    NOT is_closed OR ready_at >= interval_end
);
