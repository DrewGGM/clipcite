# Corpus

Every video belongs to a corpus, and every corpus declares whether it is public or private ([ADR-0004](../docs/adr/ADR-0004-frontera-corpus-publico-privado.md)). This directory holds only the manifest of the public corpus: the videos themselves are never versioned, and private recordings never appear here.

## Public corpus

[`public/manifest.yaml`](public/manifest.yaml) lists every video that may be indexed into the public corpus (slug `public`), served by the demo and used for the published evaluation. `uv run clipcite corpus check corpora/public/manifest.yaml` is the license gate: it exits with a non-zero code, naming the video and the field, when an entry has no source URL, no attribution, no license evidence, a license outside the allowed identifiers (`CC-BY-4.0`, `CC-BY-3.0`, `CC0-1.0`, and `PD` for the public domain), or a license check older than 180 days. Sources change their terms, so after 180 days the entry is checked again and `checked_on` moves forward; until then the gate, and the test that runs it over this manifest, fail. Indexing does not read the manifest yet: `clipcite ingest all` takes the same metadata on its command line, which must match the entry.

### Sources

| Course | Author | Where | License | Language |
|---|---|---|---|---|
| Curso de Almacenamiento de Energía | Alejandro Datas, Universidad Politécnica de Madrid | [Zenodo record 14186154](https://doi.org/10.5281/zenodo.14186154) | CC BY 4.0 | Spanish |

**How the license was verified.** For a Zenodo record, the license is read from the record's metadata in the Zenodo REST API, `https://zenodo.org/api/records/<id>`: `metadata.license.id` must be one of the allowed identifiers (`cc-by-4.0` for record 14186154) and `metadata.language` gives the language of the record (`spa`). The license is declared once for the record and covers every file in it, so the evidence of each entry points to the record. The language of the audio is checked on the transcript of each lecture: Spanish function words (de, la, que, el...) make up more than a quarter of its words, and English ones (the, of, and...) none; the command and the counts are in the T-013 row of [`docs/open-questions.md`](../docs/open-questions.md). The slides of this course are in English; the lectures are spoken in Spanish.

**How the files are obtained.** Zenodo is a research repository that offers direct download of every file, so no file is taken from a streaming platform against its terms (Q-3). The `source_url` of each entry is the file itself (`https://zenodo.org/records/<id>/files/<name>`), which Zenodo serves inline with byte ranges, so a citation's `#t=<seconds>` link opens the lecture at the cited moment. To reproduce the corpus, download each `source_url` to a file named `<slug>.mp4` (for this course, under `data/sources/energia/`) and compare its MD5 with the `checksum` that the API lists for that file under `files`.

**Attribution and changes.** Each entry's `attribution` must be shown next to every citation of that video (T-025). clipcite does not redistribute the videos: it links to them. What it derives from them (transcripts cut into moments, keyframes of the slides and the text read from them) is a change to the work under CC BY 4.0, and is published with the demo's corpus dump (T-026).

### Requesting removal

To ask for a video to be removed from the public corpus, open an issue at <https://github.com/DrewGGM/clipcite/issues> naming the video or its source URL. The entry is removed from the manifest and the video from the demo's index as soon as the request is read, before any discussion of whether the license allowed it.
