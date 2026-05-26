import React from "react";
import { createRoot } from "react-dom/client";
import { AlertTriangle, CheckCircle2, FileSearch, Link, Loader2, ShieldX, UploadCloud } from "lucide-react";
import "./styles.css";

type Status = "verified" | "inaccurate" | "false";

type Evidence = {
  title: string;
  url: string;
  snippet: string;
};

type CheckedClaim = {
  claim: string;
  status: Status;
  confidence: number;
  corrected_fact?: string | null;
  explanation: string;
  evidence: Evidence[];
};

type Report = {
  file_name: string;
  page_count: number;
  total_claims: number;
  summary: Record<Status, number>;
  claims: CheckedClaim[];
};

const apiHostname = window.location.hostname === "localhost" ? "127.0.0.1" : window.location.hostname;
const DEFAULT_API_URL = `${window.location.protocol}//${apiHostname}:8000`;
const API_URL = (import.meta.env.VITE_API_URL ?? DEFAULT_API_URL).replace(/\/$/, "");

function App() {
  const [file, setFile] = React.useState<File | null>(null);
  const [report, setReport] = React.useState<Report | null>(null);
  const [error, setError] = React.useState("");
  const [loading, setLoading] = React.useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!file) return;

    setLoading(true);
    setError("");
    setReport(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(`${API_URL}/api/fact-check`, {
        method: "POST",
        body: formData,
      });

      const payload = await readResponsePayload(response);
      if (!response.ok) {
        throw new Error(payload.detail ?? "Fact-checking failed.");
      }
      setReport(payload);
    } catch (err) {
      if (err instanceof TypeError) {
        setError("Cannot reach the backend API. Start both servers with `npm run dev` from the project root.");
      } else {
        setError(err instanceof Error ? err.message : "Something went wrong.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="shell">
      <section className="workbench">
        <div className="panel upload-panel">
          <div className="brand">
            <FileSearch size={30} />
            <div>
              <h1>Fact-Check Agent</h1>
              <p>Upload a marketing PDF and get a source-backed truth report.</p>
            </div>
          </div>

          <form onSubmit={submit} className="upload-form">
            <label className="dropzone">
              <UploadCloud size={34} />
              <span>{file ? file.name : "Choose a PDF"}</span>
              <input
                type="file"
                accept="application/pdf"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
            </label>
            <button type="submit" disabled={!file || loading}>
              {loading ? <Loader2 className="spin" size={18} /> : <FileSearch size={18} />}
              {loading ? "Checking live sources..." : "Run fact-check"}
            </button>
          </form>

          {error && <div className="error">{error}</div>}
        </div>

        <div className="panel status-panel">
          <h2>Review Queue</h2>
          <div className="metric-grid">
            <Metric label="Verified" value={report?.summary.verified ?? 0} status="verified" />
            <Metric label="Inaccurate" value={report?.summary.inaccurate ?? 0} status="inaccurate" />
            <Metric label="False" value={report?.summary.false ?? 0} status="false" />
          </div>
          <div className="meta">
            <span>{report ? report.file_name : "No PDF checked yet"}</span>
            <span>{report ? `${report.page_count} pages` : "Waiting for upload"}</span>
          </div>
        </div>
      </section>

      <section className="results">
        {!report && !loading && (
          <div className="empty">
            <FileSearch size={42} />
            <p>The report will appear here with verdicts, corrected facts, and links to evidence.</p>
          </div>
        )}
        {loading && (
          <div className="empty">
            <Loader2 className="spin" size={42} />
            <p>Extracting claims, searching the web, and comparing evidence.</p>
          </div>
        )}
        {report?.claims.map((item, index) => (
          <ClaimCard key={`${item.claim}-${index}`} item={item} index={index + 1} />
        ))}
      </section>
    </main>
  );
}

async function readResponsePayload(response: Response) {
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    return response.json();
  }

  const text = await response.text();
  if (response.status === 500 && text.toLowerCase().includes("internal server error")) {
    return {
      detail: "The backend returned an internal error. Restart the server with `npm run dev` and check the terminal for the backend error.",
    };
  }

  return {
    detail: text || `Request failed with status ${response.status}.`,
  };
}

function Metric({ label, value, status }: { label: string; value: number; status: Status }) {
  return (
    <div className={`metric ${status}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function ClaimCard({ item, index }: { item: CheckedClaim; index: number }) {
  const Icon = item.status === "verified" ? CheckCircle2 : item.status === "inaccurate" ? AlertTriangle : ShieldX;
  return (
    <article className="claim-card">
      <div className="claim-head">
        <span className="claim-index">#{index}</span>
        <span className={`badge ${item.status}`}>
          <Icon size={16} />
          {item.status}
        </span>
        <span className="confidence">{Math.round(item.confidence * 100)}% confidence</span>
      </div>
      <h3>{item.claim}</h3>
      <p>{item.explanation}</p>
      {item.corrected_fact && (
        <div className="correction">
          <strong>Corrected fact</strong>
          <span>{item.corrected_fact}</span>
        </div>
      )}
      <div className="evidence-list">
        {item.evidence.slice(0, 3).map((source) => (
          <a href={source.url} target="_blank" rel="noreferrer" className="evidence" key={source.url || source.title}>
            <Link size={15} />
            <span>{source.title}</span>
          </a>
        ))}
      </div>
    </article>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
