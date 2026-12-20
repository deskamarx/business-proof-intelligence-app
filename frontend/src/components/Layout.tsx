import React, { useEffect, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  Activity, ArrowLeftRight, BadgeCheck, BookOpen, Boxes, Building2, CircleDollarSign,
  FileSpreadsheet, Fingerprint, Images, LayoutDashboard, Menu, MessagesSquare, PackageSearch,
  Search, Settings as SettingsIcon, ShieldCheck, Smartphone, Truck, UploadCloud, Users, X,
} from "lucide-react";
import { useApiGet, usePolling } from "../lib/hooks";

const NAV = [
  {
    label: "Overview",
    items: [
      { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
      { to: "/evidence", label: "Evidence Explorer", icon: Images },
      { to: "/verification", label: "Verification Workbench", icon: BadgeCheck },
    ],
  },
  {
    label: "Ingest & Process",
    items: [
      { to: "/imports", label: "Import Manager", icon: UploadCloud },
      { to: "/processing", label: "Processing Centre", icon: Activity },
    ],
  },
  {
    label: "Business Records",
    items: [
      { to: "/sales", label: "Sales", icon: CircleDollarSign },
      { to: "/purchases", label: "Purchases", icon: Truck },
      { to: "/transactions", label: "Transactions", icon: ArrowLeftRight },
      { to: "/inventory", label: "Inventory", icon: Boxes },
      { to: "/imei", label: "IMEI Register", icon: Smartphone },
      { to: "/customers", label: "Customers", icon: Users },
      { to: "/suppliers", label: "Suppliers", icon: Building2 },
      { to: "/products", label: "Products", icon: PackageSearch },
      { to: "/conversations", label: "Conversations", icon: MessagesSquare },
    ],
  },
  {
    label: "Trust & Reconciliation",
    items: [
      { to: "/reconciliation", label: "Reconciliation", icon: ShieldCheck },
      { to: "/discrepancies", label: "Discrepancies", icon: ShieldCheck },
    ],
  },
  {
    label: "Output & System",
    items: [
      { to: "/exports", label: "Reports & Exports", icon: FileSpreadsheet },
      { to: "/search", label: "Global Search", icon: Search },
      { to: "/backups", label: "Backups", icon: ShieldCheck },
      { to: "/settings", label: "Settings & System", icon: SettingsIcon },
      { to: "/help", label: "How It Works", icon: BookOpen },
    ],
  },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [term, setTerm] = useState("");
  const navigate = useNavigate();
  const location = useLocation();
  const { data: health } = useApiGet<any>("/api/health");
  const { data: processing, reload } = useApiGet<any>("/api/processing/status");
  usePolling(reload, 6000, true);

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  const worker = processing || {};
  const total = worker.evidence_total || 0;
  const processed = worker.evidence_processed || 0;
  const healthy = health?.status === "ok";

  const submitSearch = (event: React.FormEvent) => {
    event.preventDefault();
    if (term.trim()) navigate(`/search?q=${encodeURIComponent(term.trim())}`);
  };

  return (
    <div className="app-shell">
      <div className="aurora" aria-hidden="true">
        <span className="a1" />
        <span className="a2" />
        <span className="a3" />
        <span className="a4" />
      </div>

      <header className="topbar">
        <button className="menu-btn" onClick={() => setOpen(true)} aria-label="Open menu">
          <Menu size={20} />
        </button>
        <NavLink to="/" className="brand" aria-label="Business Proof Intelligence home">
          <span className="brand-mark">BPI</span>
          <span className="brand-text">
            <strong>Business Proof</strong>
            <span>Intelligence</span>
          </span>
        </NavLink>

        <form className="global-search" onSubmit={submitSearch}>
          <Search size={15} />
          <input
            value={term}
            onChange={(event) => setTerm(event.target.value)}
            placeholder="Search proof IDs, invoices, IMEIs, customers, OCR text…"
            aria-label="Global search"
          />
          <kbd>Enter</kbd>
        </form>

        <div className="topbar-right">
          <NavLink to="/verification" className="worker-pill" title="Open verification workbench">
            <span className={`dot ${worker.running ? (worker.paused ? "dot-amber" : "dot-green") : "dot-grey"}`} />
            {worker.running ? (worker.paused ? "OCR paused" : worker.current_proof_id ? `OCR ${worker.current_proof_id}` : "OCR ready") : "OCR idle"}
          </NavLink>
          <span className="live-pill" title={healthy ? "Local engine responding" : "Local engine unavailable"}>
            <i style={healthy ? undefined : { background: "var(--coral)", boxShadow: "0 0 10px rgba(251,100,116,.9)" }} />
            {healthy ? "Live" : "Offline"}
          </span>
        </div>
      </header>

      <aside className={`sidebar ${open ? "open" : ""}`}>
        <button className="sidebar-close" onClick={() => setOpen(false)} aria-label="Close menu">
          <X size={18} />
        </button>
        <div className="sidebar-intro">
          <span className="eyebrow">Evidence system</span>
          <p>Local-first records. Every figure below traces back to a permanently preserved proof.</p>
        </div>

        <nav className="nav">
          {NAV.map((group) => (
            <div key={group.label} className="nav-group">
              <div className="nav-label">{group.label}</div>
              {group.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
                >
                  <item.icon size={16} />
                  <span>{item.label}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-foot">
          <h4>Local data</h4>
          <div className="local-pill">
            <span className={`dot ${healthy ? "dot-green" : "dot-red"}`} />
            <span>Engine <strong>{health?.version ? `v${health.version}` : "…"}</strong></span>
          </div>
          <div className="mini-progress">
            <span>{processed.toLocaleString()} / {total.toLocaleString()} processed</span>
            <div className="progress">
              <div className="progress-fill" style={{ width: `${total ? (processed / total) * 100 : 0}%` }} />
            </div>
          </div>
        </div>
      </aside>

      {open && <div className="sidebar-scrim" onClick={() => setOpen(false)} />}

      <div className="main">
        <main className="content">{children}</main>
      </div>

      <footer className="app-footer">
        <span className="footer-line"><Fingerprint size={12} /> Business Proof Intelligence <span className="footer-dot" /> Local-first</span>
        <span className="footer-line">Evidence never leaves this computer <span className="footer-dot" /> Proof IDs are permanent</span>
      </footer>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
  eyebrow,
}: {
  title: string;
  subtitle?: React.ReactNode;
  actions?: React.ReactNode;
  eyebrow?: string;
}) {
  return (
    <div className="page-head">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {subtitle && <p className="page-subtitle">{subtitle}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
  );
}
