import { describe, it, expect, vi, beforeEach, beforeAll } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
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
// The agents as fetched; a test replaces them to stand for a refetch.
let mockAgents = AGENTS;

const mockCreateMutate = vi.fn();
const mockUpdateMutate = vi.fn();
const mockRefetch = vi.fn();

vi.mock('../../query', () => ({
  useAgentConfig: () => ({
    data: mockAgents,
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

vi.mock('../../features/shared/unsavedChanges', async (importOriginal) => ({
  // The real comparison, which the page uses on its own.
  sameValues: (
    await importOriginal<
      typeof import('../../features/shared/unsavedChanges')
    >()
  ).sameValues,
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
    mockAgents = AGENTS;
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

  it('shows and saves a temperature of 0 as 0', () => {
    mockAgents = [{ ...AGENTS[0], temperature: 0 }];
    render(<AgentSettingsPage />);
    pick('Agent One');

    expect(screen.getByLabelText('Temperature: 0.0')).toHaveValue('0');

    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(mockUpdateMutate.mock.calls[0][0].temperature).toBe(0);
  });

  it('says why an agent was not saved or added', () => {
    const alertSpy = vi.spyOn(window, 'alert').mockImplementation(() => {});
    render(<AgentSettingsPage />);
    pick('Agent One');
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    mockUpdateMutate.mock.calls[0][1].onError(new Error('Refused'));
    expect(alertSpy).toHaveBeenCalledWith('Failed to save agent: Refused');
    expect(mockMarkSaved).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: '+ Add' }));
    mockCreateMutate.mock.calls[0][1].onError(new Error('Refused'));
    expect(alertSpy).toHaveBeenCalledWith('Failed to add agent: Refused');
    alertSpy.mockRestore();
  });

  it('keeps edits typed while the save was in flight when the agents are fetched again', () => {
    const { rerender } = render(<AgentSettingsPage />);
    pick('Agent One');
    rename('Renamed');
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    rename('Renamed again');

    act(() => {
      mockUpdateMutate.mock.calls[0][1].onSuccess();
    });
    mockAgents = [{ ...AGENTS[0], name: 'Renamed' }, AGENTS[1]];
    rerender(<AgentSettingsPage />);

    expect(screen.getByLabelText('Name')).toHaveValue('Renamed again');
  });

  it('takes the agent as fetched after a save when nothing was typed since', () => {
    const { rerender } = render(<AgentSettingsPage />);
    pick('Agent One');
    rename('Renamed');
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    act(() => {
      mockUpdateMutate.mock.calls[0][1].onSuccess();
    });
    mockAgents = [
      { ...AGENTS[0], name: 'Renamed', model: 'gpt-4o' },
      AGENTS[1],
    ];
    rerender(<AgentSettingsPage />);

    expect(screen.getByLabelText('Name')).toHaveValue('Renamed');
    expect(screen.getByLabelText('Model')).toHaveValue('gpt-4o');
  });

  it('leaves another agent alone when a save of the last one ends after it opened', () => {
    const { rerender } = render(<AgentSettingsPage />);
    pick('Agent One');
    rename('Renamed');
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    pick('Agent Two');
    rename('Two edited');

    act(() => {
      mockUpdateMutate.mock.calls[0][1].onSuccess();
    });
    expect(mockMarkSaved).not.toHaveBeenCalled();

    mockAgents = [{ ...AGENTS[0], name: 'Renamed' }, { ...AGENTS[1] }];
    rerender(<AgentSettingsPage />);

    expect(screen.getByLabelText('Name')).toHaveValue('Two edited');
  });
});
