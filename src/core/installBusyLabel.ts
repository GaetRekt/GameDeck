import { useState } from 'react';
import { installPhaseLabel, type InstallPhase } from './installBusyLabelState';

/** Busy label of a Store sheet install button; install() sets the phase it is in. */
export function useInstallPhase(): { busyLabel: string; setPhase: (phase: InstallPhase) => void } {
  const [phase, setPhase] = useState<InstallPhase>('');
  return { busyLabel: installPhaseLabel(phase), setPhase };
}
