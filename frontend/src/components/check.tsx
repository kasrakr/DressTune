import type { ReactNode } from "react";
import { useReducedMotion } from "motion/react";
import { CheckBox } from "@/components/ui/checkbox";

/** CheckBox for drawing, a real (hidden) input for keyboard, screen readers and label clicks. */
export function Check({ checked, onChange, children, className = "" }: { checked: boolean; onChange: (checked: boolean) => void; children: ReactNode; className?: string }) {
  const reduce = useReducedMotion();
  return (
    <label className={`check ${className}`}>
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span aria-hidden className="check-mark">
        <CheckBox checked={checked} onClick={() => {}} size={18} color={checked ? "var(--accent)" : "var(--muted)"} duration={reduce ? 0 : 0.5} />
      </span>
      <span>{children}</span>
    </label>
  );
}
