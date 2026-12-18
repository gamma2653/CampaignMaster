import { describe, it, expect, vi, beforeEach, beforeAll } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import { PREFIXES } from '../../schemas';
import type { AgentConfig } from '../../features/ai/types';

function agent(numeric: number, name: string): AgentConfig {
  return {
    obj_id: { prefix: PREFIXES.AGENT_CONFIG, numeric },
    name,
    provider_type: 'openai',
    api_key: '',
    base_url: '',
    model: 'gpt-4',
    max_tokens: 500,
    temperature: 0.7,
    is_default: false,
    is_enabled: true,
    system_prompt: '',
  };
}

const AGENTS = [agent(1, 'Agent One'), agent(2, 'Agent Two')];

const mockCreateMutate = vi.fn();
const mockUpdateMutate = vi.fn();
const mockRefetch = vi.fn();

vi.mock('../../query', () => ({
  useAgentConfig: () => ({
    data: AGENTS,
    isLoading: false,
    refetch: mockRefetch,
  }),
  useCreateAgentConfig: () => ({ mutate: mockCreateMutate, isPending: false }),
  useUpdateAgentConfig: () => ({ mutate: mockUpdateMutate, isPending: false }),
  useDeleteAgentConfig: () => ({ mutate: vi.fn(), isPending: false }),
}));

vi.mock('../../features/ai/hooks', () => ({
  useProviders: () => ({ data: [] }),
  useModels: () => ({ data: [] }),
  useTestConnection: () => ({ mutate: vi.fn(), isPending: false }),
}));

vi.mock('@tanstack/react-router', () => ({
  // Keep the route's options (its component) so the real route can be rendered.
  createFileRoute: () => (options: Record<string, unknown> = {}) => ({
    ...options,
  }),
}));

const mockMarkSaved = vi.fn();
const mockUseUnsavedChanges = vi.fn();
const mockConfirmDiscard = vi.fn();

vi.mock('../../features/shared/unsavedChanges', () => ({
  useUnsavedChanges: (current: unknown, stored: unknown) =>
    mockUseUnsavedChanges(current, stored),
  confirmDiscardUnsavedChanges: () => mockConfirmDiscard(),
}));

describe('Agent settings: unsaved changes', () => {
  // Imported after the mocks above exist, so that the route reaches them.
  let AgentSettingsPage: React.ComponentType;

  beforeAll(async () => {
    const mod = await import('../../routes/settings/agents');
    AgentSettingsPage = (
      mod.Route as unknown as { component: React.ComponentType }
    ).component;
  });

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseUnsavedChanges.mockReturnValue({
      isDirty: false,
      markSaved: mockMarkSaved,
    });
    mockConfirmDiscard.mockReturnValue(true);
  });

  const pick = (name: string) =>
    fireEvent.click(screen.getByRole('button', { name }));
  const rename = (name: string) =>
    fireEvent.change(screen.getByLabelText('Name'), {
      target: { value: name },
    });

  it('compares the agent as edited with the agent as stored', () => {
    render(<AgentSettingsPage />);
    pick('Agent One');
    rename('Renamed');

    expect(mockUseUnsavedChanges).toHaveBeenLastCalledWith(
      { ...AGENTS[0], name: 'Renamed' },
      AGENTS[0],
    );
  });

  it('asks before switching to another agent, and keeps the edits when declined', () => {
    render(<AgentSettingsPage />);
    pick('Agent One');
    rename('Renamed');

    mockConfirmDiscard.mockReturnValue(false);
    pick('Agent Two');
    expect(mockConfirmDiscard).toHaveBeenCalled();
    expect(screen.getByLabelText('Name')).toHaveValue('Renamed');

    mockConfirmDiscard.mockReturnValue(true);
    pick('Agent Two');
    expect(screen.getByLabelText('Name')).toHaveValue('Agent Two');
  });

  it('asks before adding an agent, and adds none when declined', () => {
    mockConfirmDiscard.mockReturnValue(false);
    render(<AgentSettingsPage />);

    fireEvent.click(screen.getByRole('button', { name: '+ Add' }));

    expect(mockConfirmDiscard).toHaveBeenCalled();
    expect(mockCreateMutate).not.toHaveBeenCalled();
  });

  it('marks the agent saved once the save succeeds', () => {
    render(<AgentSettingsPage />);
    pick('Agent One');
    rename('Renamed');
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    const [sent, callbacks] = mockUpdateMutate.mock.calls[0];
    expect(sent).toMatchObject({ obj_id: AGENTS[0].obj_id, name: 'Renamed' });
    expect(mockMarkSaved).not.toHaveBeenCalled();

    callbacks.onSuccess();
    expect(mockMarkSaved).toHaveBeenCalledWith({
      ...AGENTS[0],
      name: 'Renamed',
    });
    expect(mockRefetch).toHaveBeenCalled();
  });
});
