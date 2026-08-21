export const OPEN_TASK = ["pending", "in_progress", "waiting"];

export const hhmm = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit" });
export const hhmmss = new Intl.DateTimeFormat("pt-BR", {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});
export const longDay = new Intl.DateTimeFormat("pt-BR", {
  weekday: "long",
  day: "numeric",
  month: "long",
});
export const shortDay = new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "short" });

export const midnight = (value: Date) =>
  new Date(value.getFullYear(), value.getMonth(), value.getDate());

/** Distância em dias, em linguagem humana: "hoje", "amanhã", "em 3d". */
export function whenLabel(value: string) {
  const days = Math.round(
    (midnight(new Date(value)).getTime() - midnight(new Date()).getTime()) / 86_400_000,
  );
  if (days === 0) return "hoje";
  if (days === 1) return "amanhã";
  if (days === -1) return "ontem";
  if (days < 0) return `há ${-days}d`;
  if (days < 7) return `em ${days}d`;
  return shortDay.format(new Date(value));
}

export const plural = (count: number, one: string, many: string) =>
  `${count} ${count === 1 ? one : many}`;

export const isToday = (value: string) =>
  midnight(new Date(value)).getTime() === midnight(new Date()).getTime();
