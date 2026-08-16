import { type FormEvent, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { AuthStatus, Interaction, Task } from "./types";

function Spark() {
  return <span className="spark" aria-hidden="true">✦</span>;
}

function LockScreen({ status, onAuthenticated }: { status: AuthStatus; onAuthenticated: () => void }) {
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
      onAuthenticated();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Não foi possível entrar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="lock-screen">
      <section className="lock-card">
        <div className="brand-mark"><Spark /></div>
        <p className="eyebrow">SUA ASSISTENTE PESSOAL</p>
        <h1>{status.configured ? "Bem-vindo de volta." : "Vamos preparar a Jana."}</h1>
        <p className="muted">
          {status.configured
            ? "Digite sua senha para acessar sua memória e seus planos."
            : "Crie uma senha local com pelo menos oito caracteres."}
        </p>
        <form onSubmit={submit} className="lock-form">
          <label htmlFor="password">Senha</label>
          <input id="password" type="password" minLength={8} value={password}
            onChange={(event) => setPassword(event.target.value)} autoFocus />
          {error && <p className="error">{error}</p>}
          <button disabled={busy || password.length < 8}>
            {busy ? "Só um instante…" : status.configured ? "Entrar" : "Criar acesso"}
          </button>
        </form>
      </section>
    </main>
  );
}

function ActionCards({ interaction }: { interaction: Interaction }) {
  if (!interaction.actions?.length) return null;
  return (
    <div className="action-stack">
      {interaction.actions.map((action) => (
        <div className={`action-card ${action.status}`} key={action.id}>
          <span className="action-dot" />
          <div>
            <strong>{action.status === "applied" ? "Alteração realizada" : "Sugestão preparada"}</strong>
            <p>{String(action.payload.title ?? action.payload.content ?? action.kind)}</p>
          </div>
          <span className="confidence">{Math.round(action.confidence * 100)}%</span>
        </div>
      ))}
    </div>
  );
}

function Workspace() {
  const [interactions, setInteractions] = useState<Interaction[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    void Promise.all([api.interactions(), api.tasks()])
      .then(([history, currentTasks]) => {
        setInteractions(history);
        setTasks(currentTasks);
      })
      .catch((reason) => setError(reason instanceof Error ? reason.message : "Falha ao carregar."));
  }, []);
  useEffect(() => {
    const end = endRef.current;
    if (end && typeof end.scrollIntoView === "function") {
      end.scrollIntoView({ behavior: "smooth" });
    }
  }, [interactions]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const message = text.trim();
    if (!message || busy) return;
    setBusy(true);
    setError("");
    setText("");
    try {
      const interaction = await api.send(message);
      setInteractions((current) => [...current, interaction]);
      setTasks(await api.tasks());
    } catch (reason) {
      setText(message);
      setError(reason instanceof Error ? reason.message : "Jana não conseguiu processar isso.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="logo"><Spark /><span>Jana</span></div>
        <nav aria-label="Principal">
          <button className="nav-item active"><span>⌂</span><b>Início</b></button>
          <button className="nav-item"><span>○</span><b>Agenda</b></button>
          <button className="nav-item"><span>✓</span><b>Tarefas</b></button>
          <button className="nav-item"><span>◇</span><b>Projetos</b></button>
          <button className="nav-item"><span>◎</span><b>Objetivos</b></button>
        </nav>
        <div className="sidebar-foot"><span className="status-dot" /> Local e conectada</div>
      </aside>

      <main className="conversation">
        <header className="topbar">
          <div><p className="eyebrow">CONVERSA GLOBAL</p><h1>Bom ter você por aqui.</h1></div>
          <button className="round-button" title="Busca global">⌕</button>
        </header>
        <section className="thread" aria-live="polite">
          {interactions.length === 0 && (
            <div className="empty-state">
              <div className="jana-orb"><Spark /></div>
              <h2>O que está passando pela sua cabeça?</h2>
              <p>Conte do seu jeito. Eu organizo compromissos, tarefas, decisões e próximos passos.</p>
            </div>
          )}
          {interactions.map((item) => (
            <article className="exchange" key={item.id}>
              <div className="user-message">{item.original_text}</div>
              {item.response_text && (
                <div className="jana-message">
                  <div className="avatar"><Spark /></div>
                  <div><p>{item.response_text}</p><ActionCards interaction={item} /></div>
                </div>
              )}
            </article>
          ))}
          {busy && <div className="thinking"><Spark /> Jana está organizando isso…</div>}
          <div ref={endRef} />
        </section>
        <footer className="composer-wrap">
          {error && <p className="error composer-error">{error}</p>}
          <form className="composer" onSubmit={submit}>
            <textarea value={text} onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }} placeholder="Fale com a Jana…" rows={1} />
            <button type="button" className="voice-button" title="Voz em breve">◉</button>
            <button className="send-button" disabled={!text.trim() || busy} title="Enviar">↑</button>
          </form>
          <small>Enter envia · Shift + Enter quebra a linha</small>
        </footer>
      </main>

      <aside className="context-panel">
        <div className="panel-heading">
          <div><p className="eyebrow">AGORA</p><h2>Em andamento</h2></div><span>{tasks.length}</span>
        </div>
        <div className="task-list">
          {tasks.length === 0 ? <p className="panel-empty">As tarefas da conversa aparecem aqui.</p> :
            tasks.slice(0, 8).map((task) => (
              <article className="task-card" key={task.id}>
                <button className="task-check" aria-label={`Concluir ${task.title}`} />
                <div><h3>{task.title}</h3><p>{task.due_at ? new Date(task.due_at).toLocaleDateString("pt-BR") : "Sem prazo"}</p></div>
              </article>
            ))}
        </div>
        <div className="suggestion-card">
          <p className="eyebrow">SUGESTÃO DA JANA</p>
          <p>{tasks.length ? "Quer que eu ajude a escolher por onde começar?" : "Pode começar contando como foi seu dia."}</p>
        </div>
      </aside>
    </div>
  );
}

export default function App() {
  const [status, setStatus] = useState<AuthStatus | null>(null);
  async function loadStatus() {
    try { setStatus(await api.authStatus()); }
    catch { setStatus({ configured: false, authenticated: false }); }
  }
  useEffect(() => { void loadStatus(); }, []);
  if (!status) return <div className="loading"><Spark /></div>;
  if (!status.authenticated) return <LockScreen status={status} onAuthenticated={loadStatus} />;
  return <Workspace />;
}
