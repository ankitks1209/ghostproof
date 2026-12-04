// Mutant locations are UTF-8 byte offsets within a line (as Python's ast reports them). JavaScript strings are
// indexed in UTF-16 code units, so a byte column has to be converted before it can address text.

const encoder = new TextEncoder();

export function utf8Length(s: string): number {
  return encoder.encode(s).length;
}

/** Index into `line` (UTF-16 code units) of the character that starts at byte offset `byteCol`. Clamped to the line end. */
export function byteToIndex(line: string, byteCol: number): number {
  let bytes = 0;
  let i = 0;
  while (i < line.length && bytes < byteCol) {
    const cp = line.codePointAt(i)!;
    bytes += cp < 0x80 ? 1 : cp < 0x800 ? 2 : cp < 0x10000 ? 3 : 4;
    i += cp > 0xffff ? 2 : 1;
  }
  return i;
}

/** The inverse: byte offset of a UTF-16 index. */
export function indexToByte(line: string, index: number): number {
  return utf8Length(line.slice(0, index));
}

/** Split text into lines without their terminators, using the same boundaries as Python's bytes.splitlines(). */
export function splitLines(text: string): string[] {
  const lines: string[] = [];
  let start = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n" || c === "\r") {
      lines.push(text.slice(start, i));
      if (c === "\r" && text[i + 1] === "\n") i++;
      start = i + 1;
    }
  }
  if (start < text.length) lines.push(text.slice(start));
  return lines;
}
