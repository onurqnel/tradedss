import { z } from "zod";

// The API's own listing (`swing.api.schemas`), validated strictly.
const acceptedEvening = z.strictObject({
  id: z.string(),
  status: z.literal("accepted"),
  run: z.strictObject({
    calculation_run_id: z.string(),
    snapshot_as_of: z.string(),
    as_of: z.string(),
  }),
  outcome: z.strictObject({ kind: z.string(), headline: z.string() }),
  stage_6: z.strictObject({ session_date: z.string().nullable() }).nullable(),
  candidate_count: z.number().int().nonnegative(),
});

const refusedEvening = z.strictObject({
  id: z.string(),
  status: z.literal("refused"),
  reason: z.string(),
});

export const eveningsSchema = z.strictObject({
  evenings: z.array(
    z.discriminatedUnion("status", [acceptedEvening, refusedEvening]),
  ),
  more: z.boolean(),
});

export const newestSchema = z.strictObject({ id: z.string().nullable() });

export const refusalSchema = z.strictObject({ detail: z.string() });

// The session a report's result records, which the report's route sends in a header; anything but
// a date is an unknown session, never a failed report.
export const sessionDateSchema = z.iso.date().nullable().catch(null);

// The parts of a set's report.json (report-v2 to report-v5, `swing.reporting.render`) the views
// show; other keys are left out. Every value stays the report's text.
const valueCell = z.object({
  name: z.string(),
  value: z.string(),
  unit: z.string(),
  label: z.string().optional(),
});

const stageCell = z.object({
  stage: z.string(),
  status: z.string(),
  reason_code: z.string().nullable(),
  reason_text: z.string().nullable(),
  values: z.array(valueCell),
  thresholds: z.array(valueCell),
  missing: z.array(z.string()),
  context: z.string().optional(),
});

const provenance = z.object({
  calculation_run_id: z.string(),
  run_manifest_hash: z.string(),
  setup_id: z.string(),
  setup_version: z.string(),
  setup_definition_hash: z.string(),
  dataset_id: z.string(),
  dataset_version: z.string(),
  dataset_manifest_hash: z.string(),
  code_revision: z.string(),
  code_revision_dirty: z.boolean(),
  dependency_lock_hash: z.string(),
  configuration_hash: z.string(),
  snapshot_as_of: z.string(),
  as_of: z.string(),
  raw_inputs: z.array(
    z.object({
      input_kind: z.string(),
      input_ref: z.string(),
      content_hash: z.string(),
    }),
  ),
  computed_by: z
    .object({ calculation_run_id: z.string(), code_revision: z.string() })
    .nullable(),
});

const candidate = z.object({
  rank: z.number().int(),
  instrument_id: z.string(),
  sector: z.string(),
  ranking: z.object({
    relative_return: z.string(),
    sector_relative_strength: z.string().nullable(),
    base_width: z.string().nullable(),
    median_dollar_volume: z.string(),
    missing: z.array(z.string()).optional(),
  }),
  context: z
    .object({
      label: z.string(),
      values: z.array(
        z.object({
          name: z.string(),
          value: z.string().nullable(),
          unit: z.string(),
          missing: z.array(z.string()),
          label: z.string().optional(),
        }),
      ),
    })
    .nullable()
    .optional(),
  setup: z.object({
    setup_instance_id: z.string(),
    pivot: z.string(),
    invalidation_boundary: z.string(),
    epsilon: z.string(),
    as_of: z.string(),
    expires_at: z.string(),
  }),
  stages: z.array(stageCell),
  provenance,
});

const instrument = z.object({
  instrument_id: z.string(),
  stages: z.array(stageCell),
  provenance,
});

const marketLeg = z.object({
  value: valueCell.nullable(),
  edge: z.string(),
  reference: valueCell.nullable(),
  missing: z.array(z.string()),
  // the engine's verdict of the leg; absent before report-v5
  status: z.string().nullable().optional(),
});

const event = z.object({
  event_kind: z.string(),
  label: z.string(),
  event_time: z.string(),
  interval_start: z.string(),
  interval_end: z.string(),
  close: z.string(),
  ready_at: z.string(),
  idempotency_key: z.string(),
  bar_source_hash: z.string(),
  closing_revision: z.object({ key: z.string(), content_hash: z.string() }),
  // how the database holds the event after an original run; null without one
  stored: z
    .object({
      signal_event_id: z.number().int(),
      recorded_by_run: z.string(),
      recorded_here: z.boolean(),
      triggering_bar_revision_id: z.number().int(),
      observed_bar_revision_id: z.number().int(),
      event_time: z.string(),
      trigger_moved: z.boolean(),
    })
    .nullable(),
  reference_levels: z
    .object({
      session_low_to_signal: z.string().nullable(),
      previous_session_low: z.string().nullable(),
      session_vwap_to_signal: z.string().nullable(),
      missing: z.array(z.string()),
      label: z.string(),
      vwap_label: z.string(),
    })
    .optional(),
});

const reclaimRow = z.object({
  rank: z.number().int(),
  instrument_id: z.string(),
  setup_instance_id: z.string(),
  state: z.string(),
  status: z.string(),
  reason_code: z.string().nullable(),
  reason_text: z.string().nullable(),
  missing: z.array(z.string()),
  intervals: z.object({
    expected: z.number().int(),
    available: z.number().int(),
  }),
  final: z.boolean(),
  finality: z.string(),
  bars: z.array(
    z.object({
      interval_start: z.string(),
      interval_end: z.string(),
      close: z.string(),
      state: z.string(),
    }),
  ),
  events: z.array(event),
});

// The gate funnel, report-v4 on: the steps in order and the context stages no step reads.
const gateFunnel = z.object({
  steps: z.array(
    z.object({
      step: z.string(),
      reached: z.number().int(),
      passed: z.number().int(),
      failed: z.number().int(),
      unknown: z.number().int(),
    }),
  ),
  context: z.array(z.string()),
});

export const reportSchema = z.object({
  report_version: z.enum(["report-v2", "report-v3", "report-v4", "report-v5"]),
  kind: z.string(),
  banner: z.array(z.string()),
  run: z.object({
    calculation_run_id: z.string(),
    snapshot_as_of: z.string(),
    as_of: z.string(),
    dataset: z.object({ dataset_id: z.string(), dataset_version: z.string() }),
    setup: z.object({ setup_id: z.string(), setup_version: z.string() }),
  }),
  outcome: z.object({
    kind: z.string(),
    headline: z.string(),
    notices: z.array(z.string()),
  }),
  market: z
    .object({
      statement: z.string().nullable(),
      index: marketLeg.nullable(),
      volatility: marketLeg.nullable(),
      reason_code: z.string().nullable(),
      reason_text: z.string().nullable(),
    })
    .nullable()
    .optional(),
  funnel: gateFunnel.nullable().optional(),
  stage_counts: z.record(
    z.string(),
    z.object({
      pass: z.number().int(),
      fail: z.number().int(),
      unknown: z.number().int(),
      context: z.string().optional(),
    }),
  ),
  candidates: z.array(candidate),
  instruments: z.array(instrument),
  stage_6: z
    .object({
      as_of: z.string(),
      session_date: z.string().nullable(),
      feed: z.string(),
      price_basis: z.string(),
      timeframe: z.string(),
      rows: z.array(reclaimRow),
    })
    .nullable(),
});

export type Evenings = z.infer<typeof eveningsSchema>;
export type EveningEntry = Evenings["evenings"][number];
export type Report = z.infer<typeof reportSchema>;
export type StageCell = z.infer<typeof stageCell>;
export type ValueCell = z.infer<typeof valueCell>;
export type Candidate = z.infer<typeof candidate>;
export type Instrument = z.infer<typeof instrument>;
export type ReclaimRow = z.infer<typeof reclaimRow>;
export type Provenance = z.infer<typeof provenance>;
export type MarketLeg = z.infer<typeof marketLeg>;
export type GateFunnel = z.infer<typeof gateFunnel>;
