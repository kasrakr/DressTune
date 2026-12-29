// Source: 21st.dev @johuniq/liquid-metal-button (MIT), rewritten for accessibility. See THIRD_PARTY_NOTICES.md
import { liquidMetalFragmentShader, ShaderMount } from "@paper-design/shaders";
import { useEffect, useRef, type ButtonHTMLAttributes } from "react";

export function LiquidMetalButton({ children, className = "", ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  const host = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = host.current;
    if (!el || !window.matchMedia || !document.createElement("canvas").getContext("webgl2")) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let mount: ShaderMount | undefined;
    try {
      mount = new ShaderMount(el, liquidMetalFragmentShader, {
        u_repetition: 4, u_softness: 0.5, u_shiftRed: 0.3, u_shiftBlue: 0.3, u_distortion: 0,
        u_contour: 0, u_angle: 45, u_scale: 8, u_shape: 1, u_offsetX: 0.1, u_offsetY: -0.1,
      }, undefined, still ? 0 : 0.6);
    } catch {
      return; // the CSS gradient behind stays visible
    }
    return () => mount?.dispose();
  }, []);
  return (
    <button type="button" className={`metal ${className}`} {...props}>
      <span ref={host} aria-hidden className="metal-shader" />
      <span className="metal-face">{children}</span>
    </button>
  );
}
