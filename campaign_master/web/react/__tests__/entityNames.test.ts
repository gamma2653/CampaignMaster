import { describe, it, expect } from 'vitest';
import {
  DISPLAY_NAME_MAX,
  entityDisplayName,
  idKey,
  planEntityNames,
} from '../entityNames';
import { PREFIXES } from '../schemas';
import type { CampaignPlan } from '../schemas';

function createPlan(overrides: Partial<CampaignPlan> = {}): CampaignPlan {
  return {
    obj_id: { prefix: PREFIXES.CAMPAIGN_PLAN, numeric: 1 },
    title: 'Curse',
    version: '1.0',
    setting: 'Fantasy',
    summary: 'A test campaign',
    storyline: [],
    storypoints: [],
    characters: [],
    locations: [],
    items: [],
    rules: [],
    objectives: [],
    ...overrides,
  };
}

describe('idKey', () => {
  it('writes an ID as prefix-number', () => {
    expect(idKey({ prefix: 'C', numeric: 3 })).toBe('C-3');
  });
});

describe('entityDisplayName', () => {
  it('uses the name, trimmed', () => {
    expect(entityDisplayName({ name: '  Grukk ' })).toBe('Grukk');
  });

  it('prefers the name over the description', () => {
    expect(
      entityDisplayName({ name: 'The Ambush', description: 'Bandits' }),
    ).toBe('The Ambush');
  });

  it('uses a title', () => {
    expect(entityDisplayName({ title: 'Curse' })).toBe('Curse');
  });

  it('uses the first line of a description', () => {
    expect(
      entityDisplayName({ description: 'Flanking grants advantage\r\nMelee' }),
    ).toBe('Flanking grants advantage');
  });

  it('ends the first line at a lone carriage return, as Python does', () => {
    expect(entityDisplayName({ description: 'Flanking\rMelee only' })).toBe(
      'Flanking',
    );
  });

  it('ends the first line at the Unicode separators Python knows', () => {
    const separators = [
      String.fromCharCode(0x2028),
      String.fromCharCode(0x2029),
      '\x1e',
      '\u0085',
    ];
    for (const sep of separators) {
      expect(entityDisplayName({ description: `Flanking${sep}Melee` })).toBe(
        'Flanking',
      );
    }
  });

  it('shortens a long description', () => {
    const name = entityDisplayName({ description: 'x'.repeat(100) });
    expect(name).toHaveLength(DISPLAY_NAME_MAX);
    expect(name.endsWith('...')).toBe(true);
  });

  it('counts characters, not UTF-16 units, when it shortens a name', () => {
    const smile = String.fromCodePoint(0x1f642);
    expect(entityDisplayName({ name: smile.repeat(70) })).toBe(
      `${smile.repeat(DISPLAY_NAME_MAX - 3)}...`,
    );
  });

  it('is empty when there is nothing to show', () => {
    expect(entityDisplayName({})).toBe('');
    expect(entityDisplayName({ description: '   ' })).toBe('');
    expect(entityDisplayName({ name: 5 })).toBe('');
  });
});

describe('planEntityNames', () => {
  it('is empty without a plan', () => {
    expect(planEntityNames(undefined).size).toBe(0);
  });

  it('names every tracked entity of a plan', () => {
    const plan = createPlan({
      characters: [
        {
          obj_id: { prefix: 'C', numeric: 1 },
          name: 'Grukk',
          role: 'NPC',
          backstory: '',
          attributes: {},
          skills: {},
          storylines: [],
          inventory: [],
        },
      ],
      rules: [
        {
          obj_id: { prefix: 'R', numeric: 2 },
          description: 'Flanking grants advantage',
          effect: '',
          components: [],
        },
        {
          obj_id: { prefix: 'R', numeric: 3 },
          description: '',
          effect: '',
          components: [],
        },
      ],
    });

    const names = planEntityNames(plan);
    expect(names.get('C-1')).toBe('Grukk');
    expect(names.get('R-2')).toBe('Flanking grants advantage');
    expect(names.has('R-3')).toBe(false);
  });
});
