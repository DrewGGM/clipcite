import type { MouseEvent } from "react";

import { thumbnailUrl, type CitedMoment } from "../api";
import { es } from "../i18n/es";

interface Props {
  cited: CitedMoment;
  onSelect: (cited: CitedMoment) => void;
}

/** `mm:ss` of a time in seconds; minutes keep counting past the hour. */
function clock(seconds: number): string {
  const whole = Math.floor(seconds);
  const mm = String(Math.floor(whole / 60)).padStart(2, "0");
  const ss = String(whole % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

// Corpus text only ever goes through JSX text and attributes, which React escapes (TH-9).
export function CitationCard({ cited, onSelect }: Props) {
  // The href keeps the source at that second for a middle click or the context menu; a click
  // moves the player instead of navigating.
  function select(event: MouseEvent<HTMLAnchorElement>) {
    event.preventDefault();
    onSelect(cited);
  }

  return (
    <li className="citation">
      {cited.keyframe_key !== null && (
        <img
          className="thumb"
          src={thumbnailUrl(cited.keyframe_key)}
          alt={cited.slide_text ?? ""}
          width={320}
          height={180}
        />
      )}
      <div>
        <a href={cited.deep_link ?? "#player"} onClick={select}>
          {es.citation.link(clock(cited.t_start_s), cited.video_slug)}
        </a>
        <p>{cited.text}</p>
      </div>
    </li>
  );
}
