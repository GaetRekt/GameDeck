import { useEffect, useRef } from 'react';

/** Owns suspend/resume recovery and browser resume signals. */
export function useResumeRecovery(passiveRpc: any, runtimeRef: any) {
  const recoveryBusy = useRef(false);
  const lastRecoveryAt = useRef(0);
  const visibilityEpoch = useRef(0);

  const isVisible = () => typeof document === 'undefined' || document.visibilityState === 'visible';
  const getVisibilityEpoch = () => visibilityEpoch.current;

  const recoverAfterResume = async () => {
    const now = Date.now();
    if (recoveryBusy.current || now - lastRecoveryAt.current < 5000) return;
    recoveryBusy.current = true;
    lastRecoveryAt.current = now;
    try {
      await passiveRpc('recover_after_resume', [], 30000);
      await runtimeRef.current.refresh();
    } catch {/* the next normal refresh remains authoritative */}
    finally { recoveryBusy.current = false; }
  };

  useEffect(() => {
    const onVisible = () => {
      visibilityEpoch.current += 1;
      if (isVisible()) void recoverAfterResume();
    };
    const onResumeSignal = () => { if (isVisible()) void recoverAfterResume(); };
    document.addEventListener('visibilitychange', onVisible);
    window.addEventListener('pageshow', onResumeSignal);
    window.addEventListener('online', onResumeSignal);
    return () => {
      document.removeEventListener('visibilitychange', onVisible);
      window.removeEventListener('pageshow', onResumeSignal);
      window.removeEventListener('online', onResumeSignal);
    };
  }, []);

  return { recoverAfterResume, isVisible, getVisibilityEpoch };
}
