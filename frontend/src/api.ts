import type {
  AuthStatus,
  CalendarEvent,
  Interaction,
  Objective,
  ProgressEntry,
  Project,
  Task,
} from "./types";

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
  events: () => request<CalendarEvent[]>("/api/events"),
  projects: () => request<Project[]>("/api/projects"),
  objectives: () => request<Objective[]>("/api/objectives"),
  progress: () => request<ProgressEntry[]>("/api/progress"),
  send: (text: string) =>
    request<Interaction>("/api/interactions", {
      method: "POST",
      body: JSON.stringify({ text, modality: "text" }),
    }),
  // Cancela uma única data da série, sem desfazer a regra.
  cancelOccurrence: (seriesId: string, occurrenceStart: string) =>
    request<{ action: unknown }>(
      `/api/events/${seriesId}/occurrences/${encodeURIComponent(occurrenceStart)}/cancel`,
      { method: "POST" },
    ),
  patchEntity: (type: string, id: string, values: Record<string, unknown>) =>
    request<{ action: unknown }>(`/api/entities/${type}/${id}`, {
      method: "PATCH",
      body: JSON.stringify(values),
    }),
  confirmAction: (id: string) =>
    request<{ action: unknown }>(`/api/actions/${id}/confirm`, { method: "POST" }),
  undoAction: (id: string) =>
    request<{ action: unknown }>(`/api/actions/${id}/undo`, { method: "POST" }),
  sendVoice: async (blob: Blob) => {
    const data = new FormData();
    data.append("audio", blob, "fala.wav");
    const response = await fetch("/api/voice/interactions", {
      method: "POST",
      credentials: "include",
      body: data,
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(body?.detail ?? `Erro ${response.status}`);
    }
    return response.json() as Promise<Interaction>;
  },
  speech: async (interactionId: string) => {
    const response = await fetch(`/api/interactions/${interactionId}/speech`, {
      method: "POST",
      credentials: "include",
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(body?.detail ?? `Erro ${response.status}`);
    }
    return response.blob();
  },
};
