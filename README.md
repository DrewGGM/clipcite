# clipcite

Search inside recorded lectures. Ask a question in Spanish and get a short answer where every claim cites the exact lecture, minute and slide; one click jumps the player to that second.

**Status: design phase.** No application code yet. The design, the evaluation plan and the task plan are complete and live under [`docs/`](docs/blueprint.md) (in Spanish). Every number in this README is `pending` until a command produces it.

## The problem

A semester leaves dozens of hours of recorded classes, and the recording is the only complete record of what was explained. Finding "the moment where the professor explained X" means guessing the lecture, scrubbing the timeline and listening at 2x. Transcripts alone are not enough: much of the information is on the slide or the shared screen (a formula, a diagram, a code snippet) while the speaker says "this one here". General chatbots answer without any link to what was taught and without a way to check.

## What it does

- **Cited answers.** Each sentence of the answer ends in a citation to a *moment*: a 15-90 s span of one video with at most one slide on screen. Citations are validated in code; if any citation does not point to a retrieved moment, the drafted answer is discarded and the system returns the moments themselves (extractive mode).
- **Abstention.** When the evidence is below threshold, it says so and lists the nearest moments without presenting them as an answer.
- **Hybrid retrieval with reranking.** Spanish full-text search plus dense vectors, fused with Reciprocal Rank Fusion in a single SQL function, with an optional reranking stage. Every stage can be switched on or off per request with an evaluation token, so each one gets its own row in the results table.
- **Visual retrieval vs OCR.** Three arms measured on the same questions: slide OCR text, single-vector image embeddings, and late-interaction (multi-vector) image retrieval. An image arm reaches the demo only if it beats OCR by a criterion fixed before measuring.
- **Concept graph.** Concepts per course, where each is defined, and prerequisite edges, each backed by the moment that evidences it.
- **Tutor with per-student memory.** Pseudonymous study profiles (no email, no password), quizzes generated from the material with a verified answer key and a citation, deterministic weak-concept selection, and a tool-using tutor loop with step and cost caps.
- **Evaluation harness.** A versioned golden set with frozen splits, baselines, ablations, cost and latency per query, validated LLM judges and a written failure analysis.

## Data and privacy

The public demo and the published golden set use **only openly licensed lectures** (CC BY, CC0 or public domain), with license evidence, source URL, attribution and verification date recorded per video; the corpus build fails if any of those is missing. The author's own class recordings form a **private corpus** that never leaves the author's machine: hosted model providers cannot be obtained for it, it cannot be exported, and a pre-commit check rejects media, transcripts and frames. Only aggregate metrics from it may ever be published, and only with consent. See [ADR-0004](docs/adr/ADR-0004-frontera-corpus-publico-privado.md).

## Architecture

```
laptop (8 GB GPU)                                public demo
┌──────────────────────────────┐                ┌─────────────────────────────────┐
│ Python pipeline (uv)         │  public corpus │ TypeScript service on            │
│  ASR with word timestamps    │  export only   │ Cloudflare Workers (Hono)        │
│  slide change detection, OCR ├───────────────►│  retrieval → rerank → answer     │
│  moment builder, embeddings  │                │  citation validator, budget      │
│  concept graph, quiz items   │                │  tutor, pseudonymous profiles    │
│ Eval harness and lab         │◄── HTTP ───────┤  React UI as static assets       │
│ PostgreSQL + pgvector (local)│                │ PostgreSQL + pgvector (hosted)   │
└──────────────────────────────┘                └─────────────────────────────────┘
```

- **Two deployment quanta.** Batch indexing runs locally where the GPU is; the query service runs where it is free and always on. They share the index schema as their contract.
- **One store, one retrieval implementation.** PostgreSQL with pgvector; hybrid search is the SQL function `search_moments`, called by both the service and the lab, so lab and API results can be checked for parity.
- **No model runs in the service.** Query embedding, reranking and generation are calls behind narrow `Embedder` / `Reranker` / `Generator` interfaces; only the `providers` modules may name a provider or model.
- **Deterministic code decides, the model drafts.** Citation validity, quiz concept selection, quotas and the daily spend cap are code.
- **Driving characteristic: evaluability.** When two choices conflict, the one that keeps the system measurable wins.

Details: [architecture](docs/architecture.md) · [decisions](docs/adr/README.md) · [security and privacy](docs/security-baseline.md) · [testing and reliability](docs/testing-strategy.md).

## Planned results

Public golden set, test split. Retrieval hit = temporal IoU ≥ 0.3 with a labeled span. Targets come from the [PRD](docs/prd.md); method in the [evaluation plan](docs/evaluation-plan.md).

| Variant | R@1 | R@5 | R@10 | MRR | nDCG@10 | Slide@5 | Citation time correct | Correct abstention | Faithfulness | USD/query | p50 (s) | p95 (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `lexical-fixed60` (B0) | pending | pending | pending | pending | pending | pending | — | — | — | pending | pending | pending |
| `lexical-moments` | pending | pending | pending | pending | pending | pending | — | — | — | pending | pending | pending |
| `dense` | pending | pending | pending | pending | pending | pending | — | — | — | pending | pending | pending |
| `hybrid` | pending | pending | pending | pending | pending | pending | — | — | — | pending | pending | pending |
| `hybrid+header` | pending | pending | pending | pending | pending | pending | — | — | — | pending | pending | pending |
| `hybrid+ocr` | pending | pending | pending | pending | pending | pending | — | — | — | pending | pending | pending |
| `hybrid+rerank` | pending | pending | pending | pending | pending | pending | — | — | — | pending | pending | pending |
| `served` | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| `long-context` (no retrieval) | — | — | — | — | — | — | pending | pending | pending | pending | pending | pending |

Targets for `served`: R@5 ≥ 0.80 and at least +0.15 over B0; citation time correct ≥ 0.75; correct abstention ≥ 0.80 with wrongful abstention ≤ 10 %; ≤ 0.002 USD per answered query; p95 ≤ 6 s warm.

**Visual retrieval** (`visual` subset):

| Arm | Model | Slide@1 | Slide@5 | R@5 | Bytes per slide | Indexing s per slide | Peak VRAM (GB) |
|---|---|---|---|---|---|---|---|
| OCR + text | pending | pending | pending | pending | pending | pending | pending |
| Image, single vector | pending | pending | pending | pending | pending | pending | pending |
| Image, late interaction | pending | pending | pending | pending | pending | pending | pending |

**Alignment:** slide-boundary F1 (±2 s) pending, word-timestamp drift p95 pending, OCR character error rate pending.

## Running it

Not runnable yet. The target, built in tasks T-001 and T-026, is one command from a clean clone, with the public corpus preloaded and no paid keys (lexical search, extractive mode):

```
docker compose up -d --wait
```

## Repository layout

Present today:

```
README.md  CONTRIBUTING.md  LICENSE  .gitignore
docs/
  blueprint.md            index of the design documents
  prd.md                  problem, metrics, requirements FR-1..FR-25
  architecture.md         style, diagrams, modules, API, failure modes, cost
  adr/                    architecture decision records 0001-0006
  evaluation-plan.md      golden set, metrics, baselines, experiments E1-E9
  security-baseline.md    threat model, abuse cases, consent and privacy
  testing-strategy.md     validation levels, fitness functions, SLOs
  open-questions.md       open questions Q-1..Q-9
  plan/tasks.md           43 tasks across milestones M0-M8
  plan/README.md          milestones, traceability, consistency check
```

Planned by the task plan:

```
py/clipcite/   ingest/ align/ index/ corpus/ providers/ graph/ quiz/ evals/ db/
py/tests/      unit, integration and gpu tests; synthetic fixtures only
api/           Worker: src/, prompts/, openapi.yaml, test/
web/           React UI and the local labeling tool
db/migrations/ numbered SQL migrations, including search_moments
corpora/public/manifest.yaml   license-gated public corpus
evals/         golden sets, variants, suites, judges, tutor scenarios
scripts/       repository checks (no media, CI pins, pricing age, results table)
data/          media, transcripts, frames (never versioned)
```

## License

Code and documentation: [MIT](LICENSE). Lecture videos, slides and transcripts in the public corpus belong to their authors and keep their original licenses; attribution is listed per video in the corpus manifest.
