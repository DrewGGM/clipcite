// Mirrors of the schemas in api/openapi.yaml.
interface Citation {
  moment_id: number;
  video_slug: string;
  source_url: string | null;
  t_start_s: number;
  t_end_s: number;
  slide_idx: number | null;
  keyframe_key: string | null;
  slide_text: string | null;
  deep_link: string | null;
}

interface MomentHit {
  moment_id: number;
  text: string;
  score: number;
}

/** A citation together with the text of its moment. */
export interface CitedMoment extends Citation {
  text: string;
}

interface AskResponse {
  citations: Citation[];
  moments: MomentHit[];
}

/** Asks the service; throws when it answers with an error or breaks its contract. */
export async function ask(question: string, corpus: string): Promise<CitedMoment[]> {
  const res = await fetch("/v1/ask", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ question, corpus }),
  });
  if (!res.ok) {
    throw new Error(`POST /v1/ask answered ${String(res.status)}`);
  }
  const body = (await res.json()) as AskResponse;
  const texts = new Map(body.moments.map((m) => [m.moment_id, m.text]));
  return body.citations.map((citation) => {
    const text = texts.get(citation.moment_id);
    if (text === undefined) {
      throw new Error(`Citation ${String(citation.moment_id)} has no moment`);
    }
    return { ...citation, text };
  });
}

// Where thumbnails live once deployed is Q-5 (T-008); locally the web container serves the
// fixture keyframes under this path, laid out as their keys. Each segment is encoded so a key
// cannot leave its path or add a query.
export function thumbnailUrl(keyframeKey: string): string {
  return `/thumbs/${keyframeKey.split("/").map(encodeURIComponent).join("/")}`;
}
