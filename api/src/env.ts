export interface Env {
  CLIPCITE_DSN: string;
}

export interface AppEnv {
  Bindings: Env;
  Variables: { requestId: string; startedAt: number };
}
