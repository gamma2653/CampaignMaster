import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import React from 'react';
import {
  createMockArc,
  createMockCampaign,
  createMockCharacter,
  createMockItem,
  createMockObjective,
  createMockPoint,
  createMockSegment,
} from '../test-utils';
import { PREFIXES } from '../../schemas';
import type { CampaignPlan } from '../../schemas';

const mockSave = vi.fn();
let mockStored: CampaignPlan | undefined;
let mockLoadError: Error | null = null;

vi.mock('../../query', () => ({
  useCampaignPlanByID: () => ({
    data: mockStored,
    isLoading: false,
    error: mockLoadError,
  }),
  useUpdateCampaignPlan: () => ({ mutateAsync: mockSave, isPending: false }),
  useObjective: () => ({ data: [], isLoading: false }),
}));

vi.mock('@tanstack/react-router', () => ({
  // Keep the route's options (its component) so the real route can be rendered.
  createFileRoute: () => (options: Record<string, unknown> = {}) => ({
    ...options,
    useParams: () => ({ camp_id: '1' }),
  }),
  Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
  useBlocker: () => undefined,
}));

// The AI fields need the AI provider; nothing here types in them.
vi.mock('../../features/ai/components', () => ({
  AITextField: () => null,
  AITextAreaField: () => null,
}));

import { Route } from '../../routes/campaign/plan/$camp_id/index';
import { hasUnsavedChanges } from '../../features/shared/unsavedChanges';
import {
  adoptSavedIds,
  formToPlan,
  planFormProblem,
  planToForm,
} from '../../features/planning/planForm';

const CampaignPlanPage = (Route as unknown as { component: React.ComponentType })
  .component;

const pointID = (numeric: number) => ({ prefix: PREFIXES.POINT, numeric });

describe('Campaign plan page: saving', () => {
  let alertSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.clearAllMocks();
    alertSpy = vi.spyOn(window, 'alert').mockImplementation(() => {});
    mockLoadError = null;
    mockStored = createMockCampaign({
      characters: [createMockCharacter({ attributes: { Luck: 0 } })],
    });
    // Like the server: a new story point is saved under an ID of its own.
    mockSave.mockImplementation(async (plan: CampaignPlan) => ({
      ...plan,
      storypoints: plan.storypoints.map((point) =>
        point.obj_id.numeric === 0 ? { ...point, obj_id: pointID(7) } : point,
      ),
    }));
  });

  afterEach(() => {
    alertSpy.mockRestore();
  });

  const saveButton = () => screen.getByRole('button', { name: 'Save Campaign' });

  it('sends a new story point as new once, and under its saved ID after that', async () => {
    render(<CampaignPlanPage />);
    fireEvent.click(screen.getByRole('button', { name: 'Add Story Point' }));
    await waitFor(() => expect(hasUnsavedChanges()).toBe(true));

    fireEvent.click(saveButton());
    expect(await screen.findByText(/P-7/)).toBeInTheDocument();
    expect(mockSave.mock.calls[0][0].storypoints[0].obj_id).toEqual(pointID(0));
    await waitFor(() => expect(hasUnsavedChanges()).toBe(false));
    await waitFor(() => expect(saveButton()).toBeEnabled());

    fireEvent.click(saveButton());
    await waitFor(() => expect(mockSave).toHaveBeenCalledTimes(2));
    const { storypoints } = mockSave.mock.calls[1][0];
    expect(storypoints).toHaveLength(1);
    expect(storypoints[0].obj_id).toEqual(pointID(7));
  });

  it('opens a plan with a character and sends its attributes as the API takes them', async () => {
    render(<CampaignPlanPage />);
    expect(screen.getByText('Attribute 1')).toBeInTheDocument();

    fireEvent.click(saveButton());
    await waitFor(() => expect(mockSave).toHaveBeenCalled());
    expect(mockSave.mock.calls[0][0].characters[0].attributes).toEqual({
      Luck: 0,
    });
  });

  it('says why a save was refused and keeps the changes unsaved', async () => {
    mockSave.mockRejectedValue(new Error('storypoints[0]: refused'));
    render(<CampaignPlanPage />);
    fireEvent.click(screen.getByRole('button', { name: 'Add Story Point' }));
    fireEvent.click(saveButton());

    await waitFor(() =>
      expect(alertSpy).toHaveBeenCalledWith(
        'Failed to save campaign: storypoints[0]: refused',
      ),
    );
    expect(hasUnsavedChanges()).toBe(true);
  });

  it('keeps the form and its changes when the plan cannot be fetched again', async () => {
    const { rerender } = render(<CampaignPlanPage />);
    fireEvent.click(screen.getByRole('button', { name: 'Add Story Point' }));
    await waitFor(() => expect(hasUnsavedChanges()).toBe(true));

    // As after a failed refetch: an error, with the plan loaded before.
    mockLoadError = new Error('Fetch failed: 500');
    rerender(<CampaignPlanPage />);

    expect(saveButton()).toBeInTheDocument();
    expect(screen.getByText(/P-\(New\)/)).toBeInTheDocument();
    expect(hasUnsavedChanges()).toBe(true);
  });

  it('says why a plan could not be loaded', () => {
    mockStored = undefined;
    mockLoadError = new Error('Fetch failed: 500');
    render(<CampaignPlanPage />);

    expect(
      screen.getByText('Error loading campaign: Fetch failed: 500'),
    ).toBeInTheDocument();
  });
});

describe('planForm', () => {
  const plan = createMockCampaign({
    characters: [
      createMockCharacter({ attributes: { Luck: 0 }, skills: { Stealth: 3 } }),
    ],
    items: [createMockItem({ properties: { damage: '' } })],
    objectives: [
      createMockObjective({
        prerequisites: [{ prefix: PREFIXES.OBJECTIVE, numeric: 2 }],
      }),
    ],
  });

  it('turns a plan into form values and back without changing it', () => {
    const form = planToForm(plan);
    expect(form.characters[0].attributes).toEqual([{ name: 'Luck', value: 0 }]);
    expect(form.objectives[0].prerequisites).toEqual(['O-2']);
    expect(planFormProblem(form)).toBeNull();
    expect(formToPlan(form)).toEqual(plan);
  });

  it('leaves out blank prerequisites', () => {
    const form = planToForm(plan);
    form.objectives[0].prerequisites = ['', ' o-2 '];
    expect(planFormProblem(form)).toBeNull();
    expect(formToPlan(form).objectives[0].prerequisites).toEqual([
      { prefix: PREFIXES.OBJECTIVE, numeric: 2 },
    ]);
  });

  it.each(['the dragon', 'I-1', 'O-0'])(
    'reports the prerequisite %s, which is no objective',
    (typed) => {
      const form = planToForm(plan);
      form.objectives[0].prerequisites = [typed];
      expect(planFormProblem(form)).toContain(typed);
    },
  );

  it('reports two attributes of one name, of which one would be lost', () => {
    const form = planToForm(plan);
    form.characters[0].attributes = [
      { name: 'Luck', value: 1 },
      { name: 'Luck', value: 2 },
    ];
    expect(planFormProblem(form)).toBe(
      'Character Test Character has two attributes named "Luck".',
    );
  });

  it('reports a prerequisite listed twice, however it is typed', () => {
    const form = planToForm(plan);
    form.objectives[0].prerequisites = ['O-2', '', ' o-2 '];
    expect(planFormProblem(form)).toBe(
      'Objective Test objective description has the prerequisite O-2 twice.',
    );
  });

  it('reports an item listed twice in an inventory, but not rows left at 0', () => {
    const itemID = (numeric: number) => ({ prefix: PREFIXES.ITEM, numeric });
    const form = planToForm(plan);
    form.characters[0].inventory = [itemID(0), itemID(5), itemID(0)];
    expect(planFormProblem(form)).toBeNull();

    form.characters[0].inventory = [itemID(5), itemID(5)];
    expect(planFormProblem(form)).toBe(
      'Character Test Character has I-5 twice in the inventory.',
    );
  });

  it('gives new members their saved IDs whatever order they come back in', () => {
    const sent = planToForm(
      createMockCampaign({
        storypoints: [
          createMockPoint({ obj_id: pointID(5), name: 'Stored' }),
          createMockPoint({ obj_id: pointID(0), name: 'First new' }),
          createMockPoint({ obj_id: pointID(0), name: 'Second new' }),
        ],
      }),
    );
    // Typed while the save was in flight.
    const held = {
      ...sent,
      storypoints: [
        ...sent.storypoints.slice(0, 2),
        { ...sent.storypoints[2], name: 'Renamed since' },
        createMockPoint({ obj_id: pointID(0), name: 'Added since' }),
      ],
    };
    const saved = createMockCampaign({
      storypoints: [9, 5, 8].map((n) => createMockPoint({ obj_id: pointID(n) })),
    });

    const adopted = adoptSavedIds(held, sent, saved);

    expect(
      adopted.storypoints.map((p) => [p.name, p.obj_id.numeric]),
    ).toEqual([
      ['Stored', 5],
      ['First new', 8],
      ['Renamed since', 9],
      ['Added since', 0],
    ]);
    // Untouched lists are the same lists, so the form need not be given them.
    expect(adopted.rules).toBe(held.rules);
  });

  it('gives the segments of an arc their saved IDs', () => {
    const segmentID = (numeric: number) => ({
      prefix: PREFIXES.SEGMENT,
      numeric,
    });
    const arcID = (numeric: number) => ({ prefix: PREFIXES.ARC, numeric });
    const withArc = (arc: number, segment: number) =>
      createMockCampaign({
        storyline: [
          createMockArc({
            obj_id: arcID(arc),
            segments: [createMockSegment({ obj_id: segmentID(segment) })],
          }),
        ],
      });
    const sent = planToForm(withArc(0, 0));

    const [arc] = adoptSavedIds(sent, sent, withArc(3, 4)).storyline;

    expect(arc.obj_id).toEqual(arcID(3));
    expect(arc.segments[0].obj_id).toEqual(segmentID(4));
  });
});
