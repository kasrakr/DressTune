// Source: 21st.dev @johuniq/liquid-metal-button (MIT), rewritten for accessibility. See THIRD_PARTY_NOTICES.md
import type { ButtonHTMLAttributes } from "react";

export function LiquidMetalButton({ children, className = "", ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type="button" className={`metal ${className}`} {...props}>
      <span className="metal-face">{children}</span>
    </button>
  );
}
