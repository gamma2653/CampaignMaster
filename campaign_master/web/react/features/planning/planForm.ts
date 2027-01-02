/**
 * The campaign plan as the plan page's form holds it, and the way to and from
 * the API's shape.
 *
 * The form edits a character's attributes and skills and an item's properties
 * as lists of name and value, and an objective's prerequisites as text (O-1).
 * The API has objects and IDs there, and refuses the form's shape.
 */
import { entityDisplayName, idKey } from '../../entityNames';
import { PREFIXES } from '../../schemas';
import type {
  AnyID,
  CampaignPlan,
  Character,
  Item,
  Objective,
  ObjectiveID,
} from '../../schemas';

export interface NameValue<T> {
  name: string;
  value: T;
}

export type CharacterFormValues = Omit<Character, 'attributes' | 'skills'> & {
  attributes: NameValue<number>[];
  skills: NameValue<number>[];
};

export type ItemFormValues = Omit<Item, 'properties'> & {
  properties: NameValue<string>[];
};

export type ObjectiveFormValues = Omit<Objective, 'prerequisites'> & {
  prerequisites: string[];
};

export type PlanFormValues = Omit<
  CampaignPlan,
  'characters' | 'items' | 'objectives'
> & {
  characters: CharacterFormValues[];
  items: ItemFormValues[];
  objectives: ObjectiveFormValues[];
};

/** The plan's lists of records, each with an ID of its own. */
export const PLAN_COLLECTIONS = [
  'storypoints',
  'storyline',
  'characters',
  'locations',
  'items',
  'rules',
  'objectives',
] as const;

function toPairs<T>(record: Record<string, T> | undefined): NameValue<T>[] {
  return Object.entries(record ?? {}).map(([name, value]) => ({ name, value }));
}

function toRecord<T>(pairs: NameValue<T>[]): Record<string, T> {
  return Object.fromEntries(pairs.map(({ name, value }) => [name, value]));
}

// The objective a typed prerequisite names, or null when it names none.
function readObjectiveID(text: string): ObjectiveID | null {
  const match = /^O-(\d+)$/i.exec(text.trim());
  const numeric = match ? parseInt(match[1], 10) : 0;
  return numeric > 0 ? { prefix: PREFIXES.OBJECTIVE, numeric } : null;
}

/** A plan from the API, as the form holds it. */
export function planToForm(plan: CampaignPlan): PlanFormValues {
  return {
    ...plan,
    characters: plan.characters.map((character) => ({
      ...character,
      attributes: toPairs(character.attributes),
      skills: toPairs(character.skills),
    })),
    items: plan.items.map((item) => ({
      ...item,
      properties: toPairs(item.properties),
    })),
    objectives: plan.objectives.map((objective) => ({
      ...objective,
      prerequisites: (objective.prerequisites ?? []).map(idKey),
    })),
  };
}

/**
 * What the form holds, as the API takes it. Blank prerequisite rows are left
 * out. Check planFormProblem first: what it reports would be lost here.
 */
export function formToPlan(form: PlanFormValues): CampaignPlan {
  return {
    ...form,
    characters: form.characters.map((character) => ({
      ...character,
      attributes: toRecord(character.attributes),
      skills: toRecord(character.skills),
    })),
    items: form.items.map((item) => ({
      ...item,
      properties: toRecord(item.properties),
    })),
    objectives: form.objectives.map((objective) => ({
      ...objective,
      prerequisites: objective.prerequisites
        .map(readObjectiveID)
        .filter((id): id is ObjectiveID => id !== null),
    })),
  };
}

function firstRepeated(texts: string[]): string | null {
  const seen = new Set<string>();
  for (const text of texts) {
    if (seen.has(text)) return text;
    seen.add(text);
  }
  return null;
}

/**
 * What in the form could not be saved as entered, or null: two attributes,
 * skills or properties of one name (only the last would be kept), a
 * prerequisite that is not an objective's ID, or a prerequisite or inventory
 * item listed twice (the server stores each link once).
 */
export function planFormProblem(form: PlanFormValues): string | null {
  const lists: Array<[string, string, NameValue<unknown>[]]> = [];
  form.characters.forEach((character, i) => {
    const owner = `Character ${entityDisplayName(character) || i + 1}`;
    lists.push([owner, 'attributes', character.attributes]);
    lists.push([owner, 'skills', character.skills]);
  });
  form.items.forEach((item, i) => {
    const owner = `Item ${entityDisplayName(item) || i + 1}`;
    lists.push([owner, 'properties', item.properties]);
  });
  for (const [owner, kind, pairs] of lists) {
    const name = firstRepeated(pairs.map((pair) => pair.name));
    if (name !== null) return `${owner} has two ${kind} named "${name}".`;
  }
  for (const [i, character] of form.characters.entries()) {
    // A numeric of 0 is a row not filled in yet: it names no item.
    const items = character.inventory.filter((id) => id.numeric !== 0);
    const item = firstRepeated(items.map(idKey));
    if (item !== null) {
      const owner = `Character ${entityDisplayName(character) || i + 1}`;
      return `${owner} has ${item} twice in the inventory.`;
    }
  }
  for (const [i, objective] of form.objectives.entries()) {
    const owner = `Objective ${entityDisplayName(objective) || i + 1}`;
    const named: string[] = [];
    for (const text of objective.prerequisites) {
      if (!text.trim()) continue;
      const id = readObjectiveID(text);
      if (!id) {
        return `${owner} has the prerequisite "${text}", which is not an objective ID such as O-1.`;
      }
      named.push(idKey(id));
    }
    const repeated = firstRepeated(named);
    if (repeated !== null) {
      return `${owner} has the prerequisite ${repeated} twice.`;
    }
  }
  return null;
}

interface Member {
  obj_id: AnyID;
  segments?: Member[];
}

// `held` with the IDs its members were saved under. Members are only ever
// added at the end, so held[i] is still the member sent as sent[i].
function adoptIds(held: Member[], sent: Member[], saved: Member[]): Member[] {
  const savedByKey = new Map(saved.map((m) => [idKey(m.obj_id), m]));
  const sentKeys = new Set(sent.map((m) => idKey(m.obj_id)));
  // The server numbers new members in the order they were sent, but does not
  // promise to list them in that order.
  const created = saved
    .filter((m) => !sentKeys.has(idKey(m.obj_id)))
    .sort((a, b) => a.obj_id.numeric - b.obj_id.numeric);

  let changed = false;
  const adopted = held.map((member, i) => {
    if (i >= sent.length) return member;
    const match = savedByKey.get(idKey(sent[i].obj_id)) ?? created.shift();
    if (!match) return member;
    let next = member;
    if (idKey(member.obj_id) !== idKey(match.obj_id)) {
      next = { ...next, obj_id: match.obj_id };
    }
    if (member.segments) {
      const segments = adoptIds(
        member.segments,
        sent[i].segments ?? [],
        match.segments ?? [],
      );
      if (segments !== member.segments) next = { ...next, segments };
    }
    if (next !== member) changed = true;
    return next;
  });
  return changed ? adopted : held;
}

/**
 * What the form holds, with the new members of `sent` under the IDs they were
 * saved with. Left with their placeholder (numeric 0), the next save would
 * create every one of them again.
 *
 * @param held What the form holds now; it may have changed since the save
 *   started. A list in which no ID changes is returned as it is.
 * @param sent What the form held when the save started.
 * @param saved The plan as the server returned it.
 */
export function adoptSavedIds(
  held: PlanFormValues,
  sent: PlanFormValues,
  saved: CampaignPlan,
): PlanFormValues {
  const adopted = { ...held };
  for (const key of PLAN_COLLECTIONS) {
    Object.assign(adopted, {
      [key]: adoptIds(
        held[key] as Member[],
        sent[key] as Member[],
        (saved[key] ?? []) as Member[],
      ),
    });
  }
  return adopted;
}
