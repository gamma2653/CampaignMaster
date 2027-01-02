/**
 * The pages' writes as they reach the server: the real query hooks, with only
 * fetch replaced.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { screen, fireEvent, waitFor } from '@testing-library/react';
import React from 'react';
import {
  createMockExecution,
  createMockPoint,
  renderWithProviders,
} from '../test-utils';
import type { Point } from '../../schemas';

vi.mock('../../auth', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../auth')>()),
  getAuthToken: () => 'token-1',
}));

const mockNavigate = vi.fn();

vi.mock('@tanstack/react-router', () => ({
  // Keep the route's options (its component) so the real route can be rendered.
  createFileRoute: () => (options: Record<string, unknown> = {}) => ({
    ...options,
    useParams: () => ({ camp_id: '1', point_id: '1' }),
  }),
  Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
  useNavigate: () => mockNavigate,
  useRouter: () => ({ navigate: mockNavigate, invalidate: vi.fn() }),
  useBlocker: () => undefined,
}));

vi.mock('@tanstack/react-form', () => ({
  formOptions: (opts: unknown) => opts,
  useStore: () => ({}),
}));

let mockSubmit: ((data: { value: Point }) => Promise<unknown>) | undefined;

vi.mock('../../features/shared/components/ctx', () => ({
  useAppForm: (opts: {
    onSubmit: (data: { value: Point }) => Promise<unknown>;
  }) => {
    mockSubmit = opts.onSubmit;
    return {
      store: {},
      handleSubmit: vi.fn(),
      AppForm: ({ children }: { children: React.ReactNode }) => (
        <div>{children}</div>
      ),
      SubscribeButton: ({ label }: { label: string }) => (
        <button type="submit">{label}</button>
      ),
    };
  },
}));

vi.mock('../../features/shared/components/fieldgroups/PointGroup', () => ({
  PointGroup: () => <div>PointGroup Mock</div>,
  defaultValues: {},
}));

const mockMarkSaved = vi.fn();

vi.mock('../../features/shared/unsavedChanges', async (importOriginal) => ({
  ...(await importOriginal<
    typeof import('../../features/shared/unsavedChanges')
  >()),
  useUnsavedChanges: () => ({ isDirty: false, markSaved: mockMarkSaved }),
}));

import { errorDetail } from '../../auth';
import { Route as PointList } from '../../routes/campaign/plan/$camp_id/point/index';
import { Route as PointNew } from '../../routes/campaign/plan/$camp_id/point/new/index';
import { Route as PointEdit } from '../../routes/campaign/plan/$camp_id/point/$point_id/index';
import { Route as ExecuteList } from '../../routes/campaign/execute/index';
import { Route as ExecuteDetail } from '../../routes/campaign/execute/$camp_id';

const show = (route: unknown) => {
  const Page = (route as { component: React.ComponentType }).component;
  return renderWithProviders(<Page />);
};

const POINT = createMockPoint();
const STORED: Record<string, unknown> = {
  '/api/campaign/p': [POINT],
  '/api/campaign/p/1': POINT,
  '/api/campaign/ex': [createMockExecution()],
  '/api/campaign/ex/1': createMockExecution(),
};

const mockFetch = vi.fn();

// Reads get what is stored; every write gets this answer.
const answerWrites = (ok: boolean, body: unknown) =>
  mockFetch.mockImplementation(async (url: string, init?: RequestInit) =>
    init?.method
      ? { ok, status: ok ? 200 : 422, json: async () => body }
      : { ok: true, status: 200, json: async () => STORED[url] ?? [] },
  );

const writes = () => mockFetch.mock.calls.filter(([, init]) => init?.method);

const expectWrite = (method: string, url: string) => {
  const [sentTo, init] = writes()[0];
  expect(sentTo).toBe(url);
  expect(init.method).toBe(method);
  expect(init.headers.Authorization).toBe('Bearer token-1');
};

describe('Web saves', () => {
  let alertSpy: ReturnType<typeof vi.spyOn>;
  let confirmSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal('fetch', mockFetch);
    alertSpy = vi.spyOn(window, 'alert').mockImplementation(() => {});
    confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true);
  });

  afterEach(() => {
    alertSpy.mockRestore();
    confirmSpy.mockRestore();
    vi.unstubAllGlobals();
  });

  it('creates a story point as the signed-in user and opens it', async () => {
    answerWrites(true, POINT);
    show(PointNew);
    await mockSubmit!({ value: POINT });

    expectWrite('POST', '/api/campaign/p');
    expect(mockMarkSaved).toHaveBeenCalledWith(POINT);
    expect(mockNavigate).toHaveBeenCalledWith(
      expect.objectContaining({ params: { camp_id: '1', point_id: '1' } }),
    );
  });

  it('says why a story point was not created', async () => {
    answerWrites(false, { detail: 'objective: O-000009 does not exist' });
    show(PointNew);
    await mockSubmit!({ value: POINT });

    expect(alertSpy).toHaveBeenCalledWith(
      'Failed to create point: objective: O-000009 does not exist',
    );
    expect(mockMarkSaved).not.toHaveBeenCalled();
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  it('updates a story point as the signed-in user', async () => {
    answerWrites(true, POINT);
    show(PointEdit);
    await screen.findByText('Edit Point');
    await mockSubmit!({ value: { ...POINT, description: '' } });

    expectWrite('PUT', '/api/campaign/p/1');
    expect(JSON.parse(writes()[0][1].body).description).toBe('');
  });

  it('deletes a story point as the signed-in user', async () => {
    answerWrites(true, { success: true });
    show(PointList);
    fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));

    await waitFor(() => expect(writes()).toHaveLength(1));
    expectWrite('DELETE', '/api/campaign/p/1');
  });

  it('says why a story point was not deleted', async () => {
    answerWrites(false, { detail: 'Point not found' });
    show(PointList);
    fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));

    await waitFor(() =>
      expect(alertSpy).toHaveBeenCalledWith(
        'Failed to delete point: Point not found',
      ),
    );
  });

  it('says why a session was not created or deleted', async () => {
    answerWrites(false, { detail: 'Refused' });
    show(ExecuteList);
    fireEvent.click(
      await screen.findByRole('button', { name: 'New Execution' }),
    );
    await waitFor(() =>
      expect(alertSpy).toHaveBeenCalledWith(
        'Failed to create execution: Refused',
      ),
    );

    fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
    await waitFor(() =>
      expect(alertSpy).toHaveBeenCalledWith(
        'Failed to delete execution: Refused',
      ),
    );
  });

  it('says why a session was not saved, and leaves it unsaved', async () => {
    answerWrites(false, { detail: 'Refused' });
    show(ExecuteDetail);
    fireEvent.click(await screen.findByRole('button', { name: 'Save' }));

    await waitFor(() =>
      expect(alertSpy).toHaveBeenCalledWith('Failed to save execution: Refused'),
    );
    expect(mockMarkSaved).not.toHaveBeenCalled();
  });
});

describe('errorDetail', () => {
  const response = (body: unknown) =>
    ({ json: async () => body }) as unknown as Response;

  it("gives the server's reason", async () => {
    expect(await errorDetail(response({ detail: 'No' }), 'Failed')).toBe('No');
  });

  it('names the fields of a refused request', async () => {
    const detail = [
      { loc: ['body', 'max_tokens'], msg: 'Input should be a valid integer' },
      { loc: ['body'], msg: 'Field required' },
    ];
    expect(await errorDetail(response({ detail }), 'Failed')).toBe(
      'max_tokens: Input should be a valid integer; Field required',
    );
  });

  it('falls back when there is no reason to give', async () => {
    expect(await errorDetail(response({ detail: [] }), 'Failed')).toBe(
      'Failed',
    );
    expect(await errorDetail(response(null), 'Failed')).toBe('Failed');
    const noBody = {
      json: () => Promise.reject(new Error('no JSON')),
    } as unknown as Response;
    expect(await errorDetail(noBody, 'Failed')).toBe('Failed');
  });
});
