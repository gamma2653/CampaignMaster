import type { AnyID, CampaignPlan } from './schemas';

/** Longest name shown for an entity; longer ones are cut and end in "...". */
export const DISPLAY_NAME_MAX = 60;

/**
 * The line breaks Python's str.splitlines() knows, so both apps agree on a
 * first line: \r\n, \n, \r, \v, \f, U+001C-U+001E, U+0085, U+2028 and U+2029.
 * The last six are added from their code points: ESLint's no-control-regex
 * refuses U+001C-U+001E written as escapes in a regex literal, and U+2028 and
 * U+2029 written raw end a JavaScript line, and so a regular expression.
 */
const PYTHON_LINE_BREAKS = new RegExp(
  `\\r\\n|[\\n\\r\\v\\f${String.fromCharCode(0x1c, 0x1d, 0x1e, 0x85, 0x2028, 0x2029)}]`,
);

/** Why an entry shows no name; the desktop app's tooltip says the same. */
export const UNKNOWN_NAME_HINT =
  'This entity is not in the linked campaign plan, or the plan could not be read.';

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
      const line = value.trim().split(PYTHON_LINE_BREAKS)[0].trim();
      // Count and cut by code point, as Python does, so a cut never splits
      // a character outside the BMP (an emoji) in two.
      const chars = Array.from(line);
      return chars.length > DISPLAY_NAME_MAX
        ? `${chars
            .slice(0, DISPLAY_NAME_MAX - 3)
            .join('')
            .trimEnd()}...`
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
