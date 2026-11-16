/** Lets page buttons ("Paste a link") focus the header search bar. */
const listeners = new Set<() => void>();

export function onFocusSearch(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function focusSearch(): void {
  listeners.forEach((l) => l());
}
