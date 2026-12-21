// Golden-set lines as docs/evaluation-plan.md, section 3.4, defines them; `clipcite-eval
// validate` is the full check of what this module writes.

export const QUESTION_TYPES = ["factual", "donde", "visual", "prerrequisito", "sin_respuesta"] as const;
export const PARAPHRASE_LEVELS = ["literal", "parafrasis"] as const;
export const SPLITS = ["dev", "test"] as const;

export type QuestionType = (typeof QUESTION_TYPES)[number];
export type ParaphraseLevel = (typeof PARAPHRASE_LEVELS)[number];
export type Split = (typeof SPLITS)[number];
export type Span = readonly [number, number];

export interface LabelItem {
  id: string;
  corpus: string;
  split: Split;
  type: QuestionType;
  paraphrase_level: ParaphraseLevel;
  question: string;
  video: string;
  gold_spans: Span[];
  gold_slide_idx: number | null;
  reference_answer: string;
  labeled_on: string;
  notes: string;
}

// Spans being marked on the player: the closed ones and the start of an open one.
export interface SpanDraft {
  spans: Span[];
  open: number | null;
}

const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

export function toJsonl(items: readonly LabelItem[]): string {
  return items.map((item) => JSON.stringify(ordered(item)) + "\n").join("");
}

// Starting again before closing a span moves the start.
export function markStart(draft: SpanDraft, seconds: number): SpanDraft {
  return { spans: draft.spans, open: tenths(seconds) };
}

// Closes the open span; without one, or with an end not after its start, nothing changes.
export function markEnd(draft: SpanDraft, seconds: number): SpanDraft {
  const end = tenths(seconds);
  if (draft.open === null || end <= draft.open) {
    return draft;
  }
  return { spans: [...draft.spans, [draft.open, end]], open: null };
}

// The video slug is the file name without its extension, as for `clipcite ingest`.
export function videoSlug(fileName: string): string | null {
  const dot = fileName.lastIndexOf(".");
  const stem = dot > 0 ? fileName.slice(0, dot) : fileName;
  return SLUG.test(stem) ? stem : null;
}

// Field order of the plan, whatever order the object was built in.
function ordered(item: LabelItem): LabelItem {
  return {
    id: item.id,
    corpus: item.corpus,
    split: item.split,
    type: item.type,
    paraphrase_level: item.paraphrase_level,
    question: item.question,
    video: item.video,
    gold_spans: item.gold_spans,
    gold_slide_idx: item.gold_slide_idx,
    reference_answer: item.reference_answer,
    labeled_on: item.labeled_on,
    notes: item.notes,
  };
}

function tenths(seconds: number): number {
  return Math.round(seconds * 10) / 10;
}
