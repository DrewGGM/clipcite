/** The AI binding of the deployment, reduced to the call the service makes. */
export interface AiBinding {
  run(model: string, input: Record<string, unknown>): Promise<unknown>;
}

export interface Env {
  CLIPCITE_DSN: string;
  // Secret of the deployment, at least 32 ASCII characters (for example 32 random bytes in hex):
  // the credential is not rate limited. Without it every X-Eval-Token is refused (TH-10).
  EVAL_TOKEN?: string;
  AI?: AiBinding;
}

export interface AppEnv {
  Bindings: Env;
  Variables: { requestId: string; startedAt: number };
}
