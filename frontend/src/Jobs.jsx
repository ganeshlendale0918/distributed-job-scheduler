import { useEffect, useState } from "react";
import {
  ArrowLeft,
  Clock3,
  Eye,
  RefreshCw,
  Search,
  XCircle,
} from "lucide-react";

import { getJobs } from "./services/api";


// ============================================================
// STATUS BADGE
// ============================================================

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

    retrying:
      "bg-orange-500/10 text-orange-400 border-orange-500/20",

    scheduled:
      "bg-violet-500/10 text-violet-400 border-violet-500/20",

    unknown:
      "bg-slate-500/10 text-slate-400 border-slate-500/20",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
        styles[normalizedStatus] || styles.unknown
      }`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />

      {status || "Unknown"}
    </span>
  );
}


// ============================================================
// JOBS PAGE
// ============================================================

function Jobs() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");


  // ==========================================================
  // LOAD JOBS
  // ==========================================================

  async function loadJobs(initial = false) {
    try {
      if (initial) {
        setLoading(true);
      } else {
        setRefreshing(true);
      }

      const data = await getJobs();

      console.log("JOBS API RESPONSE:", data);
      console.log("IS ARRAY:", Array.isArray(data));

      let normalizedJobs = [];

      if (Array.isArray(data)) {
        normalizedJobs = data;
      } else if (Array.isArray(data?.jobs)) {
        normalizedJobs = data.jobs;
      } else {
        console.warn(
          "Unexpected jobs API response format:",
          data
        );
      }

      setJobs(normalizedJobs);
      setError(null);
    } catch (err) {
      console.error("Jobs load failed:", err);

      setError("Unable to load jobs from backend");
    } finally {
      if (initial) {
        setLoading(false);
      } else {
        setRefreshing(false);
      }
    }
  }


  // ==========================================================
  // INITIAL LOAD + AUTO REFRESH
  // ==========================================================

  useEffect(() => {
    let mounted = true;

    async function fetchInitialJobs() {
      try {
        setLoading(true);

        const data = await getJobs();

        console.log("JOBS API RESPONSE:", data);
        console.log("IS ARRAY:", Array.isArray(data));

        if (!mounted) {
          return;
        }

        let normalizedJobs = [];

        if (Array.isArray(data)) {
          normalizedJobs = data;
        } else if (Array.isArray(data?.jobs)) {
          normalizedJobs = data.jobs;
        } else {
          console.warn(
            "Unexpected jobs API response format:",
            data
          );
        }

        setJobs(normalizedJobs);
        setError(null);
      } catch (err) {
        console.error("Jobs initial load failed:", err);

        if (mounted) {
          setError("Unable to load jobs from backend");
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    }

    fetchInitialJobs();

    const interval = setInterval(() => {
      if (mounted) {
        loadJobs(false);
      }
    }, 3000);

    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, []);


  // ==========================================================
  // SEARCH
  // ==========================================================

  const filteredJobs = jobs.filter((job) => {
    const query = search.toLowerCase().trim();

    if (!query) {
      return true;
    }

    return (
      String(job.name || "")
        .toLowerCase()
        .includes(query) ||

      String(job.id || "")
        .toLowerCase()
        .includes(query) ||

      String(job.status || "")
        .toLowerCase()
        .includes(query) ||

      String(job.worker_id || "")
        .toLowerCase()
        .includes(query)
    );
  });


  // ==========================================================
  // SORT
  // ==========================================================

  const sortedJobs = [...filteredJobs].sort(
    (a, b) =>
      new Date(b.created_at || 0) -
      new Date(a.created_at || 0)
  );


  // ==========================================================
  // RENDER
  // ==========================================================

  return (
    <div className="min-h-screen bg-slate-950 text-slate-200">

      {/* ======================================================
          SIDEBAR
          ====================================================== */}

      <aside className="fixed inset-y-0 left-0 hidden w-64 border-r border-slate-800 bg-slate-950 lg:block">

        <div className="flex h-full flex-col">

          {/* Logo */}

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


          {/* Navigation */}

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


          {/* System Status */}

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


      {/* ======================================================
          MAIN
          ====================================================== */}

      <main className="lg:pl-64">

        {/* ====================================================
            HEADER
            ==================================================== */}

        <header className="sticky top-0 z-10 border-b border-slate-800 bg-slate-950/90 backdrop-blur">

          <div className="flex h-20 items-center justify-between px-4 sm:px-6 lg:px-8">

            <div>

              <h2 className="text-lg font-semibold text-white">
                Jobs
              </h2>

              <p className="text-xs text-slate-500">
                Monitor and inspect scheduled jobs
              </p>

            </div>


            <button
              onClick={() => loadJobs(false)}
              disabled={refreshing}
              title="Refresh jobs"
              className="rounded-lg border border-slate-800 p-2 text-slate-400 transition hover:bg-slate-900 hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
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


        {/* ====================================================
            CONTENT
            ==================================================== */}

        <div className="mx-auto max-w-7xl space-y-6 p-4 sm:p-6 lg:p-8">


          {/* Connection State */}

          {loading && (

            <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 px-5 py-3 text-sm text-blue-400">
              Loading jobs...
            </div>

          )}


          {error && (

            <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-5 py-3 text-sm text-red-400">
              {error}
            </div>

          )}


          {/* ==================================================
              JOB TABLE
              ================================================== */}

          <section className="rounded-xl border border-slate-800 bg-slate-900/50">

            {/* Header */}

            <div className="flex flex-col gap-4 border-b border-slate-800 px-5 py-5 sm:flex-row sm:items-center sm:justify-between">

              <div>

                <h3 className="font-semibold text-white">
                  All Jobs
                </h3>

                <p className="mt-1 text-xs text-slate-500">
                  {sortedJobs.length} job
                  {sortedJobs.length === 1 ? "" : "s"}
                  {" "}found
                </p>

              </div>


              {/* Search */}

              <div className="relative w-full sm:w-80">

                <Search
                  size={16}
                  className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"
                />

                <input
                  type="text"
                  placeholder="Search jobs..."
                  value={search}
                  onChange={(event) =>
                    setSearch(event.target.value)
                  }
                  className="w-full rounded-lg border border-slate-800 bg-slate-950 py-2.5 pl-9 pr-4 text-sm text-slate-200 outline-none placeholder:text-slate-600 focus:border-blue-500/50"
                />

              </div>

            </div>


            {/* Table */}

            <div className="overflow-x-auto">

              <table className="w-full min-w-[900px] text-left">

                <thead>

                  <tr className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-600">

                    <th className="px-5 py-3 font-medium">
                      Job
                    </th>

                    <th className="px-5 py-3 font-medium">
                      Status
                    </th>

                    <th className="px-5 py-3 font-medium">
                      Attempts
                    </th>

                    <th className="px-5 py-3 font-medium">
                      Worker
                    </th>

                    <th className="px-5 py-3 font-medium">
                      Created
                    </th>

                    <th className="px-5 py-3 font-medium">
                      Job ID
                    </th>

                  </tr>

                </thead>


                <tbody className="divide-y divide-slate-800">

                  {sortedJobs.length === 0 ? (

                    <tr>

                      <td
                        colSpan="6"
                        className="px-5 py-12 text-center"
                      >

                        <div className="flex flex-col items-center">

                          <XCircle
                            size={28}
                            className="text-slate-700"
                          />

                          <p className="mt-3 text-sm text-slate-500">

                            {loading
                              ? "Loading jobs..."
                              : search
                                ? "No jobs match your search"
                                : "No jobs found"}

                          </p>

                        </div>

                      </td>

                    </tr>

                  ) : (

                    sortedJobs.map((job) => (

                      <tr
                        key={job.id}
                        className="transition hover:bg-slate-900"
                      >

                        {/* Job */}

                        <td className="px-5 py-4">

                          <div className="flex items-center gap-3">

                            <div className="rounded-lg bg-blue-500/10 p-2 text-blue-400">

                              <Clock3 size={16} />

                            </div>

                            <div>

                              <p className="text-sm font-medium text-slate-200">
                                {job.name || "Unnamed Job"}
                              </p>

                            </div>

                          </div>

                        </td>


                        {/* Status */}

                        <td className="px-5 py-4">

                          <StatusBadge
                            status={job.status}
                          />

                        </td>


                        {/* Attempts */}

                        <td className="px-5 py-4 text-sm text-slate-400">

                          {job.attempts ?? 0}
                          {" / "}
                          {job.max_attempts ?? 0}

                        </td>


                        {/* Worker */}

                        <td className="px-5 py-4 text-sm text-slate-400">

                          {job.worker_id || "—"}

                        </td>


                        {/* Created */}

                        <td className="px-5 py-4 text-sm text-slate-500">

                          {job.created_at
                            ? new Date(
                                job.created_at
                              ).toLocaleString()
                            : "—"}

                        </td>


                        {/* Job ID */}

                        <td className="px-5 py-4">

                          <div className="flex items-center gap-2">

                            <code
                              title={String(job.id)}
                              className="text-xs text-slate-500"
                            >
                              {String(job.id).substring(0, 8)}...
                            </code>


                            {/* View Job */}

                            <a
                              href={`/jobs/${job.id}`}
                              title="View job"
                              className="rounded-md p-1.5 text-slate-600 transition hover:bg-slate-800 hover:text-slate-300"
                            >
                              <Eye size={15} />
                            </a>

                          </div>

                        </td>

                      </tr>

                    ))

                  )}

                </tbody>

              </table>

            </div>

          </section>


          {/* ==================================================
              FOOTER
              ================================================== */}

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


export default Jobs;