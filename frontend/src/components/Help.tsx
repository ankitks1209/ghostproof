import { useEffect, useRef } from "react";
import { SINGLE_KEYS } from "../model/shortcuts.ts";

export function Help({ open, onClose, singleKeys, setSingleKeys }: { open: boolean; onClose: () => void; singleKeys: boolean; setSingleKeys: (v: boolean) => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} aria-labelledby="help-h" onClose={onClose} onCancel={onClose}>
      <h2 id="help-h">Keyboard shortcuts</h2>
      <p><kbd>F6</kbd> and <kbd>Shift</kbd>+<kbd>F6</kbd> move between workspace regions. <kbd>Esc</kbd> closes this help, the file drawer and any open panel. Each action below also has a visible control.</p>
      <table>
        <caption>Single-key shortcuts (they never fire while you type in a field)</caption>
        <thead><tr><th scope="col">Key</th><th scope="col">Action</th></tr></thead>
        <tbody>{SINGLE_KEYS.map((s) => <tr key={s.key}><th scope="row"><kbd>{s.key}</kbd></th><td>{s.label}</td></tr>)}</tbody>
      </table>
      <label><input type="checkbox" checked={singleKeys} onChange={(e) => setSingleKeys(e.target.checked)} /> Enable single-key shortcuts</label>
      <p><button type="button" onClick={onClose}>Close help</button></p>
    </dialog>
  );
}
