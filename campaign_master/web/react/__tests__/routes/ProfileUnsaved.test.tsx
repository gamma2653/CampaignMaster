import { describe, it, expect, vi, beforeEach, beforeAll } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import React from 'react';

const USER = {
  username: 'gm',
  email: 'gm@example.com',
  full_name: 'Game Master',
  proto_user_id: 1,
  profile_picture: null,
};

const mockUpdateProfile = vi.fn();

vi.mock('../../auth', () => ({
  useCurrentUser: () => ({ data: USER, isLoading: false }),
  useUpdateProfile: () => ({ mutate: mockUpdateProfile, isPending: false }),
  useChangePassword: () => ({ mutate: vi.fn(), isPending: false }),
  useUploadProfilePicture: () => ({ mutate: vi.fn(), isPending: false }),
  useAuthenticatedImage: () => null,
}));

vi.mock('@tanstack/react-router', () => ({
  // Keep the route's options (its component) so the real route can be rendered.
  createFileRoute: () => (options: Record<string, unknown> = {}) => ({
    ...options,
  }),
}));

const mockMarkSaved = vi.fn();
const mockUseUnsavedChanges = vi.fn();

vi.mock('../../features/shared/unsavedChanges', async (importOriginal) => ({
  // The real comparison, which the page uses on its own.
  sameValues: (
    await importOriginal<
      typeof import('../../features/shared/unsavedChanges')
    >()
  ).sameValues,
  useUnsavedChanges: (current: unknown, stored: unknown) =>
    mockUseUnsavedChanges(current, stored),
}));

const NO_PASSWORDS = {
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
};
const STORED = {
  profile: { username: 'gm', email: 'gm@example.com', fullName: 'Game Master' },
  passwords: NO_PASSWORDS,
};

describe('Profile page: unsaved changes', () => {
  // Imported after the mocks above exist, so that the route reaches them.
  let ProfilePage: React.ComponentType;

  beforeAll(async () => {
    const mod = await import('../../routes/profile');
    ProfilePage = (mod.Route as unknown as { component: React.ComponentType })
      .component;
  });

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseUnsavedChanges.mockReturnValue({
      isDirty: false,
      markSaved: mockMarkSaved,
    });
  });

  const passwordInputs = (container: HTMLElement) =>
    container.querySelectorAll('input[type="password"]');

  it('compares the account fields and typed passwords with what is stored', () => {
    const { container } = render(<ProfilePage />);
    expect(mockUseUnsavedChanges).toHaveBeenLastCalledWith(STORED, STORED);

    fireEvent.change(screen.getByDisplayValue('gm'), {
      target: { value: 'dm' },
    });
    fireEvent.change(passwordInputs(container)[0], {
      target: { value: 'secret' },
    });

    expect(mockUseUnsavedChanges).toHaveBeenLastCalledWith(
      {
        profile: { ...STORED.profile, username: 'dm' },
        passwords: { ...NO_PASSWORDS, currentPassword: 'secret' },
      },
      STORED,
    );
  });

  it('marks the account fields saved, but not a typed password, once the save succeeds', () => {
    const { container } = render(<ProfilePage />);
    fireEvent.change(screen.getByDisplayValue('gm'), {
      target: { value: 'dm' },
    });
    fireEvent.change(passwordInputs(container)[0], {
      target: { value: 'secret' },
    });
    fireEvent.submit(
      screen.getByRole('button', { name: 'Save Changes' }).closest('form')!,
    );

    const [sent, callbacks] = mockUpdateProfile.mock.calls[0];
    expect(sent).toEqual({
      username: 'dm',
      email: 'gm@example.com',
      full_name: 'Game Master',
    });
    expect(mockMarkSaved).not.toHaveBeenCalled();

    act(() => {
      callbacks.onSuccess();
    });
    expect(mockMarkSaved).toHaveBeenCalledWith({
      profile: { ...STORED.profile, username: 'dm' },
      passwords: NO_PASSWORDS,
    });
  });

  const saveButton = () => screen.getByRole('button', { name: 'Save Changes' });

  it('sends an emptied full name as empty, which null would leave unchanged', () => {
    render(<ProfilePage />);
    fireEvent.change(screen.getByDisplayValue('Game Master'), {
      target: { value: '' },
    });
    fireEvent.submit(saveButton().closest('form')!);

    expect(mockUpdateProfile.mock.calls[0][0].full_name).toBe('');
  });

  it('disables Save once the save succeeds with nothing typed since', () => {
    render(<ProfilePage />);
    fireEvent.change(screen.getByDisplayValue('gm'), {
      target: { value: 'dm' },
    });
    fireEvent.submit(saveButton().closest('form')!);

    act(() => {
      mockUpdateProfile.mock.calls[0][1].onSuccess();
    });
    expect(saveButton()).toBeDisabled();
  });

  it('keeps Save enabled for a field edited while the save was in flight', () => {
    render(<ProfilePage />);
    fireEvent.change(screen.getByDisplayValue('gm'), {
      target: { value: 'dm' },
    });
    fireEvent.submit(saveButton().closest('form')!);
    fireEvent.change(screen.getByDisplayValue('dm'), {
      target: { value: 'dmx' },
    });

    act(() => {
      mockUpdateProfile.mock.calls[0][1].onSuccess();
    });
    expect(saveButton()).toBeEnabled();
  });
});
