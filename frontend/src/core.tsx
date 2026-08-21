import { useEffect, useRef, useState } from "react";
import type { VoicePhase } from "./voice";

/** O núcleo: a presença da Jana. Anéis, órbitas e um orbe que reage à fase. */
export function Core({ phase }: { phase: VoicePhase }) {
  return (
    <div className="core" data-phase={phase} role="img" aria-label={`Jana — ${phase}`}>
      <span className="halo" />
      <span className="ring r1" />
      <span className="ring r2" />
      <span className="ring r3" />
      <span className="orbit"><i /></span>
      <span className="orbit alt"><i /></span>
      <span className="orb" />
    </div>
  );
}

export type Surface = "agenda" | "tarefas" | "projetos" | "objetivos" | "registro";

export const TITLES: Record<Surface, string> = {
  agenda: "Agenda",
  tarefas: "Tarefas",
  projetos: "Projetos",
  objetivos: "Objetivos",
  registro: "Registro da conversa",
};

export const ICONS: Record<Surface, string> = {
  agenda:
    "M7 3v3M17 3v3M3.5 9h17M5 5h14a1.5 1.5 0 0 1 1.5 1.5v13A1.5 1.5 0 0 1 19 21H5a1.5 1.5 0 0 1-1.5-1.5v-13A1.5 1.5 0 0 1 5 5Z",
  tarefas: "M4 7h16M4 12h16M4 17h9",
  projetos: "M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5v-9ZM12 12l8.5-4.5M12 12v9M12 12 3.5 7.5",
  objetivos: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z",
  registro: "M8 6h9M8 12h9M8 18h5M4.5 6h.01M4.5 12h.01M4.5 18h.01",
};

export function Glyph({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}

export function Mic() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="9" y="2" width="6" height="12" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v4" />
    </svg>
  );
}

/**
 * Parallax: o ponteiro escreve `--px`/`--py` no elemento e o CSS decide quanto
 * cada camada se desloca. Escrever numa custom property evita re-render do React
 * a cada movimento do mouse.
 */
export function useParallax<T extends HTMLElement>() {
  const ref = useRef<T>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let frame = 0;
    const onMove = (event: PointerEvent) => {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        node.style.setProperty("--px", String((event.clientX / window.innerWidth - 0.5) * 2));
        node.style.setProperty("--py", String((event.clientY / window.innerHeight - 0.5) * 2));
      });
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    return () => {
      window.removeEventListener("pointermove", onMove);
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);

  return ref;
}

/** Relógio do topo. Marca que o sistema está vivo mesmo quando ninguém fala. */
export function useClock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return now;
}

/** O campo atmosférico e a malha. Puramente decorativos, fora do fluxo. */
export function Field() {
  return (
    <>
      <div className="field" aria-hidden="true" />
      <div className="grid-veil" aria-hidden="true" />
    </>
  );
}
