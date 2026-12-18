import { useEffect, useId, useState } from 'react';
import {
  Coords,
  CoordsText,
  coordsToText,
  readCoords,
  sameCoords,
} from '../../../coords';

const INPUTS: Array<[keyof CoordsText, string, string]> = [
  ['latitude', 'Latitude', 'e.g. 40.7128'],
  ['longitude', 'Longitude', 'e.g. -74.0060'],
  ['altitude', 'Altitude (optional)', 'e.g. 10.0'],
];

/**
 * Latitude, longitude and an optional altitude, typed as text so that an
 * emptied or half-typed field is never read as 0.
 *
 * - Typing valid coordinates calls onChange with them; emptying the altitude
 *   drops it, and emptying all three gives null (no coordinates).
 * - While the text cannot be read, onChange is given the current value again
 *   (the form keeps the last readable coordinates) and onProblemChange the
 *   message, which is shown once focus leaves the inputs.
 * - refused is true once the form has refused a save for these coordinates.
 *   From then on the message is shown even while focus is still in the
 *   inputs (a save by Enter), so a refused save always says why.
 */
export function CoordinatesEditor({
  value,
  onChange,
  onProblemChange,
  refused = false,
}: {
  value: Coords | null | undefined;
  onChange: (coords: Coords | null | undefined) => void;
  onProblemChange?: (problem: string | null) => void;
  refused?: boolean;
}) {
  const id = useId();
  const [text, setText] = useState<CoordsText>(() => coordsToText(value));
  const [lastValue, setLastValue] = useState(value);
  const [touched, setTouched] = useState(false);
  if (refused && !touched) setTouched(true);

  // A value set from outside (a reset, a reload) replaces what is typed,
  // unless it is what the typing already reads as.
  if (!sameCoords(lastValue, value)) {
    setLastValue(value);
    const typed = readCoords(text);
    if (typed.problem !== null || !sameCoords(typed.coords, value)) {
      setText(coordsToText(value));
    }
  }

  const problem = readCoords(text).problem;
  useEffect(() => {
    onProblemChange?.(problem);
  }, [problem, onProblemChange]);

  const update = (part: keyof CoordsText, typed: string) => {
    const next = { ...text, [part]: typed };
    setText(next);
    const reading = readCoords(next);
    onProblemChange?.(reading.problem);
    // Called even with a problem, so the form runs its change validation and
    // forgets a refused save once the text is edited.
    onChange(reading.problem === null ? reading.coords : value);
  };

  const shownProblem = touched ? problem : null;
  const problemId = `${id}-problem`;
  return (
    <div
      className="flex flex-col"
      onBlur={(e) => {
        // Moving between the three inputs is not leaving them
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
          setTouched(true);
        }
      }}
    >
      {INPUTS.map(([part, label, placeholder]) => (
        <div key={part} className="flex flex-row">
          <label htmlFor={`${id}-${part}`} className="p-2 font-bold">
            {label}:
          </label>
          <input
            id={`${id}-${part}`}
            type="text"
            inputMode="decimal"
            className="flex-1"
            placeholder={placeholder}
            value={text[part]}
            aria-invalid={shownProblem !== null ? true : undefined}
            aria-describedby={shownProblem !== null ? problemId : undefined}
            onChange={(e) => update(part, e.target.value)}
          />
        </div>
      ))}
      <p className="p-2 text-sm text-gray-500">
        Leave all three empty for no coordinates.
      </p>
      {shownProblem !== null && (
        <p id={problemId} role="alert" className="p-2 text-sm text-red-400">
          {shownProblem}
        </p>
      )}
    </div>
  );
}
