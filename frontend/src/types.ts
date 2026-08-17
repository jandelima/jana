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

export type CalendarEvent = {
  id: string;
  title: string;
  description: string | null;
  starts_at: string;
  ends_at: string | null;
  recurrence: string | null;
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

export type ProgressEntry = {
  id: string;
  content: string;
  task_id: string | null;
  project_id: string | null;
  objective_id: string | null;
  created_at: string;
};
