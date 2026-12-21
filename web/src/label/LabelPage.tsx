import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";

import { es } from "../i18n/es";
import {
  markEnd,
  markStart,
  PARAPHRASE_LEVELS,
  QUESTION_TYPES,
  SPLITS,
  toJsonl,
  videoSlug,
  type LabelItem,
  type ParaphraseLevel,
  type QuestionType,
  type Split,
  type SpanDraft,
} from "./exportJsonl";

// Labeling tool (docs/evaluation-plan.md, 3.5): the annotator watches the video, never the index,
// so this page makes no network request; the video stays in the browser as an object URL.

interface Fields {
  id: string;
  corpus: string;
  split: Split;
  type: QuestionType;
  paraphrase_level: ParaphraseLevel;
  question: string;
  slide: string;
  reference_answer: string;
  notes: string;
}

const NEW_FIELDS: Fields = {
  id: "",
  corpus: "public",
  split: "dev",
  type: "factual",
  paraphrase_level: "parafrasis",
  question: "",
  slide: "",
  reference_answer: "",
  notes: "",
};
const NO_SPANS: SpanDraft = { spans: [], open: null };

export function LabelPage() {
  const player = useRef<HTMLVideoElement>(null);
  const [video, setVideo] = useState<{ url: string; slug: string | null } | null>(null);
  const [draft, setDraft] = useState<SpanDraft>(NO_SPANS);
  const [fields, setFields] = useState<Fields>(NEW_FIELDS);
  const [items, setItems] = useState<LabelItem[]>([]);
  useMarkKeys(player, setDraft);
  useEffect(() => () => {
    if (video !== null) URL.revokeObjectURL(video.url);
  }, [video]);

  function add(slug: string) {
    setItems([...items, toItem(fields, slug, draft)]);
    setFields({ ...fields, id: "", question: "", slide: "", reference_answer: "", notes: "" });
    setDraft(NO_SPANS);
  }

  const slug = video?.slug ?? null;
  const id = fields.id.trim();
  const ready = slug !== null && id !== "" && !items.some((item) => item.id === id) && fields.question.trim() !== "";
  return (
    <main>
      <h1>{es.label.title}</h1>
      <p>{es.label.privacy}</p>
      <VideoPicker player={player} url={video?.url ?? null} badName={video !== null && slug === null} onPick={(picked) => {
        setVideo(picked);
        setDraft(NO_SPANS);
      }} />
      <SpanList draft={draft} onRemove={(index) => {
        setDraft({ ...draft, spans: draft.spans.filter((_, i) => i !== index) });
      }} />
      <QuestionForm fields={fields} onChange={setFields} />
      <button type="button" disabled={!ready} onClick={() => {
        if (ready) add(slug);
      }}>
        {es.label.add}
      </button>
      <ItemList items={items} onRemove={(id) => {
        setItems(items.filter((item) => item.id !== id));
      }} />
    </main>
  );
}

function useMarkKeys(player: RefObject<HTMLVideoElement | null>, setDraft: (update: (d: SpanDraft) => SpanDraft) => void) {
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target;
      const typing = target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
      const element = player.current;
      if (typing || element === null || event.ctrlKey || event.metaKey || event.altKey) return;
      // Read the time now: React may run the updater later, after the player has moved on.
      const seconds = element.currentTime;
      const key = event.key.toLowerCase();
      if (key === "i") setDraft((d) => markStart(d, seconds));
      if (key === "f") setDraft((d) => markEnd(d, seconds));
    }
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
    };
  }, [player, setDraft]);
}

function toItem(fields: Fields, slug: string, draft: SpanDraft): LabelItem {
  const slide = fields.slide.trim();
  return {
    id: fields.id.trim(),
    corpus: fields.corpus.trim(),
    split: fields.split,
    type: fields.type,
    paraphrase_level: fields.paraphrase_level,
    question: fields.question.trim(),
    video: slug,
    gold_spans: draft.spans,
    gold_slide_idx: slide === "" ? null : Number(slide),
    reference_answer: fields.reference_answer.trim(),
    labeled_on: new Date().toISOString().slice(0, 10),
    notes: fields.notes.trim(),
  };
}

interface VideoPickerProps {
  player: RefObject<HTMLVideoElement | null>;
  url: string | null;
  badName: boolean;
  onPick: (video: { url: string; slug: string | null }) => void;
}

function VideoPicker({ player, url, badName, onPick }: VideoPickerProps) {
  return (
    <section>
      <label>
        {es.label.file}
        <input type="file" accept="video/*" onChange={(event) => {
          const file = event.target.files?.[0];
          if (file !== undefined) onPick({ url: URL.createObjectURL(file), slug: videoSlug(file.name) });
        }} />
      </label>
      {badName && <p role="alert">{es.label.badName}</p>}
      {url !== null && <video ref={player} src={url} controls style={{ width: "100%", maxWidth: 960 }} />}
      <p>{es.label.keys}</p>
    </section>
  );
}

function SpanList({ draft, onRemove }: { draft: SpanDraft; onRemove: (index: number) => void }) {
  return (
    <section aria-labelledby="spans-heading">
      <h2 id="spans-heading">{es.label.spans}</h2>
      <p role="status">{draft.open !== null && es.label.openSpan(draft.open.toFixed(1))}</p>
      {draft.spans.length === 0 && <p>{es.label.noSpans}</p>}
      <ol>
        {draft.spans.map(([start, end], index) => (
          <li key={`${String(start)}-${String(end)}`}>
            {es.label.span(start.toFixed(1), end.toFixed(1))}{" "}
            <button type="button" onClick={() => {
              onRemove(index);
            }}>
              {es.label.removeSpan}
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}

function QuestionForm({ fields, onChange }: { fields: Fields; onChange: (fields: Fields) => void }) {
  const text = (name: "id" | "corpus" | "question" | "slide" | "reference_answer" | "notes") => (value: string) => {
    onChange({ ...fields, [name]: value });
  };
  return (
    <section>
      <TextField label={es.label.id} value={fields.id} onChange={text("id")} />
      <TextField label={es.label.corpus} value={fields.corpus} onChange={text("corpus")} />
      <Choice label={es.label.split} value={fields.split} options={SPLITS} names={es.label.splits} onChange={(split) => {
        onChange({ ...fields, split });
      }} />
      <Choice label={es.label.type} value={fields.type} options={QUESTION_TYPES} names={es.label.types} onChange={(type) => {
        onChange({ ...fields, type });
      }} />
      <Choice label={es.label.paraphrase} value={fields.paraphrase_level} options={PARAPHRASE_LEVELS} names={es.label.paraphraseLevels} onChange={(level) => {
        onChange({ ...fields, paraphrase_level: level });
      }} />
      <TextField label={es.label.question} value={fields.question} onChange={text("question")} long />
      <TextField label={es.label.slide} value={fields.slide} onChange={text("slide")} numeric />
      <TextField label={es.label.reference} value={fields.reference_answer} onChange={text("reference_answer")} long />
      <TextField label={es.label.notes} value={fields.notes} onChange={text("notes")} long />
    </section>
  );
}

interface TextFieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  long?: boolean;
  numeric?: boolean;
}

function TextField({ label, value, onChange, long = false, numeric = false }: TextFieldProps) {
  const update = (event: { target: { value: string } }) => {
    onChange(event.target.value);
  };
  const kind = numeric ? "number" : "text";
  return (
    <Field label={label}>
      {long ? <textarea value={value} onChange={update} /> : <input type={kind} min={0} step={1} value={value} onChange={update} />}
    </Field>
  );
}

interface ChoiceProps<T extends string> {
  label: string;
  value: T;
  options: readonly T[];
  names: Record<T, string>;
  onChange: (value: T) => void;
}

function Choice<T extends string>({ label, value, options, names, onChange }: ChoiceProps<T>) {
  return (
    <Field label={label}>
      <select value={value} onChange={(event) => {
        const picked = options.find((option) => option === event.target.value);
        if (picked !== undefined) onChange(picked);
      }}>
        {options.map((option) => (
          <option key={option} value={option}>
            {names[option]}
          </option>
        ))}
      </select>
    </Field>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <p>
      <label>
        {label}
        <br />
        {children}
      </label>
    </p>
  );
}

function ItemList({ items, onRemove }: { items: LabelItem[]; onRemove: (id: string) => void }) {
  return (
    <section aria-labelledby="items-heading">
      <h2 id="items-heading">{es.label.questions(items.length)}</h2>
      <ol>
        {items.map((item) => (
          <li key={item.id}>
            {es.label.item(item.id, item.question)}{" "}
            <button type="button" onClick={() => {
              onRemove(item.id);
            }}>
              {es.label.remove}
            </button>
          </li>
        ))}
      </ol>
      <button type="button" disabled={items.length === 0} onClick={() => {
        download(toJsonl(items));
      }}>
        {es.label.export}
      </button>
    </section>
  );
}

// A blob URL keeps the export in the browser: nothing leaves the machine.
function download(text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "application/x-ndjson" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "golden.jsonl";
  link.click();
  // Revoked on the next turn, once the browser has started the download.
  setTimeout(() => {
    URL.revokeObjectURL(url);
  }, 0);
}
