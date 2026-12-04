/** Long identifiers get break points after path separators, "::", "." and underscores, so no word is cut mid-token. */
export function Breakable({ text }: { text: string }) {
  const parts = text.split(/(?<=[/_.\[-]|::)/);
  return <>{parts.map((p, i) => <span key={i}>{p}<wbr /></span>)}</>;
}
