import { describe, it, expect, vi, beforeEach, beforeAll } from 'vitest';
import { render, screen } from '@testing-library/react';
import React from 'react';
import { createMockCampaign } from '../test-utils';
import { PREFIXES } from '../../schemas';

// Mock query hooks
const mockUseCampaignPlanByID = vi.fn();

vi.mock('../../query', () => ({
  useCampaignPlanByID: (id: unknown) => mockUseCampaignPlanByID(id),
  useUpdateCampaignPlan: () => ({ mutate: vi.fn(), isPending: false }),
}));

// Mock TanStack Router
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
  Link: ({
    to,
    params,
    children,
  }: {
    to: string;
    params?: Record<string, string>;
    children: React.ReactNode;
  }) => (
    <a
      href={Object.entries(params ?? {}).reduce(
        (path, [key, value]) => path.replace(`$${key}`, value),
        to,
      )}
    >
      {children}
    </a>
  ),
}));

// Mock the form: only the link above it is tested here
vi.mock('@tanstack/react-form', () => ({
  createFieldMap: (defaultValues: unknown) => defaultValues,
  formOptions: (opts: unknown) => opts,
  useStore: () => undefined,
}));

// The guard against leaving with unsaved changes needs a real router.
vi.mock('../../features/shared/unsavedChanges', () => ({
  useUnsavedChanges: () => ({ isDirty: false, markSaved: vi.fn() }),
}));

vi.mock('../../features/shared/components/ctx', () => ({
  useAppForm: () => ({
    handleSubmit: vi.fn(),
    AppForm: ({ children }: { children: React.ReactNode }) => (
      <div>{children}</div>
    ),
    SubscribeButton: ({ label }: { label: string }) => (
      <button type="submit">{label}</button>
    ),
  }),
}));

vi.mock(
  '../../features/shared/components/fieldgroups/CampaignPlanGroup',
  () => ({
    CampaignPlanGroup: () => <div>CampaignPlanGroup Mock</div>,
  }),
);

describe('Campaign plan page', () => {
  // Imported after the mocks above exist, so that the route reaches them.
  let CampaignPlanPage: React.ComponentType;

  beforeAll(async () => {
    const mod = await import('../../routes/campaign/plan/$camp_id/index');
    CampaignPlanPage = (
      mod.Route as unknown as { component: React.ComponentType }
    ).component;
  });

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseParams.mockReturnValue({ camp_id: '42' });
  });

  it('links to the completed story points of the plan', () => {
    mockUseCampaignPlanByID.mockReturnValue({
      data: createMockCampaign({
        obj_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 42 },
      }),
      isLoading: false,
      error: null,
    });
    render(<CampaignPlanPage />);
    expect(
      screen.getByRole('link', { name: 'Completed story points' }),
    ).toHaveAttribute('href', '/campaign/plan/42/completed');
  });
});
