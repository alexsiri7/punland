/**
 * A per-player choice of the UI's, such as whether the goals panel is open, kept in the browser's
 * localStorage. Reading or writing it never throws: where storage is blocked (some private modes
 * throw on access) the choice is simply not kept.
 */
export function remembered(doc: Document, key: string): string | null {
  try {
    return doc.defaultView?.localStorage.getItem(key) ?? null;
  } catch {
    return null;
  }
}

export function remember(doc: Document, key: string, value: string): void {
  try {
    doc.defaultView?.localStorage.setItem(key, value);
  } catch {
    // Not kept: the default comes back next time.
  }
}
