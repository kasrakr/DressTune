import { MercuryProgress } from "@/components/ui/mercury-upload";
import { lazy, Suspense, useEffect, useState } from "react";
import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";
import GlassLogoButton from "@/components/ui/glass-logo-button";
import PendulumWipeHero from "@/components/ui/pendulum-wipe-hero";
import StrobeDivaFooter from "@/components/ui/strobe-diva-footer";

const Datasets = lazy(() => import("@/features/Datasets").then((m) => ({ default: m.Datasets })));
const Photos = lazy(() => import("@/features/Photos").then((m) => ({ default: m.Photos })));
const Outfit = lazy(() => import("@/features/Outfit").then((m) => ({ default: m.Outfit })));
const Builder = lazy(() => import("@/features/Builder").then((m) => ({ default: m.Builder })));
const Profile = lazy(() => import("@/features/Profile").then((m) => ({ default: m.Profile })));
const Wardrobe = lazy(() => import("@/features/Wardrobe").then((m) => ({ default: m.Wardrobe })));
const History = lazy(() => import("@/features/History").then((m) => ({ default: m.History })));
const Privacy = lazy(() => import("@/features/Privacy").then((m) => ({ default: m.Privacy })));
const System = lazy(() => import("@/features/System").then((m) => ({ default: m.System })));
const Workspace = lazy(() => import("@/features/Workspace").then((m) => ({ default: m.Workspace })));

const LINKS = [{ label: "History", href: "/history" }, { label: "Privacy", href: "/privacy" }, { label: "Wardrobe", href: "/wardrobe" }, { label: "Builder", href: "/builder" }, { label: "Profile", href: "/profile" }, { label: "Outfit", href: "/outfit" }, { label: "Photos", href: "/photos" }, { label: "Datasets", href: "/datasets" }, { label: "Workspace", href: "/workspace" }, { label: "System", href: "/system" }];

function stored(): "light" | "dark" {
  try {
    const t = localStorage.getItem("theme");
    if (t === "light" || t === "dark") return t;
  } catch { /* storage blocked */ }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function App() {
  const [theme, setTheme] = useState(stored);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("theme", theme); } catch { /* storage blocked */ }
  }, [theme]);
  const next = theme === "dark" ? "light" : "dark";

  const nav = (
    <nav className="nav" aria-label="Main">
      <Link to="/"><strong>DressTune</strong></Link>
      {LINKS.map((l) => <NavLink key={l.href} to={l.href}>{l.label}</NavLink>)}
      <span style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 8 }}>
        <span aria-hidden className="theme-label">Use {next} theme</span>
        <GlassLogoButton width={52} height={40} radius={12} logoHeight={22} label={`Use ${next} theme`} onClick={() => setTheme(next)} />
      </span>
    </nav>
  );

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<>
          <PendulumWipeHero height="100svh" brand="DressTune" links={LINKS} ctaLabel="Open workspace" ctaHref="/workspace"
            questions={["What are you\nwearing today?"]} answers={["See how it\ncomes together."]}
            tagline="Outfit analysis that stays on your computer" />
          <StrobeDivaFooter wordmark="DressTune" fontFamily="Anton, Impact, sans-serif" height="100svh" established="2027" sealText="DressTune" copyright="Made by Kasra Karimian" grain={0} grit={0}
            columns={[{ title: "Explore", links: LINKS }]} legalLinks={[]} />
        </>} />
        <Route path="*" element={<div className="shell">{nav}<main>
          <Suspense fallback={<MercuryProgress label="Loading page" />}><Routes>
            <Route path="/workspace" element={<Workspace />} />
            <Route path="/datasets" element={<Datasets />} />
            <Route path="/photos" element={<Photos />} />
            <Route path="/outfit" element={<Outfit />} />
            <Route path="/wardrobe" element={<Wardrobe />} />
            <Route path="/builder" element={<Builder />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/history" element={<History />} />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/system" element={<System />} />
            <Route path="*" element={<p>Page not found. <Link to="/">Go to the start page</Link></p>} />
          </Routes></Suspense>
        </main></div>} />
      </Routes>
    </BrowserRouter>
  );
}
