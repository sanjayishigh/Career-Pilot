// Lightweight UI-only preferences (domain data is persisted in Supabase/FastAPI backend).
import { useSyncExternalStore } from "react";

export interface UIState {
  sidebarCollapsed: boolean;
}

const KEY = "careerpilot-ui-v1";
const initial: UIState = { sidebarCollapsed: false };
let state: UIState = initial;
let hydrated = false;
const listeners = new Set<() => void>();

export function hydrateStore() {
  if (hydrated || typeof window === "undefined") return;
  hydrated = true;
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) state = { ...initial, ...JSON.parse(raw) };
  } catch {
    /* ignore */
  }
  listeners.forEach((l) => l());
}

function update(patch: Partial<UIState>) {
  state = { ...state, ...patch };
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    /* ignore */
  }
  listeners.forEach((l) => l());
}

export function useAppState<T>(selector: (s: UIState) => T): T {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => selector(state),
    () => selector(initial),
  );
}

export const actions = {
  toggleSidebar: () => update({ sidebarCollapsed: !state.sidebarCollapsed }),
};
