/**
 * API functions for AI endpoints.
 */

import { getAuthToken } from '../../auth';
import type {
  CompletionRequest,
  CompletionResponse,
  TestConnectionRequest,
  TestConnectionResponse,
  ProviderInfo,
  ModelInfo,
} from './types';

const AI_API_BASE = '/api/ai';

/**
 * Request headers with the signed-in user's token: the AI endpoints require it.
 */
function aiHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...extra };
  const token = getAuthToken();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

/**
 * Request AI text completion.
 */
export async function requestCompletion(
  request: CompletionRequest,
): Promise<CompletionResponse> {
  const response = await fetch(`${AI_API_BASE}/complete`, {
    method: 'POST',
    headers: aiHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: 'Request failed' }));
    return {
      text: '',
      finish_reason: 'error',
      error_message: error.detail || 'Request failed',
    };
  }

  return response.json();
}

/**
 * Test connection to an AI provider.
 */
export async function testConnection(
  request: TestConnectionRequest,
): Promise<TestConnectionResponse> {
  const response = await fetch(`${AI_API_BASE}/test`, {
    method: 'POST',
    headers: aiHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: 'Request failed' }));
    return {
      success: false,
      message: error.detail || 'Request failed',
    };
  }

  return response.json();
}

/**
 * List available AI providers.
 */
export async function listProviders(): Promise<ProviderInfo[]> {
  const response = await fetch(`${AI_API_BASE}/providers`, {
    headers: aiHeaders(),
  });

  if (!response.ok) {
    throw new Error('Failed to fetch providers');
  }

  return response.json();
}

/**
 * List available models for a provider.
 */
export async function listModels(providerType: string): Promise<ModelInfo[]> {
  const response = await fetch(`${AI_API_BASE}/models/${providerType}`, {
    headers: aiHeaders(),
  });

  if (!response.ok) {
    throw new Error('Failed to fetch models');
  }

  return response.json();
}
