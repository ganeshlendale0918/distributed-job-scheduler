import { useEffect, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  Clock3,
  Database,
  RefreshCw,
  Server,
  XCircle,
} from "lucide-react";

import { getJob } from "./services/api";

function StatusBadge({ status }) {
  const normalizedStatus = String(status || "").toLowerCase();

  const styles = {
    completed:
      "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",

    pending:
      "bg-amber-500/10 text-amber-400 border-amber-500/20",

    running:
      "bg-blue-500/10 text-blue-400 border-blue-500/20",

    failed:
      "bg-red-500/10 text-red-400 border-red-500/20",

    cancelled:
      "bg-slate-500/10 text-slate-400 border-slate-500/20",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium ${
        styles[normalizedStatus] ||
        "bg-slate-500/10 text-slate-400 border-slate-500/20"
      }`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {status || "Unknown"}
    </span>
  );
}

function InfoCard({ label, value, icon: Icon }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">

      <div className="flex items-center gap-2">

        {Icon && (
          <Icon
            size={16}
            className="text-slate-500"
          />
        )}

        <p className="text-xs uppercase tracking-wider text-slate-600">
          {label}
        </p>

      </div>

      <p className="mt-3 break-all text-sm font-medium text-slate-200">
        {value || "—"}
      </p>

    </div>
  );
}

function JobDetails({ jobId }) {
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  async function loadJob(initial = false) {
    try {
      if (initial) {
        setLoading(true);
      } else {
        setRefreshing(true);
      }

      const data = await getJob(jobId);

      setJob(data);
      setError(null);
    } catch (err) {
      console.error("Job details load failed:", err);
      setError("Unable to load job details");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    if (!jobId) {
      setError("Invalid job ID");
      setLoading(false);
      return;
    }

    loadJob(true);

    const interval = setInterval(() => {
      loadJob(false);
    }, 3000);

    return () => clearInterval(interval);
  }, [jobId]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-200">

      {/* Sidebar */}

      <aside className="fixed inset-y-0 left-0 hidden w-64 border-r border-slate-800 bg-slate-950 lg:block">

        <div className="flex h-full flex-col">

          <div className="flex h-20 items-center gap-3 border-b border-slate-800 px-6">

            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600">
              <Clock3 size={21} />
            </div>

            <div>
              <h1 className="text-sm font-semibold text-white">
                Job Scheduler
              </h1>

              <p className="text-xs text-slate-500">
                Distributed System
              </p>
            </div>

          </div>

          <nav className="flex-1 space-y-1 px-3 py-5">

            <p className="px-3 pb-2 text-xs font-semibold uppercase tracking-wider text-slate-600">
              Main
            </p>

            <a
              href="/"
              className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 transition hover:bg-slate-900 hover:text-white"
            >
              <ArrowLeft size={18} />
              Dashboard
            </a>

            <a
              href="/jobs"
              className="flex items-center gap-3 rounded-lg bg-blue-600/10 px-3 py-2.5 text-sm font-medium text-blue-400"
            >
              <Clock3 size={18} />
              Jobs
            </a>

          </nav>

          <div className="border-t border-slate-800 p-4">

            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3">

              <div className="flex items-center gap-2">

                <span className="h-2 w-2 rounded-full bg-emerald-400" />

                <span className="text-xs font-medium text-emerald-400">
                  API Connected
                </span>

              </div>

              <p className="mt-1 text-xs text-slate-500">
                Live job data
              </p>

            </div>

          </div>

        </div>

      </aside>

      {/* Main */}

      <main className="lg:pl-64">

        <header className="sticky top-0 z-10 border-b border-slate-800 bg-slate-950/90 backdrop-blur">

          <div className="flex h-20 items-center justify-between px-4 sm:px-6 lg:px-8">

            <div>

              <h2 className="text-lg font-semibold text-white">
                Job Details
              </h2>

              <p className="text-xs text-slate-500">
                Inspect job execution information
              </p>

            </div>

            <button
              onClick={() => loadJob(false)}
              disabled={refreshing}
              className="rounded-lg border border-slate-800 p-2 text-slate-400 transition hover:bg-slate-900 hover:text-white disabled:opacity-50"
            >
              <RefreshCw
                size={17}
                className={
                  refreshing
                    ? "animate-spin"
                    : ""
                }
              />
            </button>

          </div>

        </header>

        <div className="mx-auto max-w-6xl space-y-6 p-4 sm:p-6 lg:p-8">

          <a
            href="/jobs"
            className="inline-flex items-center gap-2 text-sm text-slate-500 transition hover:text-white"
          >
            <ArrowLeft size={16} />
            Back to Jobs
          </a>

          {loading && (
            <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 px-5 py-3 text-sm text-blue-400">
              Loading job details...
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-5 py-3 text-sm text-red-400">
              {error}
            </div>
          )}

          {job && (

            <>
              {/* Job Header */}

              <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">

                <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">

                  <div className="flex items-start gap-4">

                    <div className="rounded-xl bg-blue-500/10 p-3 text-blue-400">
                      <Clock3 size={24} />
                    </div>

                    <div>

                      <h3 className="text-xl font-semibold text-white">
                        {job.name}
                      </h3>

                      <p className="mt-1 break-all font-mono text-xs text-slate-600">
                        {job.id}
                      </p>

                    </div>

                  </div>

                  <StatusBadge status={job.status} />

                </div>

              </section>

              {/* Information */}

              <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">

                <InfoCard
                  label="Status"
                  value={job.status}
                  icon={CheckCircle2}
                />

                <InfoCard
                  label="Attempts"
                  value={`${job.attempts} / ${job.max_attempts}`}
                  icon={RefreshCw}
                />

                <InfoCard
                  label="Priority"
                  value={job.priority}
                  icon={Clock3}
                />

                <InfoCard
                  label="Worker"
                  value={job.worker_id}
                  icon={Server}
                />

              </section>

              {/* Execution Information */}

              <section className="rounded-xl border border-slate-800 bg-slate-900/50">

                <div className="border-b border-slate-800 px-5 py-4">

                  <h3 className="font-semibold text-white">
                    Execution Information
                  </h3>

                  <p className="mt-1 text-xs text-slate-500">
                    Job lifecycle and worker state
                  </p>

                </div>

                <div className="grid gap-4 p-5 sm:grid-cols-2">

                  <InfoCard
                    label="Created At"
                    value={
                      job.created_at
                        ? new Date(
                            job.created_at
                          ).toLocaleString()
                        : null
                    }
                    icon={Clock3}
                  />

                  <InfoCard
                    label="Updated At"
                    value={
                      job.updated_at
                        ? new Date(
                            job.updated_at
                          ).toLocaleString()
                        : null
                    }
                    icon={RefreshCw}
                  />

                  <InfoCard
                    label="Scheduled At"
                    value={
                      job.scheduled_at
                        ? new Date(
                            job.scheduled_at
                          ).toLocaleString()
                        : "Immediate"
                    }
                    icon={Clock3}
                  />

                  <InfoCard
                    label="Lease Expires"
                    value={
                      job.lease_expires_at
                        ? new Date(
                            job.lease_expires_at
                          ).toLocaleString()
                        : null
                    }
                    icon={Server}
                  />

                </div>

              </section>

              {/* Payload */}

              <section className="rounded-xl border border-slate-800 bg-slate-900/50">

                <div className="flex items-center gap-2 border-b border-slate-800 px-5 py-4">

                  <Database
                    size={17}
                    className="text-slate-500"
                  />

                  <div>

                    <h3 className="font-semibold text-white">
                      Payload
                    </h3>

                    <p className="mt-1 text-xs text-slate-500">
                      Data submitted with this job
                    </p>

                  </div>

                </div>

                <div className="p-5">

                  <pre className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-950 p-5 text-xs leading-6 text-slate-400">
                    {JSON.stringify(
                      job.payload || {},
                      null,
                      2
                    )}
                  </pre>

                </div>

              </section>

              {/* Error */}

              {job.last_error && (

                <section className="rounded-xl border border-red-500/20 bg-red-500/5">

                  <div className="flex items-center gap-2 border-b border-red-500/10 px-5 py-4">

                    <XCircle
                      size={17}
                      className="text-red-400"
                    />

                    <h3 className="font-semibold text-red-400">
                      Last Error
                    </h3>

                  </div>

                  <div className="p-5">

                    <pre className="overflow-x-auto whitespace-pre-wrap text-sm text-red-300">
                      {job.last_error}
                    </pre>

                  </div>

                </section>

              )}

            </>
          )}

          <footer className="flex flex-col justify-between gap-2 border-t border-slate-800 pt-5 text-xs text-slate-600 sm:flex-row">

            <span>
              Distributed Job Scheduler
            </span>

            <span>
              PostgreSQL • Redis • FastAPI • Python Workers
            </span>

          </footer>

        </div>

      </main>

    </div>
  );
}

export default JobDetails;