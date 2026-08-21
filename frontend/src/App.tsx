import { type FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import {
  Core,
  Field,
  Glyph,
  ICONS,
  Mic,
  type Surface,
  TITLES,
  useClock,
  useParallax,
} from "./core";
import { OPEN_TASK, hhmmss, isToday, plural } from "./format";
import {
  AgendaPanel,
  ObjectivesPanel,
  ProjectsPanel,
  Receipts,
  TasksPanel,
} from "./panels";
import {
  AgendaSurface,
  LogSurface,
  ObjectivesSurface,
  ProjectsSurface,
  TasksSurface,
} from "./surfaces";
import type {
  AuthStatus,
  CalendarEvent,
  Interaction,
  Objective,
  ProgressEntry,
  Project,
  Task,
} from "./types";
import { BrowserVoiceSession, type VoicePhase } from "./voice";

const PHASE: Record<VoicePhase, string> = {
  idle: "em espera",
  listening: "ouvindo",
  processing: "pensando",
  speaking: "falando",
};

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
      <div className="gate-inner glass">
        <Core phase="idle" />
        <h1>{status.configured ? "Bem-vindo de volta." : "Vamos começar."}</h1>
        <p>
          {status.configured
            ? "Tudo que você registrou continua aqui."
            : "Defina uma senha local de pelo menos oito caracteres."}
        </p>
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

function Cockpit() {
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
  const stage = useParallax<HTMLDivElement>();
  const clock = useClock();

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

  useEffect(() => {
    void loadData().catch((reason) => fail(reason, "Falha ao carregar."));
  }, [loadData, fail]);
  useEffect(() => () => session.current?.dispose(), []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setSurface(null);
    };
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

  // Cancelar uma ocorrência de série não é o mesmo que cancelar o compromisso:
  // a regra continua valendo para as demais datas.
  async function cancelEvent(event: CalendarEvent) {
    try {
      if (event.recurring && event.occurrence_start) {
        await api.cancelOccurrence(event.series_id, event.occurrence_start);
      } else {
        await api.patchEntity("calendar_events", event.series_id, { status: "cancelled" });
      }
      await loadData();
    } catch (reason) {
      fail(reason, "Não foi possível cancelar.");
    }
  }

  async function patch(type: string, id: string, values: Record<string, unknown>) {
    try {
      await api.patchEntity(type, id, values);
      await loadData();
    } catch (reason) {
      fail(reason, "Não foi possível salvar.");
    }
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
    return {
      open: open.length,
      today: events.filter((event) => event.status === "scheduled" && isToday(event.starts_at))
        .length,
      late: open.filter((task) => task.due_at && new Date(task.due_at) < now).length,
    };
  }, [tasks, events]);

  return (
    <div className="cockpit" ref={stage}>
      <header className="topbar glass">
        <span className="mark"><strong>JANA</strong></span>
        <span className="beacon" data-phase={shown}><i />{PHASE[shown]}</span>
        <span className="sep" />
        <span className="link-out">
          {glance.today} hoje · {glance.open} abertas
          {glance.late > 0 && ` · ${plural(glance.late, "vencida", "vencidas")}`}
        </span>
        <span className="clock">{hhmmss.format(clock)}</span>
        <button className="ghost" onClick={() => setSurface("registro")}
          title={TITLES.registro} aria-label={TITLES.registro}>
          <Glyph d={ICONS.registro} />
        </button>
      </header>

      <div className="rail">
        <AgendaPanel events={events} expand={setSurface} />
        <ProjectsPanel projects={projects} progress={progress} expand={setSurface} />
      </div>

      <main className="hub">
        <Core phase={shown} />

        {thinking ? (
          <p className="utterance quiet">
            <span className="thinking"><i /><i /><i /></span>
          </p>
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
      </main>

      <div className="rail rail-b">
        <TasksPanel tasks={tasks} expand={setSurface} />
        <ObjectivesPanel objectives={objectives} expand={setSurface} />
      </div>

      <div className="console">
        <form className="glass" onSubmit={submit}>
          <textarea value={text} rows={1} placeholder="Fale ou escreva…"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }} />
          <button type="button" className="mic" data-phase={phase}
            onClick={() => void toggleVoice()}
            aria-label={phase === "idle" ? "Falar com Jana" : "Interromper"}>
            <Mic />
          </button>
        </form>
      </div>

      {surface && (
        <>
          <div className="veil" onClick={() => setSurface(null)} />
          <section className="surface glass" role="dialog" aria-label={TITLES[surface]}>
            <header className="surface-head">
              <Glyph d={ICONS[surface]} />
              <h2>{TITLES[surface]}</h2>
              <button onClick={() => setSurface(null)}>Fechar · esc</button>
            </header>
            <div className="surface-body">
              {surface === "agenda" && (
                <AgendaSurface events={events} cancel={(event) => void cancelEvent(event)} />
              )}
              {surface === "tarefas" && (
                <TasksSurface tasks={tasks}
                  complete={(task) => void patch("tasks", task.id, { status: "completed" })} />
              )}
              {surface === "projetos" && (
                <ProjectsSurface projects={projects} progress={progress} />
              )}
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

  return (
    <>
      <Field />
      {!status ? (
        <div className="boot"><Core phase="processing" /></div>
      ) : !status.authenticated ? (
        <Gate status={status} onIn={loadStatus} />
      ) : (
        <Cockpit />
      )}
    </>
  );
}
