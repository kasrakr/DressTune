import { useEffect, useState } from "react";
import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";
import GlassLogoButton from "@/components/ui/glass-logo-button";
import PendulumWipeHero from "@/components/ui/pendulum-wipe-hero";
import StrobeDivaFooter from "@/components/ui/strobe-diva-footer";
import { Datasets } from "@/features/Datasets";
import { Photos } from "@/features/Photos";
import { Outfit } from "@/features/Outfit";
import { Builder } from "@/features/Builder";
import { Profile } from "@/features/Profile";
import { Wardrobe } from "@/features/Wardrobe";
import { History } from "@/features/History";
import { Privacy } from "@/features/Privacy";
import { System } from "@/features/System";
import { Workspace } from "@/features/Workspace";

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
        <span aria-hidden>Use {next} theme</span>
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
          <StrobeDivaFooter wordmark="DressTune" figure={null} height="640px" established="2026" copyright="DressTune, local-first"
            columns={[{ title: "Explore", links: LINKS }]} legalLinks={[]} />
        </>} />
        <Route path="*" element={<div className="shell">{nav}<main>
          <Routes>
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
          </Routes>
        </main></div>} />
      </Routes>
    </BrowserRouter>
  );
}
