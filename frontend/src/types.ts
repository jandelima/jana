export type AuthStatus = {
  configured: boolean;
  authenticated: boolean;
};

export type AppliedAction = {
  id: string;
  kind: string;
  status: string;
  confidence: number;
  entity_type: string | null;
  entity_id: string | null;
  payload: Record<string, unknown>;
  reversible: boolean;
  error: string | null;
};

export type Interaction = {
  id: string;
  original_text: string;
  response_text: string | null;
  status: string;
  created_at: string;
  actions?: AppliedAction[];
  open_view?: string | null;
};

export type Task = {
  id: string;
  title: string;
  description: string | null;
  status: string;
  due_at: string | null;
  scheduled_for: string | null;
  created_at: string;
};

/**
 * Uma ocorrência concreta da agenda. Séries recorrentes não existem como linhas
 * no banco: são expandidas na leitura. Para um evento único, `id` é o próprio
 * identificador da entidade; para uma ocorrência de série, `id` é composto e o
 * cancelamento precisa dizer se afeta uma data ou a regra inteira.
 */
export type CalendarEvent = {
  id: string;
  series_id: string;
  occurrence_start: string | null;
  recurring: boolean;
  overridden: boolean;
  title: string;
  description: string | null;
  starts_at: string;
  ends_at: string | null;
  recurrence: string | null;
  rrule: string | null;
  status: string;
  created_at: string;
};

export type Project = {
  id: string;
  name: string;
  description: string | null;
  status: string;
  created_at: string;
};

export type Objective = {
  id: string;
  title: string;
  description: string | null;
  status: string;
  created_at: string;
};

/** Uma ponta de aresta de contexto. `type` é o nome da tabela do alvo. */
export type ContextRef = {
  type: "tasks" | "projects" | "objectives" | "calendar_events";
  id: string;
  role: string;
  origin: string;
  rationale: string | null;
  confidence: number;
};

export type ProgressEntry = {
  id: string;
  content: string;
  kind: string;
  // Substitui os antigos task_id/project_id/objective_id: um relato pode
  // pertencer a vários contextos ao mesmo tempo.
  contexts: ContextRef[];
  created_at: string;
};

export const linkedTo = (entry: ProgressEntry, type: ContextRef["type"], id: string) =>
  entry.contexts.some((context) => context.type === type && context.id === id);
