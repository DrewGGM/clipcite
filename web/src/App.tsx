import { useState } from "react";

import { ask, type CitedMoment } from "./api";
import { AskForm } from "./components/AskForm";
import { CitationCard } from "./components/CitationCard";
import { Player, type PlayerPosition } from "./components/Player";
import { es } from "./i18n/es";

// The only corpus loaded until the public one exists (T-013); T-025 adds the scope filter.
const CORPUS = "mini";

type Result =
  | { state: "idle" }
  | { state: "pending" }
  | { state: "done"; cited: CitedMoment[] }
  | { state: "failed" };

export function App() {
  const [result, setResult] = useState<Result>({ state: "idle" });
  const [position, setPosition] = useState<PlayerPosition | null>(null);

  async function submit(question: string) {
    setResult({ state: "pending" });
    try {
      setResult({ state: "done", cited: await ask(question, CORPUS) });
    } catch {
      setResult({ state: "failed" });
    }
  }

  function select(cited: CitedMoment) {
    setPosition({ video: cited.video_slug, seconds: cited.t_start_s });
  }

  return (
    <main>
      <h1>{es.title}</h1>
      <AskForm
        pending={result.state === "pending"}
        onAsk={(question) => {
          void submit(question);
        }}
      />
      <Player position={position} />
      <section aria-labelledby="results-heading">
        <h2 id="results-heading">{es.results.heading}</h2>
        <p role="status">
          {result.state === "failed" && es.results.failed}
          {result.state === "done" && result.cited.length === 0 && es.results.empty}
        </p>
        {result.state === "done" && (
          <ol className="citations">
            {result.cited.map((cited) => (
              <CitationCard key={cited.moment_id} cited={cited} onSelect={select} />
            ))}
          </ol>
        )}
      </section>
    </main>
  );
}
