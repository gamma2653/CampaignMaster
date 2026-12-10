import type { AnyID, CampaignPlan } from './schemas';

/** Longest name shown for an entity; longer ones are cut and end in "...". */
export const DISPLAY_NAME_MAX = 60;

/** How an ID is written on screen and used as a key, e.g. `C-3`. */
export const idKey = (id: AnyID): string => `${id.prefix}-${id.numeric}`;

/**
 * The name a game master knows an entity by: its name, a plan's title, or the
 * first line of a rule's or objective's description. '' when it has none.
 * Mirrors `entity_display_name` in content/executing.py.
 */
export function entityDisplayName(entity: {
  name?: unknown;
  title?: unknown;
  description?: unknown;
}): string {
  for (const value of [entity.name, entity.title, entity.description]) {
    if (typeof value === 'string' && value.trim()) {
      // The line breaks Python's str.splitlines() knows, so both apps agree.
      // Written as escapes: a raw U+2028/U+2029 ends a JavaScript line, and
      // so would end the regular expression.
      const line = value
        .trim()
        .split(/\r\n|[\n\r\v\f\x1c-\x1e\u0085  ]/)[0]
        .trim();
      return line.length > DISPLAY_NAME_MAX
        ? `${line.slice(0, DISPLAY_NAME_MAX - 3).trimEnd()}...`
        : line;
    }
  }
  return '';
}

/**
 * The names of every entity a plan tracks (the lists "Populate from Plan"
 * uses), keyed by `idKey`. Entities without a name are left out.
 */
export function planEntityNames(
  plan: CampaignPlan | undefined,
): Map<string, string> {
  const names = new Map<string, string>();
  if (!plan) return names;
  const lists = [
    plan.characters,
    plan.locations,
    plan.items,
    plan.storypoints,
    plan.objectives,
    plan.rules,
  ];
  for (const list of lists) {
    for (const entity of list ?? []) {
      const name = entityDisplayName(entity);
      if (name) names.set(idKey(entity.obj_id), name);
    }
  }
  return names;
}
