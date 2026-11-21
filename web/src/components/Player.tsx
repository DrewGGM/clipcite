import { es } from "../i18n/es";

export interface PlayerPosition {
  video: string;
  seconds: number;
}

interface Props {
  position: PlayerPosition | null;
}

const decimal = new Intl.NumberFormat("es");

// A marker until T-025 embeds the player of the source: the fixture videos have no media.
export function Player({ position }: Props) {
  return (
    <section id="player" className="player" aria-labelledby="player-heading">
      <h2 id="player-heading">{es.player.heading}</h2>
      <p aria-live="polite">
        {position === null
          ? es.player.idle
          : es.player.at(position.video, decimal.format(position.seconds))}
      </p>
    </section>
  );
}
