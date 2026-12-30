export const RESUME_TIMER_LATE_MS = 30_000;

export type ResumeTimerSample = {
  now: number;
  expectedAt: number;
  visibleNow: boolean;
  visibilityEpochNow: number;
  visibilityEpochAtSchedule: number;
  thresholdMs?: number;
};

/**
 * Detect a suspended/stalled browser timer without confusing a slow backend RPC
 * with a resume. expectedAt is captured when setTimeout is armed, before the
 * callback starts; backend execution time therefore cannot inflate the sample.
 * A visibility epoch change invalidates the sample because browser visibility
 * events already provide a stronger resume signal for that interval.
 */
export function resumeTimerWasLate(sample: ResumeTimerSample): boolean {
  const threshold = sample.thresholdMs ?? RESUME_TIMER_LATE_MS;
  return sample.visibleNow
    && sample.visibilityEpochNow === sample.visibilityEpochAtSchedule
    && sample.expectedAt > 0
    && sample.now - sample.expectedAt > threshold;
}

export function resumeDeadline(now: number, delayMs: number): number {
  return now + Math.max(0, delayMs);
}
