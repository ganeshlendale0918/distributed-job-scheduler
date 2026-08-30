import { useCallback, useEffect, useState } from "react";

import Jobs from "./Jobs";
import JobDetails from "./JobDetails";
import Queues from "./Queues";
import DLQ from "./DLQ";

import {
  getHealth,
  getMetrics,
  getJobs,
} from "./services/api";

import {
  Activity,
  BarChart3,
  CheckCircle2,
  Clock3,
  Database,
  Gauge,
  HardDrive,
  ListTodo,
  Menu,
  Play,
  RefreshCw,
  Server,
  Settings,
  ShieldCheck,
  XCircle,
  Zap,
} from "lucide-react";


// ============================================================
// STATUS BADGE
// ============================================================

function StatusBadge({ status }) {
  const normalizedStatus = String(status || "")
    .toLowerCase()
    .trim();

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

    healthy:
      "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",

    unhealthy:
      "bg-red-500/10 text-red-400 border-red-500/20",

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
// APP
// ============================================================

function App() {
  const path = window.location.pathname;


  // ==========================================================
  // ROUTING
  // ==========================================================

  // Job details
  if (path.startsWith("/jobs/")) {
    const jobId = path
      .split("/")
      .filter(Boolean)[1];

    return <JobDetails jobId={jobId} />;
  }

  // Jobs page
  if (path === "/jobs") {
    return <Jobs />;
  }

  // Queues page
  if (path === "/queues") {
    return <Queues />;
  }

  // DLQ page
  if (path === "/dlq") {
    return <DLQ />;
  }


  // ==========================================================
  // DASHBOARD STATE
  // ==========================================================

  const [health, setHealth] = useState(null);

  const [metrics, setMetrics] = useState(null);

  const [jobs, setJobs] = useState([]);

  const [loading, setLoading] = useState(true);

  const [refreshing, setRefreshing] = useState(false);

  const [error, setError] = useState(null);


  // ==========================================================
  // LOAD DASHBOARD
  // ==========================================================

  const loadDashboard = useCallback(
    async (initial = false) => {
      try {
        if (initial) {
          setLoading(true);
        } else {
          setRefreshing(true);
        }

        const [
          healthData,
          metricsData,
          jobsData,
        ] = await Promise.all([
          getHealth(),
          getMetrics(),
          getJobs(),
        ]);

        setHealth(healthData);

        setMetrics(metricsData);

        setJobs(
          Array.isArray(jobsData)
            ? jobsData
            : []
        );

        setError(null);
      } catch (err) {
        console.error(
          "Dashboard refresh failed:",
          err
        );

        setError(
          err?.message ||
            "Unable to connect to the backend"
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    []
  );


  // ==========================================================
  // DASHBOARD POLLING
  // ==========================================================

  useEffect(() => {
    let active = true;

    const load = async () => {
      if (active) {
        await loadDashboard(true);
      }
    };

    load();

    const interval = setInterval(() => {
      if (active) {
        loadDashboard(false);
      }
    }, 3000);

    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [loadDashboard]);


  // ==========================================================
  // DERIVED DATA
  // ==========================================================

  const jobStats = metrics?.jobs || {};

  const queueStats = metrics?.queues || {};


  const completed =
    jobStats.jobs_completed ?? 0;

  const running =
    jobStats.jobs_running ?? 0;

  const failed =
    jobStats.jobs_failed ?? 0;

  const retried =
    jobStats.jobs_retried ?? 0;


  const pendingQueue =
    queueStats.pending ?? 0;

  const deadLetterQueue =
    queueStats.dead_letter ?? 0;


  // ==========================================================
  // WORKERS
  // ==========================================================

  const activeWorkers =
    health?.workers?.active || [];

  const workerCount =
    health?.workers?.count ?? 0;


  const workerList =
    activeWorkers.map((worker) => ({
      name: worker.worker_id,
      status: "Healthy",
      jobs: 0,
      ttl: worker.ttl,
    }));


  const infrastructure = [
    ...workerList,

    {
      name: "scheduler",
      status: "Healthy",
      jobs: 0,
    },

    {
      name: "recovery",
      status: "Healthy",
      jobs: 0,
    },
  ];


  // ==========================================================
  // RECENT JOBS
  // ==========================================================

  const recentJobs = [...jobs]
    .sort(
      (a, b) =>
        new Date(b.created_at || 0) -
        new Date(a.created_at || 0)
    )
    .slice(0, 10);


  // ==========================================================
  // HEALTH
  // ==========================================================

  const apiHealthy =
    health?.status === "healthy";

  const databaseHealthy =
    health?.services?.database === "healthy";


  // ==========================================================
  // STATS
  // ==========================================================

  const stats = [
    {
      label: "Completed",
      value: completed,
      icon: CheckCircle2,
      description: "Jobs completed",
    },

    {
      label: "Running",
      value: running,
      icon: Play,
      description: "Currently executing",
    },

    {
      label: "Failed",
      value: failed,
      icon: XCircle,
      description: "Jobs failed",
    },

    {
      label: "Retried",
      value: retried,
      icon: RefreshCw,
      description: "Automatic retries",
    },
  ];


  // ==========================================================
  // DASHBOARD
  // ==========================================================

  return (
    <div className="min-h-screen bg-slate-950 text-slate-200">


      {/* ======================================================
          SIDEBAR
      ====================================================== */}

      <aside className="fixed inset-y-0 left-0 hidden w-64 border-r border-slate-800 bg-slate-950 lg:block">

        <div className="flex h-full flex-col">


          {/* ==================================================
              LOGO
          ================================================== */}

          <div className="flex h-20 items-center gap-3 border-b border-slate-800 px-6">

            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600">

              <Zap size={21} />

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


          {/* ==================================================
              NAVIGATION
          ================================================== */}

          <nav className="flex-1 space-y-1 px-3 py-5">

            <p className="px-3 pb-2 text-xs font-semibold uppercase tracking-wider text-slate-600">
              Main
            </p>


            {/* Dashboard */}

            <a
              href="/"
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${
                path === "/"
                  ? "bg-blue-600/10 text-blue-400"
                  : "text-slate-400 transition hover:bg-slate-900 hover:text-white"
              }`}
            >

              <Gauge size={18} />

              Dashboard

            </a>


            {/* Jobs */}

            <a
              href="/jobs"
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${
                path === "/jobs" ||
                path.startsWith("/jobs/")
                  ? "bg-blue-600/10 font-medium text-blue-400"
                  : "text-slate-400 transition hover:bg-slate-900 hover:text-white"
              }`}
            >

              <ListTodo size={18} />

              Jobs

            </a>


            {/* Queues */}

            <a
              href="/queues"
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${
                path === "/queues"
                  ? "bg-blue-600/10 font-medium text-blue-400"
                  : "text-slate-400 transition hover:bg-slate-900 hover:text-white"
              }`}
            >

              <Activity size={18} />

              Queues

            </a>


            {/* DLQ */}

            <a
              href="/dlq"
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${
                path === "/dlq"
                  ? "bg-blue-600/10 font-medium text-blue-400"
                  : "text-slate-400 transition hover:bg-slate-900 hover:text-white"
              }`}
            >

              <XCircle size={18} />

              Dead Letter Queue

            </a>


            {/* System */}

            <p className="px-3 pb-2 pt-6 text-xs font-semibold uppercase tracking-wider text-slate-600">
              System
            </p>


            {/* Workers */}

            <a
              href="#"
              className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 transition hover:bg-slate-900 hover:text-white"
            >

              <Server size={18} />

              Workers

            </a>


            {/* Metrics */}

            <a
              href="#"
              className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 transition hover:bg-slate-900 hover:text-white"
            >

              <BarChart3 size={18} />

              Metrics

            </a>


            {/* Settings */}

            <a
              href="#"
              className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 transition hover:bg-slate-900 hover:text-white"
            >

              <Settings size={18} />

              Settings

            </a>

          </nav>


          {/* ==================================================
              SYSTEM STATUS
          ================================================== */}

          <div className="border-t border-slate-800 p-4">

            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3">

              <div className="flex items-center gap-2">

                <ShieldCheck
                  size={16}
                  className="text-emerald-400"
                />

                <span className="text-xs font-medium text-emerald-400">
                  System Healthy
                </span>

              </div>

              <p className="mt-1 text-xs text-slate-500">
                {workerCount} workers connected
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

            <div className="flex items-center gap-3">

              <button
                type="button"
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-900 lg:hidden"
              >

                <Menu size={20} />

              </button>


              <div>

                <h2 className="text-lg font-semibold text-white">
                  Dashboard
                </h2>

                <p className="text-xs text-slate-500">
                  Monitor your distributed job infrastructure
                </p>

              </div>

            </div>


            <div className="flex items-center gap-3">


              {/* API STATUS */}

              <div className="hidden items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/5 px-3 py-1.5 sm:flex">

                <span
                  className={`h-2 w-2 rounded-full ${
                    apiHealthy
                      ? "bg-emerald-400"
                      : "bg-red-400"
                  }`}
                />

                <span
                  className={`text-xs font-medium ${
                    apiHealthy
                      ? "text-emerald-400"
                      : "text-red-400"
                  }`}
                >
                  {apiHealthy
                    ? "API Healthy"
                    : "API Unhealthy"}
                </span>

              </div>


              {/* REFRESH */}

              <button
                type="button"
                onClick={() =>
                  loadDashboard(false)
                }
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

          </div>

        </header>


        {/* ====================================================
            CONTENT
        ==================================================== */}

        <div className="mx-auto max-w-7xl space-y-6 p-4 sm:p-6 lg:p-8">


          {/* ==================================================
              CONNECTION
          ================================================== */}

          {loading && (

            <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 px-5 py-3 text-sm text-blue-400">

              Connecting to backend...

            </div>

          )}


          {error && (

            <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-5 py-3 text-sm text-red-400">

              {error}

            </div>

          )}


          {/* ==================================================
              STATS
          ================================================== */}

          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">

            {stats.map((stat) => {

              const Icon = stat.icon;

              return (

                <div
                  key={stat.label}
                  className="rounded-xl border border-slate-800 bg-slate-900/50 p-5"
                >

                  <div className="flex items-start justify-between">

                    <div>

                      <p className="text-sm text-slate-500">
                        {stat.label}
                      </p>

                      <p className="mt-2 text-3xl font-semibold tracking-tight text-white">
                        {stat.value}
                      </p>

                    </div>


                    <div className="rounded-lg bg-slate-800 p-2.5 text-slate-400">

                      <Icon size={19} />

                    </div>

                  </div>


                  <p className="mt-3 text-xs text-slate-600">
                    {stat.description}
                  </p>

                </div>

              );

            })}

          </section>


          {/* ==================================================
              INFRASTRUCTURE
          ================================================== */}

          <section className="grid gap-6 xl:grid-cols-3">


            {/* WORKERS */}

            <div className="rounded-xl border border-slate-800 bg-slate-900/50 xl:col-span-2">

              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">

                <div>

                  <h3 className="font-semibold text-white">
                    Worker Infrastructure
                  </h3>

                  <p className="mt-1 text-xs text-slate-500">
                    Current worker and service health
                  </p>

                </div>

                <Server
                  size={19}
                  className="text-slate-500"
                />

              </div>


              <div className="divide-y divide-slate-800">

                {infrastructure.length === 0 ? (

                  <div className="px-5 py-8 text-center text-sm text-slate-600">
                    No workers connected
                  </div>

                ) : (

                  infrastructure.map((worker) => (

                    <div
                      key={worker.name}
                      className="flex items-center justify-between px-5 py-4"
                    >

                      <div className="flex items-center gap-3">

                        <div className="rounded-lg bg-slate-800 p-2">

                          <Server
                            size={17}
                            className="text-slate-400"
                          />

                        </div>


                        <div>

                          <p className="text-sm font-medium text-slate-200">
                            {worker.name}
                          </p>

                          <p className="text-xs text-slate-600">
                            {worker.jobs} active jobs
                          </p>

                        </div>

                      </div>


                      <StatusBadge
                        status={worker.status}
                      />

                    </div>

                  ))

                )}

              </div>

            </div>


            {/* QUEUE OVERVIEW */}

            <div className="rounded-xl border border-slate-800 bg-slate-900/50">

              <div className="border-b border-slate-800 px-5 py-4">

                <h3 className="font-semibold text-white">
                  Queue Overview
                </h3>

                <p className="mt-1 text-xs text-slate-500">
                  Redis queue status
                </p>

              </div>


              <div className="space-y-4 p-5">


                {/* PENDING */}

                <div className="rounded-lg bg-slate-800/60 p-4">

                  <div className="flex items-center justify-between">

                    <span className="text-sm text-slate-400">
                      Pending Queue
                    </span>

                    <Activity
                      size={16}
                      className="text-slate-500"
                    />

                  </div>

                  <p className="mt-2 text-2xl font-semibold text-white">
                    {pendingQueue}
                  </p>

                  <p className="mt-1 text-xs text-slate-600">
                    Jobs waiting
                  </p>

                </div>


                {/* DLQ */}

                <div className="rounded-lg bg-slate-800/60 p-4">

                  <div className="flex items-center justify-between">

                    <span className="text-sm text-slate-400">
                      Dead Letter Queue
                    </span>

                    <HardDrive
                      size={16}
                      className="text-slate-500"
                    />

                  </div>

                  <p className="mt-2 text-2xl font-semibold text-white">
                    {deadLetterQueue}
                  </p>

                  <p className="mt-1 text-xs text-slate-600">
                    Failed permanently
                  </p>

                </div>


                {/* DATABASE */}

                <div className="rounded-lg bg-slate-800/60 p-4">

                  <div className="flex items-center justify-between">

                    <span className="text-sm text-slate-400">
                      Database
                    </span>

                    <Database
                      size={16}
                      className={
                        databaseHealthy
                          ? "text-emerald-400"
                          : "text-red-400"
                      }
                    />

                  </div>

                  <p
                    className={`mt-2 text-sm font-semibold ${
                      databaseHealthy
                        ? "text-emerald-400"
                        : "text-red-400"
                    }`}
                  >
                    {databaseHealthy
                      ? "Connected"
                      : "Disconnected"}
                  </p>

                  <p className="mt-1 text-xs text-slate-600">
                    PostgreSQL{" "}
                    {databaseHealthy
                      ? "healthy"
                      : "unavailable"}
                  </p>

                </div>

              </div>

            </div>

          </section>


          {/* ==================================================
              RECENT JOBS
          ================================================== */}

          <section className="rounded-xl border border-slate-800 bg-slate-900/50">

            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">

              <div>

                <h3 className="font-semibold text-white">
                  Recent Jobs
                </h3>

                <p className="mt-1 text-xs text-slate-500">
                  Latest jobs processed by the scheduler
                </p>

              </div>


              <a
                href="/jobs"
                className="text-xs font-medium text-blue-400 hover:text-blue-300"
              >
                View all
              </a>

            </div>


            <div className="overflow-x-auto">

              <table className="w-full min-w-[700px] text-left">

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
                      Job ID
                    </th>

                  </tr>

                </thead>


                <tbody className="divide-y divide-slate-800">

                  {recentJobs.length === 0 ? (

                    <tr>

                      <td
                        colSpan="5"
                        className="px-5 py-10 text-center text-sm text-slate-600"
                      >
                        No jobs found
                      </td>

                    </tr>

                  ) : (

                    recentJobs.map((job) => (

                      <tr
                        key={job.id}
                        className="transition hover:bg-slate-900"
                      >

                        <td className="px-5 py-4">

                          <div className="flex items-center gap-3">

                            <div className="rounded-lg bg-blue-500/10 p-2 text-blue-400">

                              <Clock3 size={16} />

                            </div>

                            <span className="text-sm font-medium text-slate-200">
                              {job.name || "Unnamed Job"}
                            </span>

                          </div>

                        </td>


                        <td className="px-5 py-4">

                          <StatusBadge
                            status={job.status}
                          />

                        </td>


                        <td className="px-5 py-4 text-sm text-slate-400">
                          {job.attempts ?? 0}
                        </td>


                        <td className="px-5 py-4 text-sm text-slate-400">
                          {job.worker_id || "—"}
                        </td>


                        <td className="px-5 py-4">

                          <code
                            title={String(job.id)}
                            className="text-xs text-slate-500"
                          >
                            {String(job.id).substring(
                              0,
                              8
                            )}
                            ...
                          </code>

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


export default App;