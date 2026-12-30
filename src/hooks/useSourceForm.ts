import { useEffect, useState, useSyncExternalStore } from 'react';
import { createSourceFormSession } from '../core/sourceFormSession';
import { consumeSourceForm, registerSourceForm } from '../core/settingsModalReturn';

export function useSourceForm(qam: boolean) {
  const [session] = useState(() => (qam ? consumeSourceForm() : null) || createSourceFormSession());
  const state = useSyncExternalStore(session.subscribe, session.get, session.get);
  useEffect(() => qam ? registerSourceForm(session) : undefined, [qam, session]);
  return {state, session};
}
