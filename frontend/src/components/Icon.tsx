// Small stroke icons, drawn inline (no icon font, no network). Decorative: the visible text or aria-label carries the name.

const PATHS: Record<string, string> = {
  folder: "M2 4.5A1.5 1.5 0 0 1 3.5 3h3l1.5 1.5h4.5A1.5 1.5 0 0 1 14 6v5.5a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 2 11.5z",
  file: "M4 2h5l3 3v8.5a.5.5 0 0 1-.5.5h-7.5a.5.5 0 0 1-.5-.5v-11A.5.5 0 0 1 4 2zM9 2v3h3",
  flask: "M6 2h4M6.5 2v4L3 12.5A1 1 0 0 0 3.9 14h8.2a1 1 0 0 0 .9-1.5L9.5 6V2",
  braces: "M6 2.5c-1.5 0-2 .7-2 2v1.5c0 1-.6 2-1.5 2 .9 0 1.5 1 1.5 2V11.5c0 1.3.5 2 2 2M10 2.5c1.5 0 2 .7 2 2v1.5c0 1 .6 2 1.5 2-.9 0-1.5 1-1.5 2V11.5c0 1.3-.5 2-2 2",
  down: "M8 2.5v8M4.5 7.5 8 11l3.5-3.5M3 13.5h10",
  key: "M2.5 5h11a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM4.5 8h.01M7 8h.01M9.5 8h.01M5 10.5h6",
  info: "M8 14A6 6 0 1 0 8 2a6 6 0 0 0 0 12zM8 7.2v3.6M8 5.2h.01",
  prev: "M10 3 5 8l5 5",
  next: "M6 3l5 5-5 5",
  ghost: "M3 13.5V7a5 5 0 0 1 10 0v6.5l-1.7-1.2-1.7 1.2L8 12.3l-1.6 1.2-1.7-1.2zM6.2 7h.01M9.8 7h.01",
  lens: "M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8zM8 9.8a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6z",
  code: "M5.5 4.5 2 8l3.5 3.5M10.5 4.5 14 8l-3.5 3.5M9 3l-2 10",
  grid: "M2.5 2.5h4.5v4.5H2.5zM9 2.5h4.5v4.5H9zM2.5 9h4.5v4.5H2.5zM9 9h4.5v4.5H9z",
  flow: "M2 4h3.5c3 0 2 8 5 8H14M2 12h3.5c3 0 2-8 5-8H14",
  more: "M3.5 8h.01M8 8h.01M12.5 8h.01",
  chevron: "M4 6l4 4 4-4",
};

export function Icon({ name }: { name: keyof typeof PATHS | string }) {
  return (
    <svg className="icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round">
      <path d={PATHS[name] ?? ""} />
    </svg>
  );
}
