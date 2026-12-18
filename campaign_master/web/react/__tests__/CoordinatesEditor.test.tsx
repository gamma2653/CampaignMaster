import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { CoordinatesEditor } from '../features/shared/components/CoordinatesEditor';

describe('CoordinatesEditor', () => {
  const latitude = () =>
    screen.getByLabelText(/^Latitude/) as HTMLInputElement;
  const longitude = () =>
    screen.getByLabelText(/^Longitude/) as HTMLInputElement;
  const type = (value: string) =>
    fireEvent.change(latitude(), { target: { value } });

  it('waits until focus leaves all three inputs before showing a problem', () => {
    render(<CoordinatesEditor value={null} onChange={vi.fn()} />);
    type('40');
    // Tab on to the longitude: the coordinates are still being typed
    fireEvent.blur(latitude(), { relatedTarget: longitude() });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();

    fireEvent.blur(longitude());
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Enter both a latitude and a longitude',
    );
  });

  it('shows the problem once a save is refused, without a blur', () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <CoordinatesEditor value={[10, 20]} onChange={onChange} />,
    );
    type('95');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();

    rerender(
      <CoordinatesEditor value={[10, 20]} onChange={onChange} refused />,
    );
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Latitude must be between -90 and 90',
    );
    expect(latitude()).toHaveAttribute('aria-invalid', 'true');
  });

  it('keeps showing the problem after the refusal clears, until the text is readable', () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <CoordinatesEditor value={[10, 20]} onChange={onChange} refused />,
    );
    // Refused with readable text: nothing to show
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();

    type('95');
    rerender(
      <CoordinatesEditor
        value={[10, 20]}
        onChange={onChange}
        refused={false}
      />,
    );
    type('950');
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Latitude must be between -90 and 90',
    );

    type('50');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(onChange).toHaveBeenLastCalledWith([50, 20]);
  });
});
