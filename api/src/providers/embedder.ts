/**
 * The query side of a text embedding model. `space` is the value of `moment.embedding_model`
 * that the Python adapter of the same model writes (`<adapter>:<model>[@revision]`): a query is
 * only compared with moments embedded in its own space.
 */
export interface Embedder {
  readonly space: string;
  embedQuery(text: string): Promise<number[]>;
}
