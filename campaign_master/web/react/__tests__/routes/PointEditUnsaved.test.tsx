import {
  describe,
  it,
  expect,
  vi,
  beforeEach,
  beforeAll,
  afterEach,
} from 'vitest';
import { render } from '@testing-library/react';
import React from 'react';
import { createMockPoint } from '../test-utils';
import { PREFIXES } from '../../schemas';
import type { Point } from '../../schemas';

const mockUsePointByID = vi.fn();
const mockUpdatePoint = vi.fn();

vi.mock('../../query', () => ({
  usePointByID: (id: unknown) => mockUsePointByID(id),
  useUpdatePoint: () => ({ mutateAsync: mockUpdatePoint }),
}));

const mockUseParams = vi.fn();

vi.mock('@tanstack/react-router', () => ({
  createFileRoute: () => {
    // Keep the route's options (its component) so the real route can be rendered.
    const route = (options: Record<string, unknown> = {}) => ({
      ...options,
      useParams: mockUseParams,
    });
    route.useParams = mockUseParams;
    return route;
  },
  useRouter: () => ({ invalidate: vi.fn() }),
}));

// The form's store is the values the mock form keeps (see useAppForm below).
vi.mock('@tanstack/react-form', () => ({
  formOptions: (opts: unknown) => opts,
  useStore: (store: unknown) => store,
}));

let submit: ((data: { value: Point }) => Promise<unknown>) | undefined;

vi.mock('../../features/shared/components/ctx', () => ({
  useAppForm: (opts: {
    defaultValues: Point;
    onSubmit: (data: { value: Point }) => Promise<unknown>;
  }) => {
    submit = opts.onSubmit;
    // Like a real form: its values start from the defaults of its first render.
    const [values] = React.useState(opts.defaultValues);
    return {
      store: values,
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
const mockUseUnsavedChanges = vi.fn();

vi.mock('../../features/shared/unsavedChanges', () => ({
  useUnsavedChanges: (current: unknown, stored: unknown) =>
    mockUseUnsavedChanges(current, stored),
}));

describe('Story point edit page: unsaved changes', () => {
  // Imported after the mocks above exist, so that the route reaches them.
  let PointEditPage: React.ComponentType;

  beforeAll(async () => {
    const mod = await import(
      '../../routes/campaign/plan/$camp_id/point/$point_id/index'
    );
    PointEditPage = (
      mod.Route as unknown as { component: React.ComponentType }
    ).component;
  });

  const first = createMockPoint();
  const second = createMockPoint({
    obj_id: { prefix: PREFIXES.POINT, numeric: 2 },
    name: 'Second Point',
  });

  const showing = (
    point: Point | undefined,
    point_id: string,
    isLoading = false,
  ) => {
    mockUseParams.mockReturnValue({ camp_id: '1', point_id });
    mockUsePointByID.mockReturnValue({ data: point, isLoading, error: null });
  };

  let alertSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseUnsavedChanges.mockReturnValue({
      isDirty: false,
      markSaved: mockMarkSaved,
    });
    showing(first, '1');
    alertSpy = vi.spyOn(window, 'alert').mockImplementation(() => {});
  });

  afterEach(() => {
    alertSpy.mockRestore();
  });

  it('holds no form while the point loads', () => {
    showing(undefined, '1', true);
    render(<PointEditPage />);
    expect(mockUseUnsavedChanges).not.toHaveBeenCalled();
  });

  it('compares the form with the stored point once it has loaded', () => {
    render(<PointEditPage />);
    expect(mockUseUnsavedChanges).toHaveBeenLastCalledWith(first, first);
  });

  it('keeps the form when the point cannot be fetched again', () => {
    const { rerender, getByText } = render(<PointEditPage />);

    // As after a failed refetch: an error, with the point loaded before.
    mockUsePointByID.mockReturnValue({
      data: first,
      isLoading: false,
      error: new Error('Fetch failed: 500'),
    });
    rerender(<PointEditPage />);

    expect(getByText('PointGroup Mock')).toBeInTheDocument();
  });

  it('starts a new form when another point opens on the same route', () => {
    const { rerender } = render(<PointEditPage />);

    showing(second, '2');
    rerender(<PointEditPage />);

    expect(mockUseUnsavedChanges).toHaveBeenLastCalledWith(second, second);
  });

  it('marks the point saved once the update succeeds', async () => {
    const edited = { ...first, name: 'Renamed' };
    mockUpdatePoint.mockResolvedValue(edited);
    render(<PointEditPage />);

    await submit!({ value: edited });

    expect(mockUpdatePoint).toHaveBeenCalledWith(edited);
    expect(mockMarkSaved).toHaveBeenCalledWith(edited);
  });

  it('keeps the changes unsaved, and says why, when the update fails', async () => {
    mockUpdatePoint.mockRejectedValue(new Error('Point not found'));
    render(<PointEditPage />);

    await submit!({ value: { ...first, name: 'Renamed' } });

    expect(alertSpy).toHaveBeenCalledWith(
      'Failed to update point: Point not found',
    );
    expect(mockMarkSaved).not.toHaveBeenCalled();
  });
});
