import { describe, it, expect, vi, beforeEach, beforeAll } from 'vitest';
import { render, screen } from '@testing-library/react';
import React from 'react';
import { PREFIXES } from '../../schemas';
import type {
  CampaignExecution,
  CampaignPlan,
  ExecutionEntry,
} from '../../schemas';

// Mock query hooks
const mockUseCampaignPlanByID = vi.fn();
const mockUseCampaignExecution = vi.fn();

vi.mock('../../query', () => ({
  useCampaignPlanByID: (id: unknown) => mockUseCampaignPlanByID(id),
  useCampaignExecution: () => mockUseCampaignExecution(),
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

function createMockPlan(overrides: Partial<CampaignPlan> = {}): CampaignPlan {
  return {
    obj_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 42 },
    title: 'Curse of the Mill',
    version: '1.0',
    setting: 'Fantasy',
    summary: 'A test campaign',
    storyline: [],
    storypoints: [
      {
        obj_id: { prefix: PREFIXES.POINT, numeric: 1 },
        name: 'The Ambush',
        description: 'Bandits on the road',
        objective: null,
      },
      {
        obj_id: { prefix: PREFIXES.POINT, numeric: 2 },
        name: 'The Mill',
        description: 'The haunted mill',
        objective: null,
      },
    ],
    characters: [],
    locations: [],
    items: [],
    rules: [],
    objectives: [],
    ...overrides,
  };
}

const completedEntry = (numeric: number, notes = ''): ExecutionEntry => ({
  entity_id: { prefix: PREFIXES.POINT, numeric },
  entity_type: 'Point',
  status: 'completed',
  raw_notes: notes,
  refined_notes: '',
});

function createMockExecution(
  overrides: Partial<CampaignExecution> = {},
): CampaignExecution {
  return {
    obj_id: { prefix: PREFIXES.EXECUTION, numeric: 7 },
    campaign_plan_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 42 },
    title: 'Session One',
    session_date: '2026-01-10',
    raw_session_notes: '',
    refined_session_notes: '',
    refinement_mode: 'narrative',
    entries: [],
    ...overrides,
  };
}

function setupMocks(
  plan: CampaignPlan = createMockPlan(),
  executions: CampaignExecution[] = [],
) {
  mockUseParams.mockReturnValue({ camp_id: '42' });
  mockUseCampaignPlanByID.mockReturnValue({
    data: plan,
    isLoading: false,
    error: null,
  });
  mockUseCampaignExecution.mockReturnValue({
    data: executions,
    isLoading: false,
    error: null,
  });
}

describe('CompletedStorypoints Route', () => {
  // The route module is imported after the mocks above exist, so that its
  // createFileRoute call and Route.useParams reach them.
  let CompletedStorypoints: React.ComponentType;

  beforeAll(async () => {
    const mod = await import('../../routes/campaign/plan/$camp_id/completed/index');
    CompletedStorypoints = (
      mod.Route as unknown as { component: React.ComponentType }
    ).component;
  });

  beforeEach(() => {
    vi.clearAllMocks();
    setupMocks();
  });

  it('fetches the plan from the route param', () => {
    render(<CompletedStorypoints />);
    expect(mockUseCampaignPlanByID).toHaveBeenCalledWith({
      prefix: PREFIXES.CAMPAIGN_PLAN,
      numeric: 42,
    });
  });

  it('shows loading while the plan loads', () => {
    mockUseCampaignPlanByID.mockReturnValue({
      data: undefined,
      isLoading: true,
      error: null,
    });
    render(<CompletedStorypoints />);
    expect(
      screen.getByText('Loading completed story points...'),
    ).toBeInTheDocument();
  });

  it('shows loading while the sessions load', () => {
    mockUseCampaignExecution.mockReturnValue({
      data: undefined,
      isLoading: true,
      error: null,
    });
    render(<CompletedStorypoints />);
    expect(
      screen.getByText('Loading completed story points...'),
    ).toBeInTheDocument();
  });

  it('shows an error when the plan cannot be loaded', () => {
    mockUseCampaignPlanByID.mockReturnValue({
      data: undefined,
      isLoading: false,
      error: new Error('Network error'),
    });
    render(<CompletedStorypoints />);
    expect(
      screen.getByText('Error loading campaign: Network error'),
    ).toBeInTheDocument();
  });

  it('shows an error when the sessions cannot be loaded', () => {
    mockUseCampaignExecution.mockReturnValue({
      data: undefined,
      isLoading: false,
      error: new Error('Fetch failed: 500'),
    });
    render(<CompletedStorypoints />);
    expect(
      screen.getByText('Error loading sessions: Fetch failed: 500'),
    ).toBeInTheDocument();
  });

  it('says when the plan is not found', () => {
    // Passing undefined to setupMocks would fall back to its default plan,
    // so override the plan hook directly.
    mockUseCampaignPlanByID.mockReturnValue({
      data: undefined,
      isLoading: false,
      error: null,
    });
    render(<CompletedStorypoints />);
    expect(screen.getByText('Campaign not found')).toBeInTheDocument();
  });

  it('says when the plan has no story points', () => {
    setupMocks(createMockPlan({ storypoints: [] }));
    render(<CompletedStorypoints />);
    expect(
      screen.getByText('This plan has no story points yet.'),
    ).toBeInTheDocument();
  });

  it('says when no story point is completed yet, and where to mark them', () => {
    setupMocks(createMockPlan(), [
      createMockExecution({
        entries: [{ ...completedEntry(1), status: 'in_progress' }],
      }),
    ]);
    render(<CompletedStorypoints />);
    expect(
      screen.getByText('0 of 2 story points completed'),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/has been marked Completed in a\s+session yet/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: 'Campaign Execute' }),
    ).toHaveAttribute('href', '/campaign/execute');
  });

  it('lists completed story points with their sessions', () => {
    setupMocks(createMockPlan(), [
      createMockExecution({
        entries: [completedEntry(1, 'The bandits fled.')],
      }),
      createMockExecution({
        obj_id: { prefix: PREFIXES.EXECUTION, numeric: 8 },
        campaign_plan_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 3 },
        title: 'Other campaign',
        entries: [completedEntry(2)],
      }),
    ]);
    render(<CompletedStorypoints />);

    expect(
      screen.getByText('1 of 2 story points completed'),
    ).toBeInTheDocument();
    expect(screen.getByText('The Ambush')).toBeInTheDocument();
    expect(screen.getByText('P-1')).toBeInTheDocument();
    expect(screen.queryByText('The Mill')).not.toBeInTheDocument();
    expect(screen.queryByText('Other campaign')).not.toBeInTheDocument();
    expect(screen.getByText('Completed in 1 session')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Session One' })).toHaveAttribute(
      'href',
      '/campaign/execute/7',
    );
    expect(screen.getByText('2026-01-10')).toBeInTheDocument();
    expect(screen.getByText('The bandits fled.')).toBeInTheDocument();
  });

  it('shows placeholders for an untitled, undated session without notes', () => {
    setupMocks(createMockPlan(), [
      createMockExecution({
        title: '',
        session_date: '',
        entries: [completedEntry(2)],
      }),
    ]);
    render(<CompletedStorypoints />);
    expect(
      screen.getByRole('link', { name: 'Untitled session' }),
    ).toBeInTheDocument();
    expect(screen.getByText('No date')).toBeInTheDocument();
    expect(screen.getByText('No notes')).toBeInTheDocument();
  });

  it('names an unnamed story point as such', () => {
    setupMocks(
      createMockPlan({
        storypoints: [
          {
            obj_id: { prefix: PREFIXES.POINT, numeric: 5 },
            name: '',
            description: '',
            objective: null,
          },
        ],
      }),
      [createMockExecution({ entries: [completedEntry(5)] })],
    );
    render(<CompletedStorypoints />);
    expect(screen.getByText('Unnamed story point')).toBeInTheDocument();
  });

  it('links back to the plan', () => {
    render(<CompletedStorypoints />);
    expect(screen.getByRole('link', { name: 'Back to plan' })).toHaveAttribute(
      'href',
      '/campaign/plan/42',
    );
  });
});
