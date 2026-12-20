import React, { useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { Download, Github, RefreshCw, Server, ShieldCheck, Smartphone, WifiOff } from "lucide-react";
import Layout from "./components/Layout";
import { Button, EmptyState, Input, Spinner } from "./components/ui";
import { getApiBase, setApiBase } from "./lib/api";
import { useApiGet } from "./lib/hooks";
import DashboardPage from "./pages/DashboardPage";
import EvidencePage from "./pages/EvidencePage";
import EvidenceDetailPage from "./pages/EvidenceDetailPage";
import VerificationPage from "./pages/VerificationPage";
import ImportPage from "./pages/ImportPage";
import ProcessingPage from "./pages/ProcessingPage";
import RecordsPage from "./pages/RecordsPage";
import ReconciliationPage from "./pages/ReconciliationPage";
import DiscrepanciesPage from "./pages/DiscrepanciesPage";
import ExportsPage from "./pages/ExportsPage";
import SearchPage from "./pages/SearchPage";
import SettingsPage from "./pages/SettingsPage";
import BackupsPage from "./pages/BackupsPage";
import HelpPage from "./pages/HelpPage";

const REPO_URL = "https://github.com/deskamarx/business-proof-intelligence-app";
const APK_URL = `${REPO_URL}/releases/latest/download/BPI-android-release.apk`;
// Vite injects BASE_URL for project-site deploys such as GitHub Pages.
const ROUTER_BASENAME = import.meta.env.BASE_URL.replace(/\/$/, "") || "/";

function Aurora() {
  return (
    <div className="aurora" aria-hidden="true">
      <span className="a1" />
      <span className="a2" />
      <span className="a3" />
      <span className="a4" />
    </div>
  );
}

function BackendOffline({ detail, onRetry }: { detail: string | null; onRetry: () => void }) {
  const reason = detail || "No backend answered at /api/health.";
  const [base, setBase] = useState(getApiBase());
  const [formError, setFormError] = useState<string | null>(null);

  const connect = (event: React.FormEvent) => {
    event.preventDefault();
    try {
      setBase(setApiBase(base));
      setFormError(null);
      onRetry();
    } catch (error: any) {
      setFormError(error?.message || "Enter a valid backend URL");
    }
  };

  return (
    <div className="offline-shell">
      <Aurora />
      <main className="offline-card">
        <div className="offline-brand">
          <span className="brand-mark large">BPI</span>
          <div>
            <strong>Business Proof Intelligence</strong>
            <span>Local-first evidence system</span>
          </div>
        </div>

        <span className="eyebrow">Backend not connected</span>
        <h1>This page is the interface,<br /><em>connect the local engine.</em></h1>
        <p className="offline-lead">
          GitHub Pages hosts the React frontend only. BPI normally runs its FastAPI backend,
          SQLite vault and OCR engine on your own machine or on a deployed host.
          <span className="offline-detail">{reason}</span>
        </p>

        <form className="offline-connect" onSubmit={connect}>
          <label htmlFor="bpi-api-base">Connect a running BPI engine</label>
          <div className="offline-connect-row">
            <Input
              id="bpi-api-base"
              value={base}
              onChange={(event) => setBase(event.target.value)}
              placeholder="http://127.0.0.1:8722 or https://your-api.example.com"
              inputMode="url"
              autoComplete="url"
            />
            <Button type="submit" variant="primary" icon={<Server size={15} />}>Connect</Button>
          </div>
          {formError && <span className="offline-connect-error">{formError}</span>}
          <span className="offline-connect-hint">
            Saved only in this browser. Start the backend locally, use the engine inside the
            Android app on <code>127.0.0.1:8722</code>, or enter a deployed API URL. The backend
            must allow this page's origin in <code>BPI_CORS_ORIGINS</code>.
          </span>
        </form>

        <div className="offline-actions">
          <a className="btn btn-primary btn-md" href={APK_URL}>
            <Download size={15} /> Download Android APK
          </a>
          <a className="btn btn-md" href={REPO_URL} target="_blank" rel="noreferrer">
            <Github size={15} /> Source &amp; deploy guide
          </a>
          <Button icon={<RefreshCw size={15} />} onClick={onRetry}>Retry connection</Button>
        </div>

        <div className="offline-grid">
          <div>
            <Smartphone size={18} />
            <h3>Offline Android app</h3>
            <p>Signed APK with embedded Python, SQLite and Tesseract OCR for English, Bengali and Simplified Chinese.</p>
          </div>
          <div>
            <Server size={18} />
            <h3>Run the web app</h3>
            <p>Start the FastAPI backend locally, or deploy the included Docker, Render and Modal recipes.</p>
          </div>
          <div>
            <ShieldCheck size={18} />
            <h3>Local by design</h3>
            <p>No remote AI calls unless you explicitly enable cloud AI and consent for an image.</p>
          </div>
        </div>

        <p className="offline-note">
          <WifiOff size={13} />
          Current target: <code>{getApiBase() || "same origin"}</code>. You can also bake a
          default into a build with <code>VITE_API_BASE=https://your-api</code>.
        </p>
      </main>
    </div>
  );
}

function NotFound() {
  return (
    <div className="not-found">
      <EmptyState
        title="Page not found"
        message="That route does not exist. Return to the command centre."
        action={<Link to="/"><Button variant="primary">Back to dashboard</Button></Link>}
      />
    </div>
  );
}

function BackendGate() {
  const health = useApiGet<any>("/api/health");

  if (health.loading && !health.data) {
    return (
      <div className="offline-shell">
        <Aurora />
        <div className="offline-loading"><Spinner label="Connecting to local engine…" /></div>
      </div>
    );
  }

  if (health.error || health.data?.status !== "ok") {
    return <BackendOffline detail={health.error} onRetry={health.reload} />;
  }

  return (
    <BrowserRouter basename={ROUTER_BASENAME}>
      <Layout>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/evidence" element={<EvidencePage />} />
          <Route path="/evidence/:id" element={<EvidenceDetailPage />} />
          <Route path="/verification" element={<VerificationPage />} />
          <Route path="/imports" element={<ImportPage />} />
          <Route path="/processing" element={<ProcessingPage />} />
          <Route path="/sales" element={<RecordsPage type="sales" />} />
          <Route path="/purchases" element={<RecordsPage type="purchases" />} />
          <Route path="/transactions" element={<RecordsPage type="transactions" />} />
          <Route path="/inventory" element={<RecordsPage type="inventory" />} />
          <Route path="/imei" element={<RecordsPage type="imei" />} />
          <Route path="/customers" element={<RecordsPage type="customers" />} />
          <Route path="/suppliers" element={<RecordsPage type="suppliers" />} />
          <Route path="/products" element={<RecordsPage type="products" />} />
          <Route path="/conversations" element={<RecordsPage type="conversations" />} />
          <Route path="/reconciliation" element={<ReconciliationPage />} />
          <Route path="/discrepancies" element={<DiscrepanciesPage />} />
          <Route path="/exports" element={<ExportsPage />} />
          <Route path="/backups" element={<BackupsPage />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/help" element={<HelpPage />} />
          <Route path="/dashboard" element={<Navigate to="/" replace />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default function App() {
  return <BackendGate />;
}
