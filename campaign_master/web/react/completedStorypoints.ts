import type { AnyID, CampaignExecution, CampaignPlan } from './schemas';
import { entityDisplayName, idKey } from './entityNames';

/** A session in which a story point was marked Completed. */
export interface StorypointCompletion {
  executionId: AnyID;
  title: string;
  sessionDate: string;
  /** The entry's refined notes, or its raw notes when it has none. */
  notes: string;
}

/** A story point of a plan and the sessions that completed it. */
export interface CompletedStorypoint {
  pointId: AnyID;
  /** As `entityDisplayName` gives it; '' when the point has none. */
  name: string;
  /** Earliest session first; sessions without a date last. */
  completions: StorypointCompletion[];
}

const sameId = (a: AnyID, b: AnyID): boolean =>
  a.prefix === b.prefix && a.numeric === b.numeric;

/** Earliest session first, sessions without a date last, then by execution number. */
function bySession(a: StorypointCompletion, b: StorypointCompletion): number {
  const aUndated = a.sessionDate === '';
  const bUndated = b.sessionDate === '';
  if (aUndated !== bUndated) return aUndated ? 1 : -1;
  if (a.sessionDate !== b.sessionDate)
    return a.sessionDate < b.sessionDate ? -1 : 1;
  return a.executionId.numeric - b.executionId.numeric;
}

/**
 * The plan's story points that a session linked to the plan marked Completed,
 * in the plan's order, each with every such session.
 *
 * A point completed in one session stays completed even if a later session
 * marks it otherwise: each session records what happened in it. Sessions
 * linked to another plan, and entries for points no longer in the plan, are
 * left out. Mirrors `completed_storypoints` in content/executing.py.
 */
export function completedStorypoints(
  plan: CampaignPlan,
  executions: CampaignExecution[],
): CompletedStorypoint[] {
  const sessions = new Map<string, StorypointCompletion[]>();
  for (const execution of executions) {
    if (!sameId(execution.campaign_plan_id, plan.obj_id)) continue;
    for (const entry of execution.entries ?? []) {
      if (entry.status !== 'completed') continue;
      const key = idKey(entry.entity_id);
      const completions = sessions.get(key) ?? [];
      // The same point listed twice in one session counts once.
      if (completions.some((c) => sameId(c.executionId, execution.obj_id)))
        continue;
      completions.push({
        executionId: execution.obj_id,
        title: (execution.title ?? '').trim(),
        sessionDate: (execution.session_date ?? '').trim(),
        notes:
          (entry.refined_notes ?? '').trim() || (entry.raw_notes ?? '').trim(),
      });
      sessions.set(key, completions);
    }
  }

  const result: CompletedStorypoint[] = [];
  for (const point of plan.storypoints ?? []) {
    const completions = sessions.get(idKey(point.obj_id));
    if (completions && completions.length > 0) {
      result.push({
        pointId: point.obj_id,
        name: entityDisplayName(point),
        completions: [...completions].sort(bySession),
      });
    }
  }
  return result;
}
