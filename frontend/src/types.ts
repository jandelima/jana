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
};

export type Interaction = {
  id: string;
  original_text: string;
  response_text: string | null;
  status: string;
  created_at: string;
  actions?: AppliedAction[];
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
