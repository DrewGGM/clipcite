export const es = {
  title: "clipcite",
  ask: {
    label: "Pregunta sobre las clases",
    hint: "Escribe una pregunta de hasta 500 caracteres.",
    submit: "Preguntar",
    pending: "Buscando…",
  },
  results: {
    heading: "Momentos citados",
    empty: "No encontré esto en las grabaciones.",
    failed: "No se pudo consultar el servicio. Inténtalo de nuevo.",
  },
  citation: {
    link: (clock: string, video: string) => `${clock} · ${video}`,
  },
  player: {
    heading: "Reproductor",
    idle: "Elige una cita para ir a su momento.",
    at: (video: string, seconds: string) => `${video}, segundo ${seconds}`,
  },
};
