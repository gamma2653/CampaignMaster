import { describe, it, expect, vi, afterEach } from 'vitest';
import {
  render,
  screen,
  fireEvent,
  act,
  cleanup,
  waitFor,
} from '@testing-library/react';
import { useState } from 'react';
import {
  Outlet,
  RouterProvider,
  createBrowserHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router';
import {
  UNSAVED_CHANGES_MESSAGE,
  confirmDiscardUnsavedChanges,
  hasUnsavedChanges,
  sameValues,
  useUnsavedChanges,
} from '../features/shared/unsavedChanges';

type Note = { text: string };
const STORED: Note = { text: 'Stored text' };

function NoteEditor({ stored }: { stored: Note | undefined }) {
  const [text, setText] = useState(stored?.text ?? '');
  const { isDirty, markSaved } = useUnsavedChanges<Note>({ text }, stored);
  return (
    <div>
      <input
        aria-label="Text"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <button type="button" onClick={() => markSaved({ text })}>
        Save
      </button>
      <p>{isDirty ? 'Unsaved changes' : 'No unsaved changes'}</p>
    </div>
  );
}

// The histories made by renderEditor, destroyed after each test.
const histories: Array<ReturnType<typeof createBrowserHistory>> = [];

// The editor at '/', and another page to leave for, on a real router.
// Browser history (jsdom's): memory history ignores blockers, so useBlocker
// would never be asked there.
// What is stored comes in an options object: an explicit undefined argument
// would take a parameter's default value instead.
function renderEditor(
  { stored }: { stored: Note | undefined } = { stored: STORED },
) {
  const rootRoute = createRootRoute({ component: () => <Outlet /> });
  const editorRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/',
    component: () => <NoteEditor stored={stored} />,
  });
  const otherRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/about',
    component: () => <p>Another page</p>,
  });
  const history = createBrowserHistory();
  histories.push(history);
  const router = createRouter({
    routeTree: rootRoute.addChildren([editorRoute, otherRoute]),
    history,
  });
  render(<RouterProvider router={router} />);
  return router;
}

type TestRouter = ReturnType<typeof renderEditor>;

async function typeText(value: string) {
  fireEvent.change(await screen.findByLabelText('Text'), {
    target: { value },
  });
}

// Starts a navigation to the other page. Not awaited: a navigation that is
// held never settles.
function leave(router: TestRouter, options: { ignoreBlocker?: boolean } = {}) {
  act(() => {
    void router.navigate({ to: '/about', ...options });
  });
}

// Whether the page asked the browser to prompt before unloading.
function unloadIsPrevented(): boolean {
  const event = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(event);
  return event.defaultPrevented;
}

afterEach(() => {
  vi.restoreAllMocks();
  cleanup();
  for (const history of histories.splice(0)) history.destroy();
  // Each test starts on the editor.
  window.history.replaceState(null, '', '/');
});

describe('useUnsavedChanges', () => {
  it('leaves without asking while nothing differs from what is stored', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm');
    const router = renderEditor();
    await screen.findByLabelText('Text');

    leave(router);

    expect(await screen.findByText('Another page')).toBeInTheDocument();
    expect(confirmSpy).not.toHaveBeenCalled();
  });

  it('asks before leaving with a change, and stays when the answer is no', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const router = renderEditor();
    await typeText('Typed text');
    expect(screen.getByText('Unsaved changes')).toBeInTheDocument();

    leave(router);

    await waitFor(() =>
      expect(confirmSpy).toHaveBeenCalledWith(UNSAVED_CHANGES_MESSAGE),
    );
    expect(router.state.location.pathname).toBe('/');
    expect(screen.getByLabelText('Text')).toHaveValue('Typed text');
  });

  it('leaves when the answer is yes, and forgets the form once it is gone', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true);
    const router = renderEditor();
    await typeText('Typed text');
    expect(hasUnsavedChanges()).toBe(true);

    leave(router);

    expect(await screen.findByText('Another page')).toBeInTheDocument();
    expect(confirmSpy).toHaveBeenCalledTimes(1);
    expect(hasUnsavedChanges()).toBe(false);
  });

  it('does not ask once the text is typed back to what is stored', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm');
    const router = renderEditor();
    await typeText('Typed text');
    await typeText(STORED.text);
    expect(screen.getByText('No unsaved changes')).toBeInTheDocument();

    leave(router);

    expect(await screen.findByText('Another page')).toBeInTheDocument();
    expect(confirmSpy).not.toHaveBeenCalled();
  });

  it('does not ask after a save', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm');
    const router = renderEditor();
    await typeText('Typed text');
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(screen.getByText('No unsaved changes')).toBeInTheDocument();

    leave(router);

    expect(await screen.findByText('Another page')).toBeInTheDocument();
    expect(confirmSpy).not.toHaveBeenCalled();
  });

  it('asks again for a change made after a save', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const router = renderEditor();
    await typeText('First text');
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await typeText('Second text');
    expect(screen.getByText('Unsaved changes')).toBeInTheDocument();

    leave(router);

    await waitFor(() => expect(confirmSpy).toHaveBeenCalled());
    expect(router.state.location.pathname).toBe('/');
  });

  it('does not hold a navigation that ignores blockers', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm');
    const router = renderEditor();
    await typeText('Typed text');

    leave(router, { ignoreBlocker: true });

    expect(await screen.findByText('Another page')).toBeInTheDocument();
    expect(confirmSpy).not.toHaveBeenCalled();
  });

  it('counts nothing as unsaved while nothing is stored yet', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm');
    const router = renderEditor({ stored: undefined });
    await typeText('Typed text');
    expect(screen.getByText('No unsaved changes')).toBeInTheDocument();

    leave(router);

    expect(await screen.findByText('Another page')).toBeInTheDocument();
    expect(confirmSpy).not.toHaveBeenCalled();
  });

  it('has the browser ask before a reload or tab close only with unsaved changes', async () => {
    renderEditor();
    await screen.findByLabelText('Text');
    expect(unloadIsPrevented()).toBe(false);

    await typeText('Typed text');
    expect(unloadIsPrevented()).toBe(true);

    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(unloadIsPrevented()).toBe(false);
  });
});

describe('confirmDiscardUnsavedChanges', () => {
  it('agrees without asking when no form has unsaved changes', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm');
    renderEditor();
    await screen.findByLabelText('Text');

    expect(confirmDiscardUnsavedChanges()).toBe(true);
    expect(confirmSpy).not.toHaveBeenCalled();
  });

  it('asks when a form has unsaved changes, and gives the answer', async () => {
    const confirmSpy = vi
      .spyOn(window, 'confirm')
      .mockReturnValueOnce(false)
      .mockReturnValueOnce(true);
    renderEditor();
    await typeText('Typed text');

    expect(confirmDiscardUnsavedChanges()).toBe(false);
    expect(confirmDiscardUnsavedChanges()).toBe(true);
    expect(confirmSpy).toHaveBeenCalledWith(UNSAVED_CHANGES_MESSAGE);
  });
});

describe('sameValues', () => {
  it('compares objects and arrays by content', () => {
    expect(
      sameValues({ a: [1, { b: 'x' }], c: null }, { c: null, a: [1, { b: 'x' }] }),
    ).toBe(true);
    expect(sameValues({ a: [1, 2] }, { a: [2, 1] })).toBe(false);
    expect(sameValues({ a: [1] }, { a: [1, 1] })).toBe(false);
    expect(sameValues({ a: 'x' }, { a: 'y' })).toBe(false);
  });

  it('treats a key holding undefined as absent', () => {
    expect(sameValues({ a: 1, b: undefined }, { a: 1 })).toBe(true);
  });

  it('tells empty text, null, a missing key and an empty list apart', () => {
    expect(sameValues({ a: '' }, { a: null })).toBe(false);
    expect(sameValues({ a: null }, {})).toBe(false);
    expect(sameValues([], {})).toBe(false);
  });
});
