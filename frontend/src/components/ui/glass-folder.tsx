import type { CSSProperties } from "react";

type Props = { label: string; files: { name: string }[]; open: boolean; onOpenChange: (open: boolean) => void };

export default function GlassFolder({ label, files, open, onOpenChange }: Props) {
  return (
    <button type="button" className="folder" aria-pressed={open} onClick={() => onOpenChange(!open)}>
      <span className="folder-back" />
      {files.slice(0, 3).map((f, i) => <span key={i} className="folder-sheet" style={{ "--i": i } as CSSProperties}>{f.name}</span>)}
      <span className="folder-front"><b>{label}</b>{files.length} {files.length === 1 ? "item" : "items"}</span>
    </button>
  );
}
