import { useEffect, useState } from "react";
import {
  Activity,
  ArrowLeft,
  Database,
  HardDrive,
  RefreshCw,
  Server,
  ShieldCheck,
  XCircle,
  Zap,
} from "lucide-react";

import { getMetrics } from "./services/api";


// ============================================================
// STATUS BADGE
// ============================================================

function StatusBadge({ healthy }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
        healthy
          ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-400"
          : "border-red-500/20 bg-red-500/10 text-red-400"
      }`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />

      {healthy ? "Healthy" : "Unavailable"}
    </span>
  );
}


// ============================================================
// QUEUES PAGE
// ============================================================

function Queues() {

  // ==========================================================
  // STATE
  // ==========================================================

  const [metrics, setMetrics] = useState(null);

  const [loading, setLoading] = useState(true);

  const [refreshing, setRefreshing] = useState(false);

  const [error, setError] = useState(null);


  // ==========================================================
  // LOAD QUEUE METRICS
  // ==========================================================

  async function loadMetrics(isInitialLoad = false) {

    try {

      if (isInitialLoad) {
        setLoading(true);
      } else {
        setRefreshing(true);
      }


      const data = await getMetrics();

      setMetrics(data);

      setError(null);

    } catch (err) {

      console.error(
        "Queue metrics refresh failed:",
        err
      );

      setError(
        "Unable to connect to the backend"
      );

    } finally {

      setLoading(false);

      setRefreshing(false);

    }
  }


  // ==========================================================
  // INITIAL LOAD + AUTO REFRESH
  // ==========================================================

  useEffect(() => {

    loadMetrics(true);

    const interval = setInterval(() => {

      loadMetrics(false);

    }, 3000);


    return () => {

      clearInterval(interval);

    };

  }, []);


  // ==========================================================
  // QUEUE DATA
  // ==========================================================

  const queueStats =
    metrics?.queues || {};


  const pending =
    queueStats.pending ?? 0;


  const deadLetter =
    queueStats.dead_letter ?? 0;


  // ==========================================================
  // QUEUE CAPACITY
  // ==========================================================

  /*
   * Your backend currently exposes the queue size,
   * but not max_queue_size through /metrics.
   *
   * The default configured capacity is therefore used
   * here for visualization.
   *
   * Keep this value synchronized with:
   * settings.max_queue_size
   */

  const maxQueueSize = 100;


  const utilization =
    maxQueueSize > 0
      ? Math.min(
          (pending / maxQueueSize) * 100,
          100
        )
      : 0;


  // ==========================================================
  // QUEUE HEALTH
  // ==========================================================

  const queueHealthy =
    !error && pending < maxQueueSize;


  // ==========================================================
  // QUEUE STATUS
  // ==========================================================

  let queueStatus = "Healthy";


  if (error) {

    queueStatus = "Unavailable";

  } else if (utilization >= 90) {

    queueStatus = "Critical";

  } else if (utilization >= 75) {

    queueStatus = "High";

  }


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


          {/* Navigation */}

          <nav className="flex-1 space-y-1 px-3 py-5">


            <p className="px-3 pb-2 text-xs font-semibold uppercase tracking-wider text-slate-600">

              Main

            </p>


            {/* Dashboard */}

            <a
              href="/"
              className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 transition hover:bg-slate-900 hover:text-white"
            >

              <ArrowLeft size={18} />

              Dashboard

            </a>


            {/* Jobs */}

            <a
              href="/jobs"
              className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 transition hover:bg-slate-900 hover:text-white"
            >

              <Activity size={18} />

              Jobs

            </a>


            {/* Queues */}

            <a
              href="/queues"
              className="flex items-center gap-3 rounded-lg bg-blue-600/10 px-3 py-2.5 text-sm font-medium text-blue-400"
            >

              <Activity size={18} />

              Queues

            </a>


            {/* DLQ */}

            <a
              href="#"
              className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 transition hover:bg-slate-900 hover:text-white"
            >

              <XCircle size={18} />

              Dead Letter Queue

            </a>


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

              <Activity size={18} />

              Metrics

            </a>

          </nav>


          {/* System status */}

          <div className="border-t border-slate-800 p-4">

            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3">

              <div className="flex items-center gap-2">

                <ShieldCheck
                  size={16}
                  className="text-emerald-400"
                />

                <span className="text-xs font-medium text-emerald-400">

                  Redis Queue

                </span>

              </div>


              <p className="mt-1 text-xs text-slate-500">

                {queueHealthy
                  ? "Queue system operational"
                  : "Queue system unavailable"}

              </p>

            </div>

          </div>

        </div>

      </aside>


      {/* ======================================================
          MAIN
      ====================================================== */}

      <main className="lg:pl-64">


        {/* Header */}

        <header className="sticky top-0 z-10 border-b border-slate-800 bg-slate-950/90 backdrop-blur">

          <div className="flex h-20 items-center justify-between px-4 sm:px-6 lg:px-8">


            <div>

              <h2 className="text-lg font-semibold text-white">

                Queues

              </h2>


              <p className="text-xs text-slate-500">

                Monitor Redis job queues and backpressure

              </p>

            </div>


            {/* Refresh */}

            <button
              onClick={() => loadMetrics(false)}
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


        {/* ====================================================
            CONTENT
        ==================================================== */}

        <div className="mx-auto max-w-7xl space-y-6 p-4 sm:p-6 lg:p-8">


          {/* Loading */}

          {loading && (

            <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 px-5 py-3 text-sm text-blue-400">

              Connecting to backend...

            </div>

          )}


          {/* Error */}

          {error && (

            <div className="rounded-xl border border-red-500/20 bg-red-500/5 px-5 py-3 text-sm text-red-400">

              {error}

            </div>

          )}


          {/* ==================================================
              QUEUE CARDS
          ================================================== */}

          <section className="grid gap-4 sm:grid-cols-2">


            {/* Pending Queue */}

            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">

              <div className="flex items-start justify-between">

                <div>

                  <p className="text-sm text-slate-500">

                    Pending Queue

                  </p>


                  <p className="mt-2 text-3xl font-semibold tracking-tight text-white">

                    {pending}

                  </p>

                </div>


                <div className="rounded-lg bg-blue-500/10 p-2.5 text-blue-400">

                  <Activity size={19} />

                </div>

              </div>


              <p className="mt-3 text-xs text-slate-600">

                Jobs waiting for workers

              </p>

            </div>


            {/* DLQ */}

            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">

              <div className="flex items-start justify-between">

                <div>

                  <p className="text-sm text-slate-500">

                    Dead Letter Queue

                  </p>


                  <p className="mt-2 text-3xl font-semibold tracking-tight text-white">

                    {deadLetter}

                  </p>

                </div>


                <div className="rounded-lg bg-red-500/10 p-2.5 text-red-400">

                  <HardDrive size={19} />

                </div>

              </div>


              <p className="mt-3 text-xs text-slate-600">

                Permanently failed jobs

              </p>

            </div>

          </section>


          {/* ==================================================
              QUEUE CAPACITY
          ================================================== */}

          <section className="rounded-xl border border-slate-800 bg-slate-900/50">


            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">

              <div>

                <h3 className="font-semibold text-white">

                  Pending Queue Capacity

                </h3>


                <p className="mt-1 text-xs text-slate-500">

                  Redis queue utilization

                </p>

              </div>


              <StatusBadge
                healthy={queueHealthy}
              />

            </div>


            <div className="p-5">


              <div className="flex items-end justify-between">

                <div>

                  <p className="text-2xl font-semibold text-white">

                    {pending}

                    <span className="text-sm font-normal text-slate-500">

                      {" "}/ {maxQueueSize}

                    </span>

                  </p>

                </div>


                <p className="text-sm text-slate-500">

                  {utilization.toFixed(0)}%

                </p>

              </div>


              {/* Progress bar */}

              <div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-800">

                <div
                  className="h-full rounded-full bg-blue-500 transition-all duration-500"
                  style={{
                    width: `${utilization}%`,
                  }}
                />

              </div>


              <div className="mt-3 flex items-center justify-between text-xs">

                <span className="text-slate-600">

                  Queue status

                </span>


                <span
                  className={
                    queueStatus === "Critical"
                      ? "text-red-400"
                      : queueStatus === "High"
                      ? "text-amber-400"
                      : "text-emerald-400"
                  }
                >

                  {queueStatus}

                </span>

              </div>

            </div>

          </section>


          {/* ==================================================
              REDIS INFORMATION
          ================================================== */}

          <section className="grid gap-6 lg:grid-cols-2">


            {/* Redis */}

            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">

              <div className="flex items-center gap-3">

                <div className="rounded-lg bg-blue-500/10 p-3 text-blue-400">

                  <Database size={20} />

                </div>


                <div>

                  <h3 className="font-semibold text-white">

                    Redis Queue

                  </h3>


                  <p className="mt-1 text-xs text-slate-500">

                    Distributed dispatch queue

                  </p>

                </div>

              </div>


              <div className="mt-5 space-y-3">


                <div className="flex items-center justify-between rounded-lg bg-slate-800/60 px-4 py-3">

                  <span className="text-sm text-slate-400">

                    Pending jobs

                  </span>


                  <span className="text-sm font-semibold text-white">

                    {pending}

                  </span>

                </div>


                <div className="flex items-center justify-between rounded-lg bg-slate-800/60 px-4 py-3">

                  <span className="text-sm text-slate-400">

                    Queue capacity

                  </span>


                  <span className="text-sm font-semibold text-white">

                    {maxQueueSize}

                  </span>

                </div>


                <div className="flex items-center justify-between rounded-lg bg-slate-800/60 px-4 py-3">

                  <span className="text-sm text-slate-400">

                    Utilization

                  </span>


                  <span className="text-sm font-semibold text-white">

                    {utilization.toFixed(1)}%

                  </span>

                </div>

              </div>

            </div>


            {/* Architecture */}

            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">

              <div className="flex items-center gap-3">

                <div className="rounded-lg bg-emerald-500/10 p-3 text-emerald-400">

                  <Server size={20} />

                </div>


                <div>

                  <h3 className="font-semibold text-white">

                    Queue Architecture

                  </h3>


                  <p className="mt-1 text-xs text-slate-500">

                    Job dispatch flow

                  </p>

                </div>

              </div>


              <div className="mt-5 space-y-3">


                <div className="rounded-lg border border-slate-800 bg-slate-800/40 px-4 py-3">

                  <p className="text-xs text-slate-500">

                    PostgreSQL

                  </p>

                  <p className="mt-1 text-sm text-slate-300">

                    Durable source of truth

                  </p>

                </div>


                <div className="text-center text-slate-700">

                  ↓

                </div>


                <div className="rounded-lg border border-slate-800 bg-slate-800/40 px-4 py-3">

                  <p className="text-xs text-slate-500">

                    Redis

                  </p>

                  <p className="mt-1 text-sm text-slate-300">

                    Pending dispatch queue

                  </p>

                </div>


                <div className="text-center text-slate-700">

                  ↓

                </div>


                <div className="rounded-lg border border-slate-800 bg-slate-800/40 px-4 py-3">

                  <p className="text-xs text-slate-500">

                    Workers

                  </p>

                  <p className="mt-1 text-sm text-slate-300">

                    Job execution

                  </p>

                </div>

              </div>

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


export default Queues;