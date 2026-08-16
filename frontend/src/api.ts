import type { AuthStatus, Interaction, Task } from "./types";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Erro ${response.status}`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  authStatus: () => request<AuthStatus>("/api/auth/status"),
  setup: (password: string) =>
    request<void>("/api/auth/setup", {
      method: "POST",
      body: JSON.stringify({ password }),
    }),
  login: (password: string) =>
    request<void>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ password }),
    }),
  interactions: () => request<Interaction[]>("/api/interactions"),
  tasks: () => request<Task[]>("/api/tasks"),
  send: (text: string) =>
    request<Interaction>("/api/interactions", {
      method: "POST",
      body: JSON.stringify({ text, modality: "text" }),
    }),
};
