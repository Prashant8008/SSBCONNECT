import React, { StrictMode } from 'react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import { refreshSession, hasValidToken } from '../src/services/session';
import { AuthProvider, useAuth } from '../src/contexts/AuthContext';
import api, { AIService } from '../src/services/api';

const token = (seconds = 3600) => `header.${btoa(JSON.stringify({ exp: Date.now() / 1000 + seconds }))}.signature`;
beforeEach(() => { localStorage.clear(); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

test('simultaneous refresh requests rotate only once', async () => {
  localStorage.setItem('refresh_token', 'old');
  const access = token();
  const request = vi.spyOn(axios, 'post').mockResolvedValue({ data: { access, refresh: 'new' } });
  expect(await Promise.all([refreshSession('/api'), refreshSession('/api'), refreshSession('/api')])).toEqual([access, access, access]);
  expect(request).toHaveBeenCalledTimes(1);
  expect(localStorage.getItem('refresh_token')).toBe('new');
});

test('a rejected unexpired access token triggers refresh', async () => {
  const old = token();
  localStorage.setItem('access_token', old);
  localStorage.setItem('refresh_token', 'refresh');
  const request = vi.spyOn(axios, 'post').mockResolvedValue({ data: { access: token(7200) } });
  await refreshSession('/api', old);
  expect(request).toHaveBeenCalledTimes(1);
});

test('network failures retain credentials, rejected refresh clears them', async () => {
  localStorage.setItem('refresh_token', 'refresh');
  const request = vi.spyOn(axios, 'post').mockRejectedValue(new Error('network unavailable'));
  await expect(refreshSession('/api')).rejects.toThrow();
  expect(localStorage.getItem('refresh_token')).toBe('refresh');
  request.mockRejectedValue({ isAxiosError: true, response: { status: 401 } });
  await expect(refreshSession('/api')).rejects.toBeDefined();
  expect(localStorage.getItem('refresh_token')).toBeNull();
});

test('logout during refresh cannot resurrect the session', async () => {
  localStorage.setItem('refresh_token', 'refresh');
  let complete!: (value: unknown) => void;
  vi.spyOn(axios, 'post').mockImplementation(() => new Promise(resolve => { complete = resolve; }));
  const request = refreshSession('/api');
  localStorage.clear();
  complete({ data: { access: token(), refresh: 'new' } });
  await expect(request).rejects.toThrow('Session changed');
  expect(hasValidToken()).toBe(false);
});

test('expired session is restored before protected content renders', async () => {
  localStorage.setItem('access_token', token(-60));
  localStorage.setItem('refresh_token', 'refresh');
  const request = vi.spyOn(axios, 'post').mockResolvedValue({ data: { access: token(), refresh: 'rotated' } });
  function Child() { const { isAuthenticated } = useAuth(); return <p>{isAuthenticated ? 'Signed in' : 'Signed out'}</p>; }
  render(<StrictMode><AuthProvider><Child /></AuthProvider></StrictMode>);
  await screen.findByText('Signed in');
  expect(request).toHaveBeenCalledTimes(1);
  expect(localStorage.getItem('refresh_token')).toBe('rotated');
});

test('PPDT and TAT uploads preserve FormData through Axios transformation', async () => {
  const original = api.defaults.adapter;
  const received: unknown[] = [];
  api.defaults.adapter = async config => {
    received.push(config.data);
    return { config, data: {}, status: 200, statusText: 'OK', headers: {} };
  };
  try {
    const file = new File(['image bytes'], 'story.png', { type: 'image/png' });
    await AIService.evaluatePPDT({ storyImage: file });
    await AIService.evaluateTAT({ story: 'typed story', storyImage: file });
    await waitFor(() => expect(received).toHaveLength(2));
    for (const data of received) {
      expect(data).toBeInstanceOf(FormData);
      expect((data as FormData).get('story_image')).toBe(file);
    }
  } finally { api.defaults.adapter = original; }
});
