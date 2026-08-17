import { type FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import type {
  AppliedAction,
  AuthStatus,
  CalendarEvent,
  Interaction,
  Objective,
  ProgressEntry,
  Project,
  Task,
} from "./types";
import { BrowserVoiceSession, type VoicePhase } from "./voice";

type Surface = "agenda" | "tarefas" | "projetos" | "objetivos" | "registro";

const TITLES: Record<Surface, string> = {
  agenda: "Agenda",
  tarefas: "Tarefas",
  projetos: "Projetos",
  objetivos: "Objetivos",
  registro: "Registro da conversa",
};

const OPEN_TASK = ["pending", "in_progress", "waiting"];
const PHASE: Record<VoicePhase, string> = {
  idle: "",
  listening: "ouvindo",
  processing: "pensando",
  speaking: "falando",
};

const hhmm = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit" });
const longDay = new Intl.DateTimeFormat("pt-BR", { weekday: "long", day: "numeric", month: "long" });
const shortDay = new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "short" });

const midnight = (value: Date) => new Date(value.getFullYear(), value.getMonth(), value.getDate());

function whenLabel(value: string) {
  const days = Math.round((midnight(new Date(value)).getTime() - midnight(new Date()).getTime()) / 86_400_000);
  if (days === 0) return "hoje";
  if (days === 1) return "amanhã";
  if (days === -1) return "ontem";
  if (days < 0) return `há ${-days}d`;
  if (days < 7) return `em ${days}d`;
  return shortDay.format(new Date(value));
}

const plural = (count: number, one: string, many: string) =>
  `${count} ${count === 1 ? one : many}`;

function Core({ phase }: { phase: VoicePhase }) {
  return (
    <div className="core" data-phase={phase} role="img" aria-label="Jana">
      <i /><i /><i /><b />
    </div>
  );
}

const ICONS: Record<Surface, string> = {
  agenda: "M7 3v3M17 3v3M3.5 9h17M5 5h14a1.5 1.5 0 0 1 1.5 1.5v13A1.5 1.5 0 0 1 19 21H5a1.5 1.5 0 0 1-1.5-1.5v-13A1.5 1.5 0 0 1 5 5Z",
  tarefas: "M4 7h16M4 12h16M4 17h9",
  projetos: "M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5v-9ZM12 12l8.5-4.5M12 12v9M12 12 3.5 7.5",
  objetivos: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z",
  registro: "M8 6h9M8 12h9M8 18h5M4.5 6h.01M4.5 12h.01M4.5 18h.01",
};

function Glyph({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>
  );
}

function Mic() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="9" y="2" width="6" height="12" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v4" />
    </svg>
  );
}

function Gate({ status, onIn }: { status: AuthStatus; onIn: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (status.configured) await api.login(password);
      else await api.setup(password);
      onIn();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Não foi possível entrar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="gate">
      <div className="gate-inner">
        <Core phase="idle" />
        <h1>{status.configured ? "Bem-vindo de volta." : "Vamos começar."}</h1>
        <p>{status.configured
          ? "Tudo que você registrou continua aqui."
          : "Defina uma senha local de pelo menos oito caracteres."}</p>
        <form onSubmit={submit}>
          <input type="password" minLength={8} value={password} placeholder="senha"
            onChange={(event) => setPassword(event.target.value)} autoFocus aria-label="Senha" />
          {error && <p className="err">{error}</p>}
          <button disabled={busy || password.length < 8}>
            {busy ? "Abrindo…" : status.configured ? "Entrar" : "Criar acesso"}
          </button>
        </form>
      </div>
    </main>
  );
}

const MARK: Record<string, string> = {
  applied: "✓", deduplicated: "=", proposed: "?", needs_input: "!",
  failed: "×", undone: "↺", ignored: "·",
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

function Receipts({ actions, mutate }: {
  actions: AppliedAction[];
  mutate: (kind: "confirm" | "undo", id: string) => void;
}) {
  const shown = actions.filter((item) => !["no_action", "invalid_action"].includes(item.kind));
  if (!shown.length) return null;
  return (
    <div className="receipts">
      {shown.map((action) => {
        const payload = action.payload as Record<string, unknown>;
        const label = String(payload.title ?? payload.content ?? action.kind).slice(0, 120);
        return (
          <div className={`receipt ${action.status}`} key={action.id}>
            <i>{MARK[action.status] ?? "·"}</i>
            <div><strong>{label}</strong><small>{receiptNote(action)}</small></div>
            <nav>
              {action.status === "proposed" && (
                <button className="key" onClick={() => mutate("confirm", action.id)}>Confirmar</button>
              )}
              {action.reversible && <button onClick={() => mutate("undo", action.id)}>Desfazer</button>}
            </nav>
          </div>
        );
      })}
    </div>
  );
}

function Nothing({ text, hint }: { text: string; hint?: string }) {
  return <div className="nothing"><p>{text}</p>{hint && <small>{hint}</small>}</div>;
}

function AgendaSurface({ events, cancel }: {
  events: CalendarEvent[]; cancel: (event: CalendarEvent) => void;
}) {
  const groups = useMemo(() => {
    const map = new Map<string, CalendarEvent[]>();
    for (const event of [...events].sort((a, b) => a.starts_at.localeCompare(b.starts_at))) {
      const key = longDay.format(new Date(event.starts_at));
      map.set(key, [...(map.get(key) ?? []), event]);
    }
    return [...map.entries()];
  }, [events]);

  if (!groups.length) return <Nothing text="Sua agenda está vazia." hint="“Marca uma reunião amanhã às 13h.”" />;
  return <>{groups.map(([day, items]) => (
    <section key={day}>
      <p className="daymark">{day}</p>
      <div className="list">{items.map((event) => (
        <div className={`item ${event.status === "cancelled" ? "off" : ""}`} key={event.id}>
          <time>{hhmm.format(new Date(event.starts_at))}</time>
          <div>
            <h3>{event.title}</h3>
            <p>{[event.description, event.recurrence].filter(Boolean).join(" · ") || "Compromisso"}</p>
          </div>
          {event.status === "scheduled"
            ? <button className="drop" onClick={() => cancel(event)}>Cancelar</button>
            : <span className="pill">{event.status}</span>}
        </div>))}
      </div>
    </section>))}
  </>;
}

function TasksSurface({ tasks, complete }: { tasks: Task[]; complete: (task: Task) => void }) {
  const open = tasks.filter((task) => OPEN_TASK.includes(task.status));
  const closed = tasks.filter((task) => !OPEN_TASK.includes(task.status));
  if (!tasks.length) return <Nothing text="Nenhuma tarefa." hint="“Preciso revisar o artigo até sexta.”" />;
  return (
    <>
      <p className="daymark">Abertas · {open.length}</p>
      {open.length ? (
        <div className="list">{open.map((task) => (
          <div className="item" key={task.id}>
            <span className="meta">{task.due_at ? whenLabel(task.due_at) : "—"}</span>
            <div><h3>{task.title}</h3><p>{task.description || task.status.replace("_", " ")}</p></div>
            <button className="tick" onClick={() => complete(task)} aria-label={`Concluir ${task.title}`}>✓</button>
          </div>))}
        </div>
      ) : <Nothing text="Tudo em dia." />}
      {closed.length > 0 && (
        <>
          <p className="daymark">Encerradas · {closed.length}</p>
          <div className="list">{closed.slice(0, 15).map((task) => (
            <div className="item off" key={task.id}>
              <span className="meta">{task.status}</span>
              <div><h3>{task.title}</h3></div>
              <button className="tick" disabled>✓</button>
            </div>))}
          </div>
        </>
      )}
    </>
  );
}

function ProjectsSurface({ projects, progress }: { projects: Project[]; progress: ProgressEntry[] }) {
  if (!projects.length) return <Nothing text="Nenhum projeto." hint="Projetos nascem da conversa." />;
  return <div className="tiles">{projects.map((project) => {
    const count = progress.filter((item) => item.project_id === project.id).length;
    return (
      <article className="tile" key={project.id}>
        <span className={`chip ${project.status === "active" ? "live" : ""}`}>{project.status}</span>
        <h3>{project.name}</h3>
        <p>{project.description || "Sem descrição."}</p>
        <footer>{plural(count, "registro", "registros")} de progresso</footer>
      </article>
    );
  })}</div>;
}

function ObjectivesSurface({ objectives }: { objectives: Objective[] }) {
  if (!objectives.length) return <Nothing text="Nenhum objetivo." hint="“Meu objetivo é publicar um paper.”" />;
  return <div className="tiles">{objectives.map((objective) => (
    <article className="tile" key={objective.id}>
      <span className={`chip ${objective.status === "active" ? "live" : ""}`}>{objective.status}</span>
      <h3>{objective.title}</h3>
      <p>{objective.description || "Sem descrição."}</p>
    </article>))}
  </div>;
}

function LogSurface({ interactions }: { interactions: Interaction[] }) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { endRef.current?.scrollIntoView(); }, []);
  if (!interactions.length) return <Nothing text="Nada conversado ainda." />;
  return <>
    {interactions.map((item) => (
      <article className="turn" key={item.id}>
        <time>{hhmm.format(new Date(item.created_at))}</time>
        <p className="mine">{item.original_text}</p>
        {item.response_text && <p className="hers">{item.response_text}</p>}
      </article>))}
    <div ref={endRef} />
  </>;
}

function Workspace() {
  const [interactions, setInteractions] = useState<Interaction[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [objectives, setObjectives] = useState<Objective[]>([]);
  const [progress, setProgress] = useState<ProgressEntry[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [phase, setPhase] = useState<VoicePhase>("idle");
  const [surface, setSurface] = useState<Surface | null>(null);
  const session = useRef<BrowserVoiceSession | null>(null);

  const fail = useCallback((reason: unknown, fallback: string) => {
    setError(reason instanceof Error ? reason.message : fallback);
  }, []);

  const loadData = useCallback(async () => {
    const [history, a, b, c, d, e] = await Promise.all([
      api.interactions(), api.tasks(), api.events(),
      api.projects(), api.objectives(), api.progress(),
    ]);
    setInteractions(history); setTasks(a); setEvents(b);
    setProjects(c); setObjectives(d); setProgress(e);
  }, []);

  useEffect(() => { void loadData().catch((reason) => fail(reason, "Falha ao carregar.")); }, [loadData, fail]);
  useEffect(() => () => session.current?.dispose(), []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") setSurface(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // Ela abre a superfície quando você pede falando. É o que sustenta a promessa
  // de que navegar é conversar, e não clicar.
  const absorb = useCallback((interaction: Interaction) => {
    setInteractions((items) => [...items, interaction]);
    if (interaction.open_view) setSurface(interaction.open_view as Surface);
  }, []);

  async function send(message: string) {
    if (!message.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      absorb(await api.send(message.trim()));
      await loadData();
    } catch (reason) {
      fail(reason, "Jana não conseguiu processar isso.");
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const message = text;
    setText("");
    await send(message);
  }

  async function mutate(kind: "confirm" | "undo", id: string) {
    setError("");
    try {
      if (kind === "confirm") await api.confirmAction(id);
      else await api.undoAction(id);
      await loadData();
    } catch (reason) {
      fail(reason, "Não foi possível alterar a ação.");
    }
  }

  async function patch(type: string, id: string, values: Record<string, unknown>) {
    try { await api.patchEntity(type, id, values); await loadData(); }
    catch (reason) { fail(reason, "Não foi possível salvar."); }
  }

  async function toggleVoice() {
    if (phase === "listening") { session.current?.finish(); return; }
    if (phase === "processing" || phase === "speaking") {
      session.current?.interrupt();
      session.current = null;
      return;
    }
    setError("");
    const active = new BrowserVoiceSession({
      phase: setPhase,
      interaction: (interaction) => {
        absorb(interaction);
        void loadData().catch((reason) => fail(reason, "Falha ao atualizar."));
      },
      error: setError,
    });
    session.current = active;
    try {
      await active.start();
    } catch (reason) {
      active.dispose();
      session.current = null;
      fail(reason, "Não consegui acessar o microfone.");
      setPhase("idle");
    }
  }

  const latest = interactions[interactions.length - 1];
  const thinking = busy || phase === "processing";
  const shown: VoicePhase = busy && phase === "idle" ? "processing" : phase;

  const glance = useMemo(() => {
    const now = new Date();
    const open = tasks.filter((task) => OPEN_TASK.includes(task.status));
    const todayEvents = events.filter((event) => event.status === "scheduled"
      && midnight(new Date(event.starts_at)).getTime() === midnight(now).getTime());
    const late = open.filter((task) => task.due_at && new Date(task.due_at) < now);
    return { open, todayEvents, late };
  }, [tasks, events]);

  return (
    <div className="stage">
      <div className="brand"><strong>Jana</strong><span>local</span></div>

      <nav className="corner" aria-label="Abrir">
        {(Object.keys(TITLES) as Surface[]).map((key) => (
          <button key={key} onClick={() => setSurface(key)} title={TITLES[key]} aria-label={TITLES[key]}>
            <Glyph d={ICONS[key]} />
          </button>))}
      </nav>

      <div className="center">
        <Core phase={shown} />

        {thinking ? (
          <p className="utterance quiet">…</p>
        ) : latest?.response_text ? (
          <p className="utterance">{latest.response_text}</p>
        ) : (
          <p className="utterance quiet">
            Diga o que está na sua cabeça.
            <em>eu organizo depois</em>
          </p>
        )}

        {!thinking && latest?.actions && <Receipts actions={latest.actions} mutate={mutate} />}

        {error && (
          <div className="warning" role="alert">
            <span>{error}</span>
            <button onClick={() => setError("")} aria-label="Fechar">×</button>
          </div>
        )}

        <div className="glance">
          <button onClick={() => setSurface("agenda")}>
            hoje · <b>{plural(glance.todayEvents.length, "compromisso", "compromissos")}</b>
          </button>
          <button onClick={() => setSurface("tarefas")}>
            <b>{plural(glance.open.length, "tarefa aberta", "tarefas abertas")}</b>
          </button>
          {glance.late.length > 0 && (
            <button className="hot" onClick={() => setSurface("tarefas")}>
              <b>{plural(glance.late.length, "vencida", "vencidas")}</b>
            </button>
          )}
        </div>
      </div>

      <div className="console">
        <form onSubmit={submit}>
          <textarea value={text} rows={1} placeholder="Fale ou escreva…"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }} />
          <button type="button" className="mic" data-phase={phase} onClick={() => void toggleVoice()}
            aria-label={phase === "idle" ? "Falar com Jana" : "Interromper"}>
            <Mic />
          </button>
        </form>
        <span className="status" data-phase={shown}>{PHASE[shown] && <><i />{PHASE[shown]}</>}</span>
      </div>

      {surface && (
        <>
          <div className="veil" onClick={() => setSurface(null)} />
          <section className="surface" role="dialog" aria-label={TITLES[surface]}>
            <header className="surface-head">
              <h2>{TITLES[surface]}</h2>
              <button onClick={() => setSurface(null)}>Fechar · esc</button>
            </header>
            <div className="surface-body">
              {surface === "agenda" && <AgendaSurface events={events}
                cancel={(event) => void patch("calendar_events", event.id, { status: "cancelled" })} />}
              {surface === "tarefas" && <TasksSurface tasks={tasks}
                complete={(task) => void patch("tasks", task.id, { status: "completed" })} />}
              {surface === "projetos" && <ProjectsSurface projects={projects} progress={progress} />}
              {surface === "objetivos" && <ObjectivesSurface objectives={objectives} />}
              {surface === "registro" && <LogSurface interactions={interactions} />}
            </div>
          </section>
        </>
      )}
    </div>
  );
}

export default function App() {
  const [status, setStatus] = useState<AuthStatus | null>(null);
  const loadStatus = useCallback(async () => {
    try { setStatus(await api.authStatus()); }
    catch { setStatus({ configured: false, authenticated: false }); }
  }, []);
  useEffect(() => { void loadStatus(); }, [loadStatus]);
  if (!status) return <div className="boot"><Core phase="processing" /></div>;
  if (!status.authenticated) return <Gate status={status} onIn={loadStatus} />;
  return <Workspace />;
}
