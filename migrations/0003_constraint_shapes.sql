-- 0003_constraint_shapes.sql: the two range CHECKs the #1/#2 review found weaker than the
-- constructors (issue #11 item 9; ADR "Review follow-up of #1 and #2 (2026-09-13)").
-- Same rules as 0001: no transaction control here; applied files are immutable, so the
-- constraints are replaced here instead of edited in 0001_core.sql.
--
-- The schema owns NULL-ness, vocabularies, ordering and ranges; non-empty text, the
-- decimal-v1 quantum and the hash texts stay with the constructors in
-- src/swing/calculation/contracts.py.

-- A NULL close made `close_at > open_at` NULL and `FALSE OR NULL` passed the old CHECK.
ALTER TABLE market_session DROP CONSTRAINT market_session_shape;
ALTER TABLE market_session ADD CONSTRAINT market_session_shape CHECK (
    (session_kind = 'holiday' AND open_at IS NULL AND close_at IS NULL)
    OR (
        session_kind <> 'holiday'
        AND open_at IS NOT NULL
        AND close_at IS NOT NULL
        AND close_at > open_at
    )
);

-- The old CHECK covered the volume and low <= high only; open and close stay in [low, high].
ALTER TABLE bar_revision DROP CONSTRAINT bar_revision_range;
ALTER TABLE bar_revision ADD CONSTRAINT bar_revision_range CHECK (
    volume >= 0
    AND low <= high
    AND open BETWEEN low AND high
    AND close BETWEEN low AND high
);
