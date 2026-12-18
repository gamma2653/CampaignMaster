/**
 * Warn before leaving a form with unsaved changes.
 *
 * One mechanism for every web form that holds typed work:
 * - in-app navigation (links, buttons, the router) is held by TanStack
 *   Router's useBlocker, and goes ahead only if the user agrees to lose the
 *   changes;
 * - reloading, closing the tab, or following a link that loads a new page
 *   gets the browser's own prompt (beforeunload);
 * - code outside the form (the navbar's New Campaign and Sign out) asks with
 *   confirmDiscardUnsavedChanges() before it acts, then navigates with
 *   ignoreBlocker so the user is not asked twice.
 *
 * Changes are unsaved only while what the form holds differs from what is
 * stored and from what was last saved. Forced redirects (to the login page)
 * navigate with ignoreBlocker and are never held.
 */
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from 'react';
import { useBlocker } from '@tanstack/react-router';

export const UNSAVED_CHANGES_MESSAGE =
  'You have unsaved changes. Leave this page and lose them?';

/**
 * Whether two form values hold the same data. For the plain data forms and
 * the API exchange: objects compare key by key, arrays item by item in order.
 * A key holding undefined counts as absent.
 */
export function sameValues(a: unknown, b: unknown): boolean {
  if (Object.is(a, b)) return true;
  if (
    typeof a !== 'object' ||
    typeof b !== 'object' ||
    a === null ||
    b === null
  ) {
    return false;
  }
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b)) return false;
    return (
      a.length === b.length && a.every((item, i) => sameValues(item, b[i]))
    );
  }
  const objA = a as Record<string, unknown>;
  const objB = b as Record<string, unknown>;
  const keysA = Object.keys(objA).filter((key) => objA[key] !== undefined);
  const keysB = Object.keys(objB).filter((key) => objB[key] !== undefined);
  return (
    keysA.length === keysB.length &&
    keysA.every((key) => sameValues(objA[key], objB[key]))
  );
}

// One check per mounted form, so that code outside the forms can ask.
const guards = new Set<() => boolean>();

/** Whether any form on the page has unsaved changes. */
export function hasUnsavedChanges(): boolean {
  for (const isDirty of guards) {
    if (isDirty()) return true;
  }
  return false;
}

/**
 * For an action that would drop a form's changes without a navigation the
 * router can hold (or before one it should not hold): true when there is
 * nothing to lose or the user agrees to lose it.
 */
export function confirmDiscardUnsavedChanges(): boolean {
  return !hasUnsavedChanges() || window.confirm(UNSAVED_CHANGES_MESSAGE);
}

/**
 * Guards a form against leaving with unsaved changes.
 *
 * @param current What the form holds now.
 * @param stored What is stored, in the same shape; undefined while it is
 *   still loading (nothing counts as unsaved then).
 * @returns isDirty, and markSaved(value) to call when a save or create of
 *   value succeeds.
 */
export function useUnsavedChanges<T>(
  current: T,
  stored: T | undefined,
): { isDirty: boolean; markSaved: (saved: T) => void } {
  const [saved, setSaved] = useState<{ value: T } | null>(null);
  const isDirty =
    stored !== undefined &&
    !sameValues(current, stored) &&
    !(saved !== null && sameValues(current, saved.value));

  // Read when a navigation or an unload happens, which can come before the
  // next render.
  const dirtyRef = useRef(isDirty);
  const currentRef = useRef(current);
  useLayoutEffect(() => {
    dirtyRef.current = isDirty;
    currentRef.current = current;
  });

  const markSaved = useCallback((value: T) => {
    setSaved({ value });
    // At once, so that a navigation straight after the save is not held.
    dirtyRef.current =
      dirtyRef.current && !sameValues(currentRef.current, value);
  }, []);

  useBlocker({
    shouldBlockFn: () =>
      dirtyRef.current && !window.confirm(UNSAVED_CHANGES_MESSAGE),
    // Handled below, and only while there is something to lose.
    enableBeforeUnload: false,
  });

  useEffect(() => {
    const guard = () => dirtyRef.current;
    guards.add(guard);
    return () => {
      guards.delete(guard);
    };
  }, []);

  useEffect(() => {
    if (!isDirty) return;
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      if (!dirtyRef.current) return;
      event.preventDefault();
      // Some browsers show the prompt only when returnValue is set.
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', onBeforeUnload);
    return () => window.removeEventListener('beforeunload', onBeforeUnload);
  }, [isDirty]);

  return { isDirty, markSaved };
}
