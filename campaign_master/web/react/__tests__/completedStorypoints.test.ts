import { describe, it, expect } from 'vitest';
import { completedStorypoints } from '../completedStorypoints';
import { PREFIXES } from '../schemas';
import type {
  CampaignExecution,
  CampaignPlan,
  ExecutionEntry,
  ExecutionStatus,
  Point,
} from '../schemas';

const point = (numeric: number, name = '', description = ''): Point => ({
  obj_id: { prefix: PREFIXES.POINT, numeric },
  name,
  description,
  objective: null,
});

function createPlan(overrides: Partial<CampaignPlan> = {}): CampaignPlan {
  return {
    obj_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 1 },
    title: 'Curse',
    version: '1.0',
    setting: 'Fantasy',
    summary: 'A test campaign',
    storyline: [],
    storypoints: [
      point(1, 'The Ambush'),
      point(2, 'The Mill'),
      point(3, '', 'Lift the curse\nAt midnight'),
    ],
    characters: [],
    locations: [],
    items: [],
    rules: [],
    objectives: [],
    ...overrides,
  };
}

const entry = (
  numeric: number,
  status: ExecutionStatus = 'completed',
  notes: { raw?: string; refined?: string; prefix?: string } = {},
): ExecutionEntry => ({
  entity_id: { prefix: notes.prefix ?? PREFIXES.POINT, numeric },
  entity_type: 'Point',
  status,
  raw_notes: notes.raw ?? '',
  refined_notes: notes.refined ?? '',
});

const session = (
  numeric: number,
  entries: ExecutionEntry[],
  date = '',
  title = '',
  planNumeric = 1,
): CampaignExecution => ({
  obj_id: { prefix: PREFIXES.EXECUTION, numeric },
  campaign_plan_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: planNumeric },
  title,
  session_date: date,
  raw_session_notes: '',
  refined_session_notes: '',
  refinement_mode: 'narrative',
  entries,
});

describe('completedStorypoints', () => {
  it('lists completed points in the plan order, by name', () => {
    const completed = completedStorypoints(createPlan(), [
      session(1, [entry(3), entry(1)], '2026-01-10', 'Session One'),
    ]);
    expect(completed.map((p) => p.pointId.numeric)).toEqual([1, 3]);
    expect(completed.map((p) => p.name)).toEqual([
      'The Ambush',
      'Lift the curse',
    ]);
  });

  it('gives each session its title, date and notes', () => {
    const [completed] = completedStorypoints(createPlan(), [
      session(
        4,
        [entry(1, 'completed', { raw: 'They fought' })],
        '2026-01-10',
        'Session One',
      ),
    ]);
    expect(completed.completions).toEqual([
      {
        executionId: { prefix: PREFIXES.EXECUTION, numeric: 4 },
        title: 'Session One',
        sessionDate: '2026-01-10',
        notes: 'They fought',
      },
    ]);
  });

  it('prefers refined notes over raw notes', () => {
    const [completed] = completedStorypoints(createPlan(), [
      session(1, [
        entry(1, 'completed', { raw: 'raw', refined: '  The party won.  ' }),
      ]),
    ]);
    expect(completed.completions[0].notes).toBe('The party won.');
  });

  it('does not count other statuses', () => {
    expect(
      completedStorypoints(createPlan(), [
        session(1, [
          entry(1, 'in_progress'),
          entry(2, 'skipped'),
          entry(3, 'not_encountered'),
        ]),
      ]),
    ).toEqual([]);
  });

  it('ignores sessions linked to other plans', () => {
    expect(
      completedStorypoints(createPlan(), [
        session(1, [entry(1)], '', '', 2),
        session(2, [entry(2)], '', '', 0),
      ]),
    ).toEqual([]);
  });

  it('ignores points no longer in the plan', () => {
    expect(
      completedStorypoints(createPlan(), [
        session(1, [entry(99), entry(1, 'completed', { prefix: 'C' })]),
      ]),
    ).toEqual([]);
  });

  it('keeps a point completed when a later session marks it otherwise', () => {
    const [completed] = completedStorypoints(createPlan(), [
      session(1, [entry(1)], '2026-01-10'),
      session(2, [entry(1, 'in_progress')], '2026-01-17'),
    ]);
    expect(completed.completions.map((c) => c.executionId.numeric)).toEqual([
      1,
    ]);
  });

  it('orders sessions earliest first, undated last', () => {
    const [completed] = completedStorypoints(createPlan(), [
      session(1, [entry(1)], ''),
      session(2, [entry(1)], '2026-02-01'),
      session(3, [entry(1)], '2026-01-05'),
      session(5, [entry(1)], '2026-02-01'),
      session(4, [entry(1)], '2026-02-01'),
    ]);
    expect(completed.completions.map((c) => c.executionId.numeric)).toEqual([
      3, 2, 4, 5, 1,
    ]);
  });

  it('treats a blank title or date as none', () => {
    const [completed] = completedStorypoints(createPlan(), [
      session(1, [entry(1)], '  ', '  '),
      session(2, [entry(1)], ' 2026-01-10 ', ' Session Two '),
    ]);
    expect(
      completed.completions.map((c) => [c.title, c.sessionDate]),
    ).toEqual([
      ['Session Two', '2026-01-10'],
      ['', ''],
    ]);
  });

  it('counts a point listed twice in one session once', () => {
    const [completed] = completedStorypoints(createPlan(), [
      session(1, [
        entry(1, 'completed', { raw: 'first' }),
        entry(1, 'completed', { raw: 'second' }),
      ]),
    ]);
    expect(completed.completions.map((c) => c.notes)).toEqual(['first']);
  });

  it('gives an unnamed point an empty name', () => {
    const [completed] = completedStorypoints(
      createPlan({ storypoints: [point(7)] }),
      [session(1, [entry(7)])],
    );
    expect(completed.name).toBe('');
  });

  it('returns nothing for a plan without story points or sessions', () => {
    expect(
      completedStorypoints(createPlan({ storypoints: [] }), [
        session(1, [entry(1)]),
      ]),
    ).toEqual([]);
    expect(completedStorypoints(createPlan(), [])).toEqual([]);
  });
});
