import { describe, it, expect, vi, beforeEach, beforeAll } from 'vitest';
import { render } from '@testing-library/react';
import React from 'react';
import { createMockCampaign } from '../test-utils';
import { PREFIXES } from '../../schemas';
import type { CampaignPlan } from '../../schemas';

const mockUseCampaignPlanByID = vi.fn();
const mockUpdateMutate = vi.fn();

vi.mock('../../query', () => ({
  useCampaignPlanByID: (id: unknown) => mockUseCampaignPlanByID(id),
  useUpdateCampaignPlan: () => ({
    mutateAsync: mockUpdateMutate,
    isPending: false,
  }),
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
  Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
}));

// What the form holds, as the page reads it from the form's store.
let mockFormValues: CampaignPlan | undefined;

vi.mock('@tanstack/react-form', () => ({
  createFieldMap: (defaultValues: unknown) => defaultValues,
  formOptions: (opts: unknown) => opts,
  useStore: () => mockFormValues,
}));

interface Submission {
  value: CampaignPlan;
  formApi: { state: { values: CampaignPlan }; setFieldValue: () => void };
}

let submit: ((data: Submission) => Promise<unknown>) | undefined;
// Submits what the form holds, as TanStack Form calls onSubmit.
const save = (value: CampaignPlan) =>
  submit!({ value, formApi: { state: { values: value }, setFieldValue: vi.fn() } });
// The values the mounted form started from.
let formInitialValues: CampaignPlan | undefined;

vi.mock('../../features/shared/components/ctx', () => ({
  useAppForm: (opts: {
    defaultValues: CampaignPlan;
    onSubmit: (data: Submission) => Promise<unknown>;
  }) => {
    submit = opts.onSubmit;
    // Like a real form: its values start from the defaults of its first render.
    const [initial] = React.useState(opts.defaultValues);
    formInitialValues = initial;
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

vi.mock(
  '../../features/shared/components/fieldgroups/CampaignPlanGroup',
  () => ({
    CampaignPlanGroup: () => <div>CampaignPlanGroup Mock</div>,
  }),
);

const mockMarkSaved = vi.fn();
const mockUseUnsavedChanges = vi.fn();

vi.mock('../../features/shared/unsavedChanges', () => ({
  useUnsavedChanges: (current: unknown, stored: unknown) =>
    mockUseUnsavedChanges(current, stored),
}));

describe('Campaign plan page: unsaved changes', () => {
  // Imported after the mocks above exist, so that the route reaches them.
  let CampaignPlanPage: React.ComponentType;

  beforeAll(async () => {
    const mod = await import('../../routes/campaign/plan/$camp_id/index');
    CampaignPlanPage = (
      mod.Route as unknown as { component: React.ComponentType }
    ).component;
  });

  const stored = createMockCampaign({
    obj_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 42 },
  });
  const edited = { ...stored, title: 'Renamed' };

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseParams.mockReturnValue({ camp_id: '42' });
    mockUseCampaignPlanByID.mockReturnValue({
      data: stored,
      isLoading: false,
      error: null,
    });
    mockUseUnsavedChanges.mockReturnValue({
      isDirty: true,
      markSaved: mockMarkSaved,
    });
    mockFormValues = edited;
  });

  it('compares what the form holds with the stored plan', () => {
    render(<CampaignPlanPage />);
    expect(mockUseUnsavedChanges).toHaveBeenLastCalledWith(edited, stored);
  });

  it('marks the plan saved once the save succeeds', async () => {
    const alertSpy = vi.spyOn(window, 'alert').mockImplementation(() => {});
    let succeed: (saved: CampaignPlan) => void = () => {};
    mockUpdateMutate.mockReturnValue(
      new Promise<CampaignPlan>((resolve) => {
        succeed = resolve;
      }),
    );
    render(<CampaignPlanPage />);

    const saving = save(edited);
    expect(mockUpdateMutate.mock.calls[0][0]).toEqual(edited);
    expect(mockMarkSaved).not.toHaveBeenCalled();

    succeed(edited);
    await saving;
    expect(mockMarkSaved).toHaveBeenCalledWith(edited);
    alertSpy.mockRestore();
  });

  it('starts a new form when another plan opens on the same route', () => {
    const other = createMockCampaign({
      obj_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 43 },
      title: 'Other plan',
    });
    const { rerender } = render(<CampaignPlanPage />);
    expect(formInitialValues).toEqual(stored);

    mockUseParams.mockReturnValue({ camp_id: '43' });
    mockUseCampaignPlanByID.mockReturnValue({
      data: other,
      isLoading: false,
      error: null,
    });
    rerender(<CampaignPlanPage />);

    expect(formInitialValues).toEqual(other);
  });

  it('keeps the changes unsaved when the save fails', async () => {
    const alertSpy = vi.spyOn(window, 'alert').mockImplementation(() => {});
    mockUpdateMutate.mockRejectedValue(new Error('Update failed'));
    render(<CampaignPlanPage />);

    await save(edited);

    expect(alertSpy).toHaveBeenCalledWith(
      'Failed to save campaign: Update failed',
    );
    expect(mockMarkSaved).not.toHaveBeenCalled();
    alertSpy.mockRestore();
  });
});
