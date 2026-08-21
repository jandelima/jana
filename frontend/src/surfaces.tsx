import { useEffect, useMemo, useRef } from "react";
import { OPEN_TASK, hhmm, longDay, plural, whenLabel } from "./format";
import {
  type CalendarEvent,
  type Interaction,
  linkedTo,
  type Objective,
  type ProgressEntry,
  type Project,
  type Task,
} from "./types";

function Nothing({ text, hint }: { text: string; hint?: string }) {
  return (
    <div className="nothing">
      <p>{text}</p>
      {hint && <small>{hint}</small>}
    </div>
  );
}

const stagger = (index: number) => ({ animationDelay: `${Math.min(index * 35, 350)}ms` });

export function AgendaSurface({ events, cancel }: {
  events: CalendarEvent[];
  cancel: (event: CalendarEvent) => void;
}) {
  const groups = useMemo(() => {
    const map = new Map<string, CalendarEvent[]>();
    for (const event of [...events].sort((a, b) => a.starts_at.localeCompare(b.starts_at))) {
      const key = longDay.format(new Date(event.starts_at));
      map.set(key, [...(map.get(key) ?? []), event]);
    }
    return [...map.entries()];
  }, [events]);

  if (!groups.length) {
    return <Nothing text="Sua agenda está vazia." hint="“Marca uma reunião amanhã às 13h.”" />;
  }

  let index = 0;
  return (
    <>
      {groups.map(([day, items]) => (
        <section key={day}>
          <p className="daymark">{day}</p>
          <div className="list">
            {items.map((event) => (
              <div className={`item ${event.status === "cancelled" ? "off" : ""}`} key={event.id}
                style={stagger(index++)}>
                <time>{hhmm.format(new Date(event.starts_at))}</time>
                <div>
                  <h3>{event.title}</h3>
                  <p>
                    {[
                      event.description,
                      // Só aparece quando existe regra de verdade por trás.
                      event.recurring ? `repete ${event.recurrence}` : null,
                    ]
                      .filter(Boolean)
                      .join(" · ") || "Compromisso"}
                  </p>
                </div>
                {event.status === "scheduled" ? (
                  <button className="drop" onClick={() => cancel(event)}
                    title={event.recurring ? "Cancela apenas esta data" : "Cancela o compromisso"}>
                    {event.recurring ? "Cancelar esta" : "Cancelar"}
                  </button>
                ) : (
                  <span className="pill">{event.status}</span>
                )}
              </div>
            ))}
          </div>
        </section>
      ))}
    </>
  );
}

export function TasksSurface({ tasks, complete }: {
  tasks: Task[];
  complete: (task: Task) => void;
}) {
  const open = tasks.filter((task) => OPEN_TASK.includes(task.status));
  const closed = tasks.filter((task) => !OPEN_TASK.includes(task.status));

  if (!tasks.length) {
    return <Nothing text="Nenhuma tarefa." hint="“Preciso revisar o artigo até sexta.”" />;
  }

  return (
    <>
      <p className="daymark">Abertas · {open.length}</p>
      {open.length ? (
        <div className="list">
          {open.map((task, index) => (
            <div className="item" key={task.id} style={stagger(index)}>
              <span className="meta">{task.due_at ? whenLabel(task.due_at) : "—"}</span>
              <div>
                <h3>{task.title}</h3>
                <p>{task.description || task.status.replace("_", " ")}</p>
              </div>
              <button className="tick" onClick={() => complete(task)}
                aria-label={`Concluir ${task.title}`}>✓</button>
            </div>
          ))}
        </div>
      ) : (
        <Nothing text="Tudo em dia." />
      )}
      {closed.length > 0 && (
        <>
          <p className="daymark">Encerradas · {closed.length}</p>
          <div className="list">
            {closed.slice(0, 15).map((task, index) => (
              <div className="item off" key={task.id} style={stagger(index)}>
                <span className="meta">{task.status}</span>
                <div><h3>{task.title}</h3></div>
                <button className="tick" disabled>✓</button>
              </div>
            ))}
          </div>
        </>
      )}
    </>
  );
}

export function ProjectsSurface({ projects, progress }: {
  projects: Project[];
  progress: ProgressEntry[];
}) {
  if (!projects.length) {
    return <Nothing text="Nenhum projeto." hint="Projetos nascem da conversa." />;
  }
  return (
    <div className="tiles">
      {projects.map((project, index) => {
        const count = progress.filter((item) => linkedTo(item, "projects", project.id)).length;
        return (
          <article className="tile" key={project.id} style={stagger(index)}>
            <span className={`chip ${project.status === "active" ? "live" : ""}`}>
              {project.status}
            </span>
            <h3>{project.name}</h3>
            <p>{project.description || "Sem descrição."}</p>
            <footer>{plural(count, "registro", "registros")} de progresso</footer>
          </article>
        );
      })}
    </div>
  );
}

export function ObjectivesSurface({ objectives }: { objectives: Objective[] }) {
  if (!objectives.length) {
    return <Nothing text="Nenhum objetivo." hint="“Meu objetivo é publicar um paper.”" />;
  }
  return (
    <div className="tiles">
      {objectives.map((objective, index) => (
        <article className="tile" key={objective.id} style={stagger(index)}>
          <span className={`chip ${objective.status === "active" ? "live" : ""}`}>
            {objective.status}
          </span>
          <h3>{objective.title}</h3>
          <p>{objective.description || "Sem descrição."}</p>
        </article>
      ))}
    </div>
  );
}

export function LogSurface({ interactions }: { interactions: Interaction[] }) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { endRef.current?.scrollIntoView(); }, []);

  if (!interactions.length) return <Nothing text="Nada conversado ainda." />;
  return (
    <>
      {interactions.map((item, index) => (
        <article className="turn" key={item.id} style={stagger(index)}>
          <time>{hhmm.format(new Date(item.created_at))}</time>
          <p className="mine">{item.original_text}</p>
          {item.response_text && <p className="hers">{item.response_text}</p>}
        </article>
      ))}
      <div ref={endRef} />
    </>
  );
}
