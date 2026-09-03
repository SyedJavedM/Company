import React from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Menu, X, Search, ShieldCheck, LogOut } from "lucide-react";
import { http } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const NAV = [
  { label: "Learn", to: "/learn", children: [
    { label: "Internships", to: "/internships" },
    { label: "Courses", to: "/courses" },
    { label: "Workshops", to: "/workshops" },
    { label: "Webinars", to: "/webinars" },
    { label: "Bootcamps", to: "/bootcamps" },
  ]},
  { label: "Technology", to: "/technology", children: [
    { label: "Artificial Intelligence", to: "/technology/ai" },
    { label: "Machine Learning", to: "/technology/machine-learning" },
    { label: "Data Analytics", to: "/technology/data-analytics" },
    { label: "Cloud Computing", to: "/technology/cloud" },
    { label: "Cybersecurity", to: "/technology/cybersecurity" },
    { label: "Web Development", to: "/technology/web-development" },
    { label: "Automation", to: "/technology/automation" },
  ]},
  { label: "Services", to: "/services", children: [
    { label: "Software Development", to: "/services/software-development" },
    { label: "Web Development", to: "/services/web-development" },
    { label: "Mobile Development", to: "/services/mobile-development" },
    { label: "AI Solutions", to: "/services/ai" },
    { label: "Data Analytics", to: "/services/data-analytics" },
    { label: "Cloud", to: "/services/cloud" },
    { label: "Cybersecurity", to: "/services/cybersecurity" },
    { label: "Automation", to: "/services/automation" },
    { label: "IT Consulting", to: "/services/consulting" },
  ]},
  { label: "Institutions", to: "/institutions" },
  { label: "Blog", to: "/blog" },
  { label: "About", to: "/about" },
];

export default function Header() {
  const [open, setOpen] = React.useState(false);
  const [announcement, setAnnouncement] = React.useState(null);
  const loc = useLocation();

  React.useEffect(() => {
    http.get("/announcement").then((r) => setAnnouncement(r.data)).catch((e) => console.warn("Announcement fetch failed:", e?.message || e));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  React.useEffect(() => { setOpen(false); }, [loc.pathname]);

  return (
    <>
      <AnnouncementBar announcement={announcement} />
      <header className="sticky top-0 z-50 backdrop-blur-xl bg-[#F9F9F7]/85 border-b border-bone-300">
        <div className="wrap flex items-center justify-between h-16 md:h-20">
          <Link to="/" data-testid="logo-home-link" className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-md bg-brand text-white grid place-items-center font-display font-extrabold">C</span>
            <span className="font-display text-xl font-extrabold tracking-tighter">Codevora</span>
          </Link>
          <DesktopNav />
          <div className="flex items-center gap-2">
            <SearchBar key={loc.pathname} />
            <Link to="/verify" data-testid="header-verify-btn" className="hidden md:inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-sm font-medium bg-bone-200 hover:bg-bone-300 transition-colors">
              <ShieldCheck size={14} /> Verify
            </Link>
            <UserMenu />
            <button data-testid="mobile-menu-btn" onClick={() => setOpen(!open)} className="lg:hidden p-2 rounded-md hover:bg-bone-200 transition-colors">
              {open ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>
        {open && <MobileMenu />}
      </header>
    </>
  );
}

function AnnouncementBar({ announcement }) {
  if (!announcement || !announcement.active) return null;
  return (
    <div data-testid="announcement-bar" className="bg-brand-ink text-bone-100 text-sm">
      <div className="wrap flex items-center justify-center gap-3 py-2.5">
        <span className="font-mono text-[11px] tracking-widest text-brand">LIVE</span>
        <span>{announcement.message}</span>
        {announcement.link && (
          <Link to={announcement.link} className="underline underline-offset-4 hover:text-brand transition-colors" data-testid="announcement-link">
            Explore →
          </Link>
        )}
      </div>
    </div>
  );
}

function DesktopNav() {
  return (
    <nav className="hidden lg:flex items-center gap-1">
      {NAV.map((n) => (
        <div key={n.label} className="relative group">
          <Link to={n.to} data-testid={`nav-${n.label.toLowerCase()}`} className="px-3 py-2 text-sm font-medium hover:text-brand transition-colors">
            {n.label}
          </Link>
          {n.children && (
            <div className="absolute left-0 top-full pt-2 opacity-0 pointer-events-none group-hover:opacity-100 group-hover:pointer-events-auto transition-opacity">
              <div className="min-w-[240px] bg-white border border-bone-300 rounded-xl shadow-xl p-2">
                {n.children.map((c) => (
                  <Link key={c.to} to={c.to} data-testid={`nav-${n.label.toLowerCase()}-sub-${c.label.toLowerCase().replace(/\s+/g, '-')}`} className="block px-3 py-2 text-sm rounded-md hover:bg-bone-100 hover:text-brand transition-colors">
                    {c.label}
                  </Link>
                ))}
              </div>
            </div>
          )}
        </div>
      ))}
    </nav>
  );
}

function SearchBar() {
  const [q, setQ] = React.useState("");
  const [results, setResults] = React.useState(null);

  const runSearch = async (e) => {
    e.preventDefault();
    if (!q.trim()) return;
    try {
      const r = await http.get(`/search?q=${encodeURIComponent(q)}`);
      setResults(r.data);
    } catch (err) {
      console.warn("Search failed:", err?.message || err);
    }
  };

  return (
    <>
      <form onSubmit={runSearch} className="hidden md:flex items-center gap-1 bg-white border border-bone-300 rounded-full px-3 py-1.5">
        <Search size={14} className="text-stone-500" />
        <input data-testid="global-search-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search..." className="bg-transparent text-sm w-32 focus:outline-none" />
      </form>
      {results && (
        <div className="absolute left-0 right-0 top-full border-b border-bone-300 bg-white z-40">
          <div className="wrap py-4">
            <div className="flex items-center justify-between mb-2">
              <div className="text-xs font-mono uppercase tracking-widest text-brand">Search results</div>
              <button onClick={() => setResults(null)} className="text-xs text-stone-500 hover:text-brand">Close</button>
            </div>
            <div className="grid md:grid-cols-3 gap-4 max-h-[50vh] overflow-y-auto">
              {Object.entries(results).map(([k, arr]) => arr.length > 0 && (
                <div key={k}>
                  <div className="text-xs font-mono uppercase mb-1 text-stone-600">{k}</div>
                  {arr.map((it) => (
                    <Link key={it.slug} to={`/${k === 'blog' ? 'blog' : k}/${it.slug}`} onClick={() => setResults(null)} data-testid={`search-result-${it.slug}`} className="block py-1 text-sm hover:text-brand">
                      {it.title}
                    </Link>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const nav = useNavigate();

  const handleLogout = async () => {
    await logout();
    nav("/");
  };

  if (!user) {
    return (
      <>
        <Link to="/login" data-testid="header-login-btn" className="hidden md:inline-flex px-4 py-2 rounded-full text-sm font-medium bg-bone-200 hover:bg-bone-300 transition-colors">
          Sign in
        </Link>
        <Link to="/start-project" data-testid="header-start-project-btn" className="hidden md:inline-flex px-4 py-2 rounded-full text-sm font-medium bg-brand text-white hover:bg-brand-hover transition-colors">
          Start a Project
        </Link>
      </>
    );
  }
  return (
    <div className="hidden md:flex items-center gap-2" data-testid="header-user-menu">
      {user.role === "admin" && (
        <Link to="/admin" data-testid="header-admin-link" className="px-4 py-2 rounded-full text-sm font-medium bg-brand text-white hover:bg-brand-hover transition-colors">Admin</Link>
      )}
      <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-white border border-bone-300">
        {user.picture ? (
          <img src={user.picture} alt={user.name} className="w-6 h-6 rounded-full" />
        ) : (
          <span className="w-6 h-6 rounded-full bg-brand text-white grid place-items-center text-xs font-bold">{(user.name || "?")[0].toUpperCase()}</span>
        )}
        <span className="text-sm font-medium max-w-[120px] truncate" data-testid="header-user-name">{user.name}</span>
      </div>
      <button onClick={handleLogout} data-testid="header-logout-btn" className="p-2 rounded-full hover:bg-bone-200 transition-colors" title="Sign out">
        <LogOut size={16} />
      </button>
    </div>
  );
}

function MobileMenu() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  return (
    <div className="lg:hidden bg-white border-t border-bone-300">
      <div className="wrap py-4 space-y-1">
        {NAV.map((n) => (
          <div key={n.label}>
            <Link to={n.to} className="block py-2 font-medium">{n.label}</Link>
            {n.children && (
              <div className="pl-4 space-y-1">
                {n.children.map((c) => (
                  <Link key={c.to} to={c.to} className="block py-1 text-sm text-stone-600">{c.label}</Link>
                ))}
              </div>
            )}
          </div>
        ))}
        <div className="pt-3 flex gap-2">
          <Link to="/verify" className="flex-1 text-center px-3 py-2 rounded-full bg-bone-200 text-sm">Verify</Link>
          {user ? (
            <button onClick={async () => { await logout(); nav("/"); }} data-testid="mobile-logout-btn" className="flex-1 px-3 py-2 rounded-full bg-brand-ink text-white text-sm">Sign out ({user.name})</button>
          ) : (
            <>
              <Link to="/login" data-testid="mobile-login-btn" className="flex-1 text-center px-3 py-2 rounded-full bg-bone-200 text-sm">Sign in</Link>
              <Link to="/start-project" className="flex-1 text-center px-3 py-2 rounded-full bg-brand text-white text-sm">Start a Project</Link>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
