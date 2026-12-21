type ErrorCode =
  | "VALIDATION_FAILED"
  | "UNAUTHORIZED"
  | "NOT_FOUND"
  | "INTERNAL"
  | "UPSTREAM_UNAVAILABLE";

interface ApiError {
  error: { code: ErrorCode; message: string; details?: Record<string, string> };
}

export function apiError(
  code: ErrorCode,
  message: string,
  details?: Record<string, string>,
): ApiError {
  return { error: details === undefined ? { code, message } : { code, message, details } };
}
