/**
 * "Only the newest request may set the data". Each request takes a token with next(); when its answer arrives it is
 * applied only if isCurrent(token). token() reads the current one without starting a request.
 * Plan: docs/claude/design/SECTORS_TAB_REFRESH_PLAN_DAY140.md. Pure; keep one guard per list, in a ref.
 */
export function createLatestGuard() {
  let current = 0;
  return {
    next: () => { current += 1; return current; },
    token: () => current,
    isCurrent: (t) => t === current,
  };
}
