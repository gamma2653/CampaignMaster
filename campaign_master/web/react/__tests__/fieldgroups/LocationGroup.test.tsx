import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import { PREFIXES } from '../../schemas';

// Mock field values and handlers
const mockFieldHandlers: Record<string, ReturnType<typeof vi.fn>> = {};
// The validators each field was given, by field name
const mockFieldValidators: Record<
  string,
  { onSubmit?: () => string | undefined } | undefined
> = {};
const mockFieldValues: Record<string, unknown> = {
  obj_id: { prefix: PREFIXES.LOCATION, numeric: 1 },
  name: 'Test Location',
  description: 'Test Location Description',
  coords: [10, 20],
};
// The errors each field holds (field.state.meta.errors), by field name
const mockFieldErrors: Record<string, unknown[]> = {};

// Mock the context
vi.mock('../../features/shared/components/ctx', () => ({
  withFieldGroup: ({
    defaultValues,
    render: renderFn,
  }: {
    defaultValues: Record<string, unknown>;
    render: (props: { group: unknown }) => React.ReactNode;
  }) => {
    return function MockFieldGroup() {
      const mockGroup = {
        state: { values: mockFieldValues },
        AppField: ({
          children,
          name,
          validators,
        }: {
          children: (field: unknown) => React.ReactNode;
          name: string;
          validators?: { onSubmit?: () => string | undefined };
        }) => {
          mockFieldValidators[name] = validators;
          if (!mockFieldHandlers[name]) {
            mockFieldHandlers[name] = vi.fn();
          }

          const getValue = () => {
            // Handle nested array access like 'coords[0]'
            if (name.includes('[')) {
              const match = name.match(/(\w+)\[(\d+)\]/);
              if (match) {
                const [, arrayName, index] = match;
                const arr = mockFieldValues[arrayName] as unknown[];
                if (arr) {
                  return arr[parseInt(index)];
                }
              }
            }
            return mockFieldValues[name] ?? defaultValues[name];
          };

          const mockField = {
            state: {
              value: getValue(),
              meta: { errors: mockFieldErrors[name] ?? [] },
            },
            handleChange: mockFieldHandlers[name],
            IDDisplayField: () => (
              <span data-testid="id-display">
                ID:{' '}
                {
                  (
                    mockFieldValues.obj_id as {
                      prefix: string;
                      numeric: number;
                    }
                  ).prefix
                }
                -
                {
                  (
                    mockFieldValues.obj_id as {
                      prefix: string;
                      numeric: number;
                    }
                  ).numeric
                }
              </span>
            ),
            TextField: ({ label }: { label: string }) => (
              <div>
                <label>{label}:</label>
                <input
                  type="text"
                  value={String(getValue() ?? '')}
                  onChange={(e) => mockFieldHandlers[name](e.target.value)}
                  data-testid={`text-field-${name}`}
                />
              </div>
            ),
            TextAreaField: ({ label }: { label: string }) => (
              <div>
                <label>{label}:</label>
                <textarea
                  value={String(getValue() ?? '')}
                  onChange={(e) => mockFieldHandlers[name](e.target.value)}
                  data-testid={`textarea-field-${name}`}
                />
              </div>
            ),
            NumberField: ({ label }: { label: string }) => (
              <div>
                <label>{label}:</label>
                <input
                  type="number"
                  value={Number(getValue() ?? 0)}
                  onChange={(e) =>
                    mockFieldHandlers[name](Number(e.target.value))
                  }
                  data-testid={`number-field-${name}`}
                />
              </div>
            ),
            AITextField: ({ label }: { label: string }) => (
              <div>
                <label>{label}:</label>
                <input
                  type="text"
                  value={String(getValue() ?? '')}
                  onChange={(e) => mockFieldHandlers[name](e.target.value)}
                  data-testid={`text-field-${name}`}
                />
              </div>
            ),
            AITextAreaField: ({ label }: { label: string }) => (
              <div>
                <label>{label}:</label>
                <textarea
                  value={String(getValue() ?? '')}
                  onChange={(e) => mockFieldHandlers[name](e.target.value)}
                  data-testid={`textarea-field-${name}`}
                />
              </div>
            ),
          };
          return <>{children(mockField)}</>;
        },
      };
      return <>{renderFn({ group: mockGroup })}</>;
    };
  },
  useFieldContext: () => ({}),
  useFormContext: () => ({}),
}));

// Mock ObjectIDGroup
vi.mock('../../features/shared/components/fieldgroups/ObjectIDGroup', () => ({
  ObjectIDGroup: () => <div>ObjectIDGroup Mock</div>,
}));

// Import after mocking
import {
  LocationGroup,
  defaultValues,
} from '../../features/shared/components/fieldgroups/LocationGroup';

describe('LocationGroup', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockFieldValues.obj_id = { prefix: PREFIXES.LOCATION, numeric: 1 };
    mockFieldValues.name = 'Test Location';
    mockFieldValues.description = 'Test Location Description';
    mockFieldValues.coords = [10, 20];
    Object.keys(mockFieldHandlers).forEach(
      (key) => delete mockFieldHandlers[key],
    );
    Object.keys(mockFieldErrors).forEach(
      (key) => delete mockFieldErrors[key],
    );
  });

  describe('defaultValues', () => {
    it('should have correct default prefix', () => {
      expect(defaultValues.obj_id.prefix).toBe(PREFIXES.LOCATION);
    });

    it('should have zero as default numeric', () => {
      expect(defaultValues.obj_id.numeric).toBe(0);
    });

    it('should have empty strings for text fields', () => {
      expect(defaultValues.name).toBe('');
      expect(defaultValues.description).toBe('');
    });

    it('should start a new location without coordinates', () => {
      expect(defaultValues.coords).toBeNull();
    });
  });

  describe('rendering', () => {
    it('should render ID display field', () => {
      render(<LocationGroup />);
      expect(screen.getByTestId('id-display')).toBeInTheDocument();
      expect(screen.getByText(/L-1/)).toBeInTheDocument();
    });

    it('should render location name field', () => {
      render(<LocationGroup />);
      expect(screen.getByText('Location Name:')).toBeInTheDocument();
    });

    it('should render location description field', () => {
      render(<LocationGroup />);
      expect(screen.getByText('Location Description:')).toBeInTheDocument();
    });

    it('should render Coordinates section header', () => {
      render(<LocationGroup />);
      expect(
        screen.getByRole('heading', { name: 'Coordinates' }),
      ).toBeInTheDocument();
    });

    it('should render latitude and longitude fields', () => {
      render(<LocationGroup />);
      expect(screen.getByText('Latitude:')).toBeInTheDocument();
      expect(screen.getByText('Longitude:')).toBeInTheDocument();
    });
  });

  describe('coordinates editor', () => {
    const input = (label: RegExp) =>
      screen.getByLabelText(label) as HTMLInputElement;
    const type = (label: RegExp, value: string) =>
      fireEvent.change(input(label), { target: { value } });
    const saved = () => mockFieldHandlers['coords'];

    it('shows the stored coordinates, and an empty altitude for 2D ones', () => {
      render(<LocationGroup />);
      expect(input(/^Latitude/).value).toBe('10');
      expect(input(/^Longitude/).value).toBe('20');
      expect(input(/^Altitude/).value).toBe('');
    });

    it('always offers the altitude, so it can be added', () => {
      render(<LocationGroup />);
      type(/^Altitude/, '100');
      expect(saved()).toHaveBeenLastCalledWith([10, 20, 100]);
    });

    it('removes the altitude when it is emptied', () => {
      mockFieldValues.coords = [10, 20, 100];
      render(<LocationGroup />);
      expect(input(/^Altitude/).value).toBe('100');
      type(/^Altitude/, '');
      expect(saved()).toHaveBeenLastCalledWith([10, 20]);
    });

    it('clears the coordinates when all three are emptied', () => {
      render(<LocationGroup />);
      type(/^Latitude/, '');
      type(/^Longitude/, ' ');
      expect(saved()).toHaveBeenLastCalledWith(null);
    });

    it('shows empty fields for a location without coordinates', () => {
      mockFieldValues.coords = null;
      render(<LocationGroup />);
      expect(input(/^Latitude/).value).toBe('');
      type(/^Latitude/, '1.5');
      type(/^Longitude/, '-2');
      expect(saved()).toHaveBeenLastCalledWith([1.5, -2]);
    });

    it.each([
      ['-', 'Latitude must be a number'],
      ['abc', 'Latitude must be a number'],
      ['1e999', 'Latitude must be a number'],
      ['95', 'Latitude must be between -90 and 90'],
    ])(
      'keeps the stored value and refuses the save for %j',
      (typed, message) => {
        render(<LocationGroup />);
        type(/^Latitude/, typed);

        expect(saved()).toHaveBeenLastCalledWith([10, 20]);
        expect(mockFieldValidators['coords']?.onSubmit?.()).toContain(
          message,
        );
        expect(screen.queryByRole('alert')).not.toBeInTheDocument();

        fireEvent.blur(input(/^Latitude/));
        expect(screen.getByRole('alert')).toHaveTextContent(message);
        expect(input(/^Latitude/)).toHaveAttribute('aria-invalid', 'true');

        type(/^Latitude/, '12');
        expect(saved()).toHaveBeenLastCalledWith([12, 20]);
        expect(mockFieldValidators['coords']?.onSubmit?.()).toBeUndefined();
        expect(screen.queryByRole('alert')).not.toBeInTheDocument();
      },
    );

    it('shows the problem without a blur once a save is refused', () => {
      mockFieldErrors['coords'] = ['refused'];
      render(<LocationGroup />);
      expect(screen.queryByRole('alert')).not.toBeInTheDocument();
      type(/^Latitude/, '95');
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Latitude must be between -90 and 90',
      );
    });

    it('asks for both latitude and longitude', () => {
      render(<LocationGroup />);
      type(/^Longitude/, '');
      fireEvent.blur(input(/^Longitude/));
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Enter both a latitude and a longitude',
      );
      expect(saved()).toHaveBeenLastCalledWith([10, 20]);
    });
  });
});
