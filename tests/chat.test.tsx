import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import ChatPage from '../src/pages/ChatPage';
import { ChatService, ProfileService } from '../src/services/api';

vi.mock('../src/services/api', () => ({
  AuthService: { me: vi.fn().mockResolvedValue({ data: { id: 1, username: 'me' } }) },
  ChatService: { getConversations: vi.fn(), getMessages: vi.fn(), getMessage: vi.fn(), clearMessages: vi.fn() },
  ProfileService: { getByUsername: vi.fn() },
  ensureChatSession: vi.fn().mockResolvedValue('token'),
  getChatWebSocketUrl: () => 'ws://localhost/chat',
}));

class Socket {
  static instances: Socket[] = [];
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  close() {}
  constructor() { Socket.instances.push(this); }
}
const message = (id: number, conversation: number, body: string) => ({
  id, conversation, body, sender: { id: 2, username: 'alice' },
  created_at: new Date().toISOString(), read_by: [], image: null,
});
const response = (data: unknown) => ({ data, headers: { 'x-has-more': 'false' } });
beforeEach(() => {
  Socket.instances = [];
  vi.stubGlobal('WebSocket', Socket);
  Element.prototype.scrollIntoView = vi.fn();
  vi.mocked(ChatService.getConversations).mockResolvedValue(response([1, 2].map(id => ({
    id, title: `Room ${id}`, is_group_chat: true, participants: [], last_message: null, unread_count: 0,
  }))) as never);
  vi.mocked(ChatService.getMessages).mockImplementation(async id => response([message(id, id, `History ${id}`)]) as never);
  vi.mocked(ProfileService.getByUsername).mockRejectedValue(new Error('Private'));
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

test('clearing one conversation cannot clear another opened while the request is pending', async () => {
  let complete!: (value: unknown) => void;
  vi.mocked(ChatService.clearMessages).mockImplementation(() => new Promise(resolve => { complete = resolve; }) as never);
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  render(<MemoryRouter><ChatPage /></MemoryRouter>);
  fireEvent.click(await screen.findByText('Room 1'));
  await screen.findByText('History 1');
  fireEvent.click(screen.getByRole('button', { name: 'Clear', exact: true }));
  fireEvent.click(screen.getByText('Room 2'));
  await screen.findByText('History 2');
  await act(async () => { complete(response({})); });
  expect(screen.getByText('History 2')).toBeTruthy();
});

test('late reconnect history does not discard a message received while loading', async () => {
  render(<MemoryRouter><ChatPage /></MemoryRouter>);
  fireEvent.click(await screen.findByText('Room 1'));
  await screen.findByText('History 1');
  await waitFor(() => expect(Socket.instances.length).toBe(1));
  let complete!: (value: unknown) => void;
  vi.mocked(ChatService.getMessages).mockImplementationOnce(() => new Promise(resolve => { complete = resolve; }) as never);
  vi.mocked(ChatService.getMessage).mockResolvedValue(response(message(9, 1, 'New arrival')) as never);
  await act(async () => {
    Socket.instances[0].onopen?.();
    Socket.instances[0].onmessage?.({ data: JSON.stringify({ type: 'chat.message', message_id: 9 }) });
  });
  await screen.findByText('New arrival');
  await act(async () => { complete(response([message(1, 1, 'History 1')])); });
  expect(screen.getByText('New arrival')).toBeTruthy();
});
