/**
 * Location coordinates, (latitude, longitude[, altitude]), as typed in the web
 * form. The rule is planning.coords_problem's in content/planning.py, and the
 * messages are the desktop editor's (LocationEdit): keep them in step.
 */

/** Latitudes lie within [-LATITUDE_LIMIT, LATITUDE_LIMIT]. */
export const LATITUDE_LIMIT = 90;
/** Longitudes lie within [-LONGITUDE_LIMIT, LONGITUDE_LIMIT]. */
export const LONGITUDE_LIMIT = 180;

export type Coords = [number, number] | [number, number, number];

/** What is typed in each of the three inputs. */
export type CoordsText = {
  latitude: string;
  longitude: string;
  altitude: string;
};

/** The coordinates the text reads as (null for none), or what is wrong with it. */
export type CoordsReading =
  | { coords: Coords | null; problem: null }
  | { coords: null; problem: string };

/** A plain decimal number, as Number() reads it; not '', 'Infinity' or '0x10'. */
const NUMBER_PATTERN = /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/;

export function coordsToText(coords: Coords | null | undefined): CoordsText {
  return {
    latitude: coords ? String(coords[0]) : '',
    longitude: coords ? String(coords[1]) : '',
    altitude: coords && coords.length === 3 ? String(coords[2]) : '',
  };
}

/** Whether two coordinates are the same; null and undefined are both none. */
export function sameCoords(
  a: Coords | null | undefined,
  b: Coords | null | undefined,
): boolean {
  if (!a || !b) return !a && !b;
  return a.length === b.length && a.every((value, i) => value === b[i]);
}

/** What is wrong with finite coordinates, or null (latitude and longitude ranges). */
export function coordsProblem(coords: Coords): string | null {
  const [latitude, longitude] = coords;
  if (Math.abs(latitude) > LATITUDE_LIMIT) {
    return `Latitude must be between -${LATITUDE_LIMIT} and ${LATITUDE_LIMIT}, not ${latitude}.`;
  }
  if (Math.abs(longitude) > LONGITUDE_LIMIT) {
    return `Longitude must be between -${LONGITUDE_LIMIT} and ${LONGITUDE_LIMIT}, not ${longitude}.`;
  }
  return null;
}

function readNumber(
  label: string,
  text: string,
): { value: number } | { problem: string } {
  const value = NUMBER_PATTERN.test(text) ? Number(text) : NaN;
  if (!Number.isFinite(value)) {
    return {
      problem: `${label} must be a number, such as 40.7128, not '${text}'.`,
    };
  }
  return { value };
}

/**
 * Read the three inputs. All empty is no coordinates; latitude and longitude
 * must come together; the altitude is optional. Anything else that is not a
 * full set of valid numbers is a problem, never none: saving none deletes the
 * stored coordinates, so a typo must not read as none.
 */
export function readCoords(text: CoordsText): CoordsReading {
  const latitude = text.latitude.trim();
  const longitude = text.longitude.trim();
  const altitude = text.altitude.trim();

  if (!latitude && !longitude && !altitude) {
    return { coords: null, problem: null };
  }
  if (!latitude || !longitude) {
    return {
      coords: null,
      problem:
        'Enter both a latitude and a longitude, or leave all the coordinates empty.',
    };
  }

  const parts: Array<[string, string]> = [
    ['Latitude', latitude],
    ['Longitude', longitude],
  ];
  if (altitude) parts.push(['Altitude', altitude]);

  const values: number[] = [];
  for (const [label, typed] of parts) {
    const read = readNumber(label, typed);
    if ('problem' in read) return { coords: null, problem: read.problem };
    values.push(read.value);
  }
  const coords = values as Coords;
  const problem = coordsProblem(coords);
  return problem ? { coords: null, problem } : { coords, problem: null };
}
