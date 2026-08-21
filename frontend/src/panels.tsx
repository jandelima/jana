import type { ReactNode } from "react";
import { Glyph, ICONS, TITLES, type Surface } from "./core";
import { OPEN_TASK, hhmm, isToday, plural, whenLabel } from "./format";
import {
  type AppliedAction,
  type CalendarEvent,
  linkedTo,
  type Objective,
  type ProgressEntry,
  type Project,
  type Task,
} from "./types";

/** Moldura comum dos trilhos: cabeçalho com contagem e um corpo rolável. */
function Panel({ kind, count, hot, delay, expand, children }: {
  kind: Surface;
  count: number;
  hot?: boolean;
  delay: number;
  expand: (surface: Surface) => void;
  children: ReactNode;
}) {
  return (
    <section className="panel glass" style={{ animationDelay: `${delay}ms` }}>
      <header className="panel-head">
        <Glyph d={ICONS[kind]} />
        <h2>{TITLES[kind]}</h2>
        <button className="grow" onClick={() => expand(kind)}
          aria-label={`Expandir ${TITLES[kind]}`}>abrir</button>
        <span className={`count ${hot ? "hot" : ""}`}>{String(count).padStart(2, "0")}</span>
      </header>
      <div className="panel-body">{children}</div>
    </section>
  );
}

function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function AgendaPanel({ events, expand }: {
  events: CalendarEvent[];
  expand: (surface: Surface) => void;
}) {
  const now = new Date();
  const next = events
    .filter((event) => event.status === "scheduled" && new Date(event.starts_at) >= now)
    .sort((a, b) => a.starts_at.localeCompare(b.starts_at))
    .slice(0, 6);
  const today = next.filter((event) => isToday(event.starts_at)).length;

  return (
    <Panel kind="agenda" count={today} delay={0} expand={expand}>
      {next.length === 0 ? (
        <Empty>Nada à frente.<br />“Marca uma reunião amanhã às 13h.”</Empty>
      ) : (
        next.map((event) => (
          <button className="row" key={event.id} onClick={() => expand("agenda")}>
            <span className="when">{hhmm.format(new Date(event.starts_at))}</span>
            <span className="body">
              <h3>{event.title}</h3>
              <p>{whenLabel(event.starts_at)}</p>
            </span>
            <span />
          </button>
        ))
      )}
    </Panel>
  );
}

export function TasksPanel({ tasks, expand }: {
  tasks: Task[];
  expand: (surface: Surface) => void;
}) {
  const now = new Date();
  const open = tasks.filter((task) => OPEN_TASK.includes(task.status));
  const late = open.filter((task) => task.due_at && new Date(task.due_at) < now);
  // Vencidas primeiro, depois as com prazo mais próximo, depois as sem prazo.
  const shown = [...open]
    .sort((a, b) => {
      if (!a.due_at) return b.due_at ? 1 : 0;
      if (!b.due_at) return -1;
      return a.due_at.localeCompare(b.due_at);
    })
    .slice(0, 6);

  return (
    <Panel kind="tarefas" count={open.length} hot={late.length > 0} delay={70} expand={expand}>
      {shown.length === 0 ? (
        <Empty>Nenhuma tarefa aberta.<br />“Preciso revisar o artigo até sexta.”</Empty>
      ) : (
        shown.map((task) => {
          const overdue = Boolean(task.due_at && new Date(task.due_at) < now);
          return (
            <button className="row" key={task.id} onClick={() => expand("tarefas")}>
              <span className={`when ${overdue ? "late" : task.due_at ? "" : "mute"}`}>
                {task.due_at ? whenLabel(task.due_at) : "—"}
              </span>
              <span className="body">
                <h3>{task.title}</h3>
                <p>{task.status.replace("_", " ")}</p>
              </span>
              <span />
            </button>
          );
        })
      )}
    </Panel>
  );
}

export function ProjectsPanel({ projects, progress, expand }: {
  projects: Project[];
  progress: ProgressEntry[];
  expand: (surface: Surface) => void;
}) {
  const active = projects.filter((project) => project.status === "active").slice(0, 6);
  const busiest = Math.max(
    1,
    ...active.map(
      (project) => progress.filter((item) => linkedTo(item, "projects", project.id)).length,
    ),
  );

  return (
    <Panel kind="projetos" count={active.length} delay={140} expand={expand}>
      {active.length === 0 ? (
        <Empty>Nenhum projeto ativo.<br />Projetos nascem da conversa.</Empty>
      ) : (
        active.map((project) => {
          const count = progress.filter((item) => linkedTo(item, "projects", project.id)).length;
          return (
            <button className="row" key={project.id} onClick={() => expand("projetos")}>
              <span className="bar" aria-hidden="true">
                <i style={{ width: `${Math.round((count / busiest) * 100)}%` }} />
              </span>
              <span className="body">
                <h3>{project.name}</h3>
                <p>{plural(count, "registro", "registros")}</p>
              </span>
              <span />
            </button>
          );
        })
      )}
    </Panel>
  );
}

export function ObjectivesPanel({ objectives, expand }: {
  objectives: Objective[];
  expand: (surface: Surface) => void;
}) {
  const active = objectives.filter((objective) => objective.status === "active").slice(0, 6);

  return (
    <Panel kind="objetivos" count={active.length} delay={210} expand={expand}>
      {active.length === 0 ? (
        <Empty>Nenhum objetivo.<br />“Meu objetivo é publicar um paper.”</Empty>
      ) : (
        active.map((objective) => (
          <button className="row" key={objective.id} onClick={() => expand("objetivos")}>
            <span className="when mute">◇</span>
            <span className="body">
              <h3>{objective.title}</h3>
              <p>{objective.description || "sem descrição"}</p>
            </span>
            <span />
          </button>
        ))
      )}
    </Panel>
  );
}

/* ── Recibos das ações ────────────────────────────────────────────────────── */

const MARK: Record<string, string> = {
  applied: "✓",
  deduplicated: "=",
  proposed: "?",
  needs_input: "!",
  failed: "×",
  undone: "↺",
  ignored: "·",
};

function receiptNote(action: AppliedAction) {
  if (action.status === "needs_input") return `Falta ${action.error}.`;
  if (action.error) return action.error;
  return {
    applied: "Feito.",
    proposed: "Aguardando você.",
    deduplicated: "Já existia — não dupliquei.",
    undone: "Desfeito.",
    failed: "Não consegui aplicar.",
  }[action.status] ?? action.status;
}

export function Receipts({ actions, mutate }: {
  actions: AppliedAction[];
  mutate: (kind: "confirm" | "undo", id: string) => void;
}) {
  const shown = actions.filter((item) => !["no_action", "invalid_action"].includes(item.kind));
  if (!shown.length) return null;

  return (
    <div className="receipts">
      {shown.map((action, index) => {
        const payload = action.payload as Record<string, unknown>;
        const label = String(payload.title ?? payload.content ?? action.kind).slice(0, 120);
        return (
          <div className={`receipt glass ${action.status}`} key={action.id}
            style={{ animationDelay: `${index * 60}ms` }}>
            <i>{MARK[action.status] ?? "·"}</i>
            <div>
              <strong>{label}</strong>
              <small>{receiptNote(action)}</small>
            </div>
            <nav>
              {action.status === "proposed" && (
                <button className="key" onClick={() => mutate("confirm", action.id)}>
                  Confirmar
                </button>
              )}
              {action.reversible && (
                <button onClick={() => mutate("undo", action.id)}>Desfazer</button>
              )}
            </nav>
          </div>
        );
      })}
    </div>
  );
}
