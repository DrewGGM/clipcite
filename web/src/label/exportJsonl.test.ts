// @vitest-environment happy-dom
/// <reference types="node" />
import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { build } from "vite";
import { afterEach, expect, test, vi } from "vitest";

import { es } from "../i18n/es";
import { LabelPage } from "./LabelPage";
import { markEnd, markStart, toJsonl, videoSlug, type LabelItem, type SpanDraft } from "./exportJsonl";

const LABEL_DIR = dirname(fileURLToPath(import.meta.url));
const WEB_DIR = resolve(LABEL_DIR, "../..");
const REPO = resolve(WEB_DIR, "..");
const FIELD_ORDER = [
  "id", "corpus", "split", "type", "paraphrase_level", "question", "video",
  "gold_spans", "gold_slide_idx", "reference_answer", "labeled_on", "notes",
];

// The route as a string literal of the minified bundle, in any quotes.
const LABEL_PATH = /["'`]\/label["'`]/;

const temporary: string[] = [];
const unmount: (() => void)[] = [];
afterEach(() => {
  for (const dir of temporary.splice(0)) rmSync(dir, { recursive: true, force: true });
  for (const done of unmount.splice(0)) act(done);
  vi.restoreAllMocks();
  delete process.env.VITE_ENABLE_LABEL;
});

function scratch(): string {
  const dir = mkdtempSync(join(tmpdir(), "clipcite-label-"));
  temporary.push(dir);
  return dir;
}

function item(overrides: Partial<LabelItem> = {}): LabelItem {
  return {
    notes: "",
    labeled_on: "2026-12-20",
    reference_answer: "Cada fila de la tabla.",
    gold_slide_idx: 1,
    gold_spans: [[30.5, 58]],
    video: "clase-01",
    question: "¿Qué identifica la clave primaria?",
    paraphrase_level: "literal",
    type: "factual",
    split: "dev",
    corpus: "mini",
    id: "mini-001",
    ...overrides,
  };
}

test("writes one JSON line per question, in the field order of the plan", () => {
  const items = [item(), item({ id: "mini-002", gold_spans: [[10, 25], [40, 55.5]] })];
  const lines = toJsonl(items).split("\n");
  expect(lines).toHaveLength(3);
  expect(lines[2]).toBe("");
  for (const [index, line] of lines.slice(0, 2).entries()) {
    const row = JSON.parse(line) as Record<string, unknown>;
    expect(Object.keys(row)).toEqual(FIELD_ORDER);
    expect(row).toEqual(items[index]);
  }
  expect(toJsonl([])).toBe("");
});

test("marks several spans from start and end keys, to a tenth of a second", () => {
  let draft: SpanDraft = { spans: [], open: null };
  draft = markEnd(draft, 5);
  expect(draft).toEqual({ spans: [], open: null });
  draft = markStart(markStart(draft, 12.34), 20.06);
  expect(draft.open).toBe(20.1);
  draft = markEnd(draft, 20.1);
  expect(draft).toEqual({ spans: [], open: 20.1 });
  draft = markEnd(draft, 41.27);
  draft = markEnd(markStart(draft, 100), 130.04);
  expect(draft).toEqual({ spans: [[20.1, 41.3], [100, 130]], open: null });
});

test("takes the video slug from the file name, as clipcite ingest does", () => {
  expect(videoSlug("tema-3-7.mp4")).toBe("tema-3-7");
  expect(videoSlug("clase-01")).toBe("clase-01");
  expect(videoSlug("Tema 3.7.mp4")).toBeNull();
  expect(videoSlug(".mp4")).toBeNull();
});

test("clipcite-eval validate accepts the export", () => {
  const file = join(scratch(), "golden.jsonl");
  const unanswerable = item({ id: "mini-002", type: "sin_respuesta", gold_spans: [], gold_slide_idx: null });
  writeFileSync(file, toJsonl([item(), unanswerable]), "utf-8");
  const bundles = join(REPO, "py", "tests", "fixtures", "mini");
  const out = execFileSync("uv", ["run", "clipcite-eval", "validate", file, "--bundles", bundles], {
    cwd: REPO,
    encoding: "utf-8",
  });
  expect(out).toContain("2 valid questions");
});

async function bundle(flag: string | null): Promise<string> {
  if (flag === null) delete process.env.VITE_ENABLE_LABEL;
  else process.env.VITE_ENABLE_LABEL = flag;
  const outDir = scratch();
  await build({ root: WEB_DIR, mode: "production", logLevel: "silent", build: { outDir, emptyOutDir: true } });
  const assets = join(outDir, "assets");
  return readdirSync(assets).map((name) => `${name}\n${readFileSync(join(assets, name), "utf-8")}`).join("\n");
}

test("a build without VITE_ENABLE_LABEL=1 has no labeling page", { timeout: 120_000 }, async () => {
  // Booleans, so that a failure does not print the whole bundle.
  const flagged = await bundle("1");
  expect(/LabelPage-[\w-]+\.js/.test(flagged)).toBe(true);
  expect(LABEL_PATH.test(flagged)).toBe(true);
  for (const flag of [null, "0"]) {
    const plain = await bundle(flag);
    expect(plain.includes("LabelPage")).toBe(false);
    expect(LABEL_PATH.test(plain)).toBe(false);
  }
});

function renderPage(): HTMLElement {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  act(() => {
    root.render(createElement(LabelPage));
  });
  unmount.push(() => {
    root.unmount();
    container.remove();
  });
  return container;
}

function field(container: HTMLElement, label: string): HTMLInputElement {
  const found = [...container.querySelectorAll("label")].find((el) => el.textContent.startsWith(label));
  const control = found?.querySelector("input, select, textarea");
  if (control === null || control === undefined) throw new Error(`no field ${label}`);
  return control as HTMLInputElement;
}

function fill(control: HTMLInputElement, value: string) {
  const proto = Object.getPrototypeOf(control) as object;
  act(() => {
    Object.getOwnPropertyDescriptor(proto, "value")?.set?.call(control, value);
    control.dispatchEvent(new Event(control.tagName === "SELECT" ? "change" : "input", { bubbles: true }));
  });
}

function press(key: string, target: EventTarget, seconds?: number) {
  const player = document.querySelector("video");
  if (player !== null && seconds !== undefined) player.currentTime = seconds;
  act(() => {
    target.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
  });
}

function click(container: HTMLElement, text: string) {
  const button = [...container.querySelectorAll("button")].find((b) => b.textContent === text);
  act(() => {
    button?.click();
  });
}

function pickVideo(container: HTMLElement, name: string) {
  const input = field(container, es.label.file);
  Object.defineProperty(input, "files", { value: [new File(["x"], name)], configurable: true });
  act(() => {
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

function captureDownloads(): { name: string; blob: Blob }[] {
  const blobs = new Map<string, Blob>();
  vi.spyOn(URL, "createObjectURL").mockImplementation((blob) => {
    const url = `blob:test/${String(blobs.size)}`;
    blobs.set(url, blob as Blob);
    return url;
  });
  vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
  const downloads: { name: string; blob: Blob }[] = [];
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    const blob = blobs.get(this.href);
    if (blob !== undefined) downloads.push({ name: this.download, blob });
  });
  return downloads;
}

test("the page marks spans with keys, fills the format and exports it", async () => {
  const downloads = captureDownloads();
  const page = renderPage();
  pickVideo(page, "tema-3-7.mp4");
  press("i", document.body, 120.33);
  press("f", field(page, es.label.question), 130);
  press("F", document.body, 150.07);
  press("i", document.body, 300);
  press("f", document.body, 315.5);
  expect(page.textContent).toContain(es.label.span("300.0", "315.5"));
  fill(field(page, es.label.id), "pub-0001");
  fill(field(page, es.label.type), "visual");
  fill(field(page, es.label.question), "¿Qué muestra el esquema del volante de inercia?");
  fill(field(page, es.label.slide), "3");
  click(page, es.label.add);
  click(page, es.label.export);
  expect(downloads.map((d) => d.name)).toEqual(["golden.jsonl"]);
  const expected = item({
    id: "pub-0001", corpus: "public", type: "visual", paraphrase_level: "parafrasis", video: "tema-3-7",
    question: "¿Qué muestra el esquema del volante de inercia?", gold_spans: [[120.3, 150.1], [300, 315.5]],
    gold_slide_idx: 3, reference_answer: "", labeled_on: new Date().toISOString().slice(0, 10),
  });
  expect(await downloads[0]?.blob.text()).toBe(toJsonl([expected]));
  expect(page.textContent).toContain(es.label.noSpans);
});

test("the page refuses a file whose name is not a slug and a repeated identifier", () => {
  const page = renderPage();
  pickVideo(page, "Tema 3.7.mp4");
  expect(page.querySelector('[role="alert"]')?.textContent).toBe(es.label.badName);
  pickVideo(page, "tema-3-7.mp4");
  fill(field(page, es.label.id), "pub-0001");
  fill(field(page, es.label.question), "¿Qué es un volante de inercia?");
  click(page, es.label.add);
  fill(field(page, es.label.id), "pub-0001");
  fill(field(page, es.label.question), "Otra pregunta");
  const add = [...page.querySelectorAll("button")].find((b) => b.textContent === es.label.add);
  expect(add?.disabled).toBe(true);
  click(page, es.label.remove);
  expect(page.textContent).toContain(es.label.questions(0));
});

test("the labeling module imports nothing that can reach the network", () => {
  const sources = readdirSync(LABEL_DIR).filter((name) => /\.tsx?$/.test(name) && !name.includes(".test."));
  expect(sources.sort()).toEqual(["LabelPage.tsx", "exportJsonl.ts"]);
  for (const name of sources) {
    const code = readFileSync(join(LABEL_DIR, name), "utf-8");
    const imports = [...code.matchAll(/from\s+"([^"]+)"/g)].map((match) => match[1]);
    expect(imports.every((spec) => ["react", "../i18n/es", "./exportJsonl"].includes(spec ?? ""))).toBe(true);
    expect(code).not.toMatch(/\bfetch\b|XMLHttpRequest|WebSocket|EventSource|sendBeacon|import\(/);
  }
});
