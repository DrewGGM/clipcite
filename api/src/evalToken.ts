const encoder = new TextEncoder();

/**
 * Whether the request carries the evaluation credential of the deployment (TH-10). The bytes
 * are compared in constant time: every byte of the expected token is visited whatever the
 * input, so the time depends only on the configured length.
 */
export function hasEvalToken(req: Request, env: { EVAL_TOKEN?: string }): boolean {
  const expected = encoder.encode(env.EVAL_TOKEN ?? "");
  const given = encoder.encode(req.headers.get("X-Eval-Token") ?? "");
  if (expected.length === 0 || given.length === 0) {
    return false;
  }
  let difference = expected.length ^ given.length;
  for (let i = 0; i < expected.length; i++) {
    difference |= (expected[i] ?? 0) ^ (given[i % given.length] ?? 0);
  }
  return difference === 0;
}
