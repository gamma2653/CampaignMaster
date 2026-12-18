import { describe, it, expect } from 'vitest';
import {
  coordsProblem,
  coordsToText,
  readCoords,
  sameCoords,
} from '../coords';

const text = (latitude: string, longitude: string, altitude = '') => ({
  latitude,
  longitude,
  altitude,
});

describe('readCoords', () => {
  it('reads latitude and longitude, with an optional altitude', () => {
    expect(readCoords(text('40.7128', '-74.006'))).toEqual({
      coords: [40.7128, -74.006],
      problem: null,
    });
    expect(readCoords(text(' 1 ', '2', ' -3.5 '))).toEqual({
      coords: [1, 2, -3.5],
      problem: null,
    });
    expect(readCoords(text('1e1', '.5', '+2')).coords).toEqual([10, 0.5, 2]);
  });

  it('reads all three empty as no coordinates', () => {
    expect(readCoords(text('', ' ', ''))).toEqual({
      coords: null,
      problem: null,
    });
  });

  it.each([
    [text('1', ''), 'Enter both'],
    [text('', '2'), 'Enter both'],
    [text('', '', '3'), 'Enter both'],
    [text('-', '2'), "Latitude must be a number, such as 40.7128, not '-'."],
    [text('1', '2,5'), 'Longitude must be a number'],
    [text('1', '2', 'high'), 'Altitude must be a number'],
    [text('Infinity', '2'), 'Latitude must be a number'],
    [text('1', '1e999'), 'Longitude must be a number'],
    [text('0x10', '2'), 'Latitude must be a number'],
    [text('90.5', '2'), 'Latitude must be between -90 and 90, not 90.5.'],
    [text('1', '-181'), 'Longitude must be between -180 and 180, not -181.'],
  ])('reads %j as a problem, never as none', (typed, message) => {
    const reading = readCoords(typed);
    expect(reading.coords).toBeNull();
    expect(reading.problem).toContain(message);
  });

  it('accepts the limits, and any altitude', () => {
    expect(readCoords(text('-90', '180', '-11034')).coords).toEqual([
      -90, 180, -11034,
    ]);
    expect(readCoords(text('90', '-180', '99999')).problem).toBeNull();
  });
});

describe('coordsProblem', () => {
  it('is null for coordinates in range', () => {
    expect(coordsProblem([0, 0])).toBeNull();
    expect(coordsProblem([90, -180, 5])).toBeNull();
  });
});

describe('coordsToText', () => {
  it('writes each value, and nothing for a missing one', () => {
    expect(coordsToText([1.5, -2])).toEqual(text('1.5', '-2'));
    expect(coordsToText([1, 2, 3])).toEqual(text('1', '2', '3'));
    expect(coordsToText(null)).toEqual(text('', ''));
    expect(coordsToText(undefined)).toEqual(text('', ''));
  });

  it('reads back as the same coordinates', () => {
    for (const coords of [
      [40.7128, -74.006],
      [0, 0, -0.5],
    ] as const) {
      expect(readCoords(coordsToText([...coords] as never)).coords).toEqual(
        coords,
      );
    }
  });
});

describe('sameCoords', () => {
  it('compares values, and treats null and undefined as none', () => {
    expect(sameCoords([1, 2], [1, 2])).toBe(true);
    expect(sameCoords([1, 2], [1, 2, 3])).toBe(false);
    expect(sameCoords([1, 2], [1, 3])).toBe(false);
    expect(sameCoords(null, undefined)).toBe(true);
    expect(sameCoords(null, [0, 0])).toBe(false);
  });
});
