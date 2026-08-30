import { useEffect, useState } from "react";

import {
  ArrowLeft,
  Clock3,
  HardDrive,
  RefreshCw,
  RotateCcw,
  Server,
  XCircle,
  Zap,
} from "lucide-react";

import {
  getDLQJobs,
  replayJob,
} from "./services/api";


// ============================================================
// STATUS BADGE
// ============================================================

function StatusBadge({ status }) {
  const normalizedStatus =
    String(status || "").toLowerCase();

  return (
    <span
      className="
        inline-flex
        items-center
        gap-1.5
        rounded-full
        border
        border-red-500/20
        bg-red-500/10
        px-2.5
        py-1
        text-xs
        font-medium
        text-red-400
      "
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />

      {normalizedStatus || "failed"}
    </span>
  );
}


// ============================================================
// DATE FORMATTER
// ============================================================

function formatDate(value) {
  if (!value) {
    return "—";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "—";
  }

  return date.toLocaleString();
}


// ============================================================
// DEAD LETTER QUEUE PAGE
// ============================================================

function DLQ() {
  // ==========================================================
  // STATE
  // ==========================================================

  const [jobs, setJobs] = useState([]);

  const [loading, setLoading] = useState(true);

  const [refreshing, setRefreshing] = useState(false);

  const [replayingJobId, setReplayingJobId] =
    useState(null);

  const [error, setError] = useState(null);

  const [success, setSuccess] = useState(null);


  // ==========================================================
  // LOAD DLQ
  // ==========================================================

  async function loadDLQ(isInitialLoad = false) {
    try {
      if (isInitialLoad) {
        setLoading(true);
      } else {
        setRefreshing(true);
      }

      const data = await getDLQJobs();

      setJobs(
        Array.isArray(data)
          ? data
          : []
      );

      setError(null);
    } catch (err) {
      console.error(
        "Failed to load DLQ:",
        err
      );

      setError(
        err?.message ||
        "Unable to load Dead Letter Queue."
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
    loadDLQ(true);

    const interval = setInterval(() => {
      loadDLQ(false);
    }, 5000);

    return () => {
      clearInterval(interval);
    };
  }, []);


  // ==========================================================
  // REPLAY JOB
  // ==========================================================

  async function handleReplay(jobId) {
    const confirmed = window.confirm(
      "Replay this failed job?"
    );

    if (!confirmed) {
      return;
    }

    try {
      setReplayingJobId(jobId);

      setError(null);
      setSuccess(null);

      const replayedJob =
        await replayJob(jobId);

      // Remove the job from the local DLQ list
      // immediately after successful replay.

      setJobs((currentJobs) =>
        currentJobs.filter(
          (job) =>
            String(job.id) !==
            String(jobId)
        )
      );

      setSuccess(
        `Job "${replayedJob?.name || jobId}" was successfully replayed.`
      );
    } catch (err) {
      console.error(
        "Failed to replay job:",
        err
      );

      setError(
        err?.message ||
        "Unable to replay job."
      );
    } finally {
      setReplayingJobId(null);
    }
  }


  // ==========================================================
  // RENDER
  // ==========================================================

  return (
    <div className="min-h-screen bg-slate-950 text-slate-200">

      {/* ======================================================
          SIDEBAR
      ====================================================== */}

      <aside
        className="
          fixed
          inset-y-0
          left-0
          hidden
          w-64
          border-r
          border-slate-800
          bg-slate-950
          lg:block
        "
      >
        <div className="flex h-full flex-col">

          {/* ==================================================
              LOGO
          ================================================== */}

          <div
            className="
              flex
              h-20
              items-center
              gap-3
              border-b
              border-slate-800
              px-6
            "
          >
            <div
              className="
                flex
                h-10
                w-10
                items-center
                justify-center
                rounded-xl
                bg-red-600
              "
            >
              <HardDrive size={21} />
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

            <p
              className="
                px-3
                pb-2
                text-xs
                font-semibold
                uppercase
                tracking-wider
                text-slate-600
              "
            >
              Main
            </p>


            {/* Dashboard */}

            <a
              href="/"
              className="
                flex
                items-center
                gap-3
                rounded-lg
                px-3
                py-2.5
                text-sm
                text-slate-400
                transition
                hover:bg-slate-900
                hover:text-white
              "
            >
              <ArrowLeft size={18} />

              Dashboard
            </a>


            {/* Jobs */}

            <a
              href="/jobs"
              className="
                flex
                items-center
                gap-3
                rounded-lg
                px-3
                py-2.5
                text-sm
                text-slate-400
                transition
                hover:bg-slate-900
                hover:text-white
              "
            >
              <Clock3 size={18} />

              Jobs
            </a>


            {/* Queues */}

            <a
              href="/queues"
              className="
                flex
                items-center
                gap-3
                rounded-lg
                px-3
                py-2.5
                text-sm
                text-slate-400
                transition
                hover:bg-slate-900
                hover:text-white
              "
            >
              <Server size={18} />

              Queues
            </a>


            {/* DLQ */}

            <a
              href="/dlq"
              className="
                flex
                items-center
                gap-3
                rounded-lg
                bg-red-500/10
                px-3
                py-2.5
                text-sm
                font-medium
                text-red-400
              "
            >
              <XCircle size={18} />

              Dead Letter Queue
            </a>

          </nav>


          {/* ==================================================
              SYSTEM STATUS
          ================================================== */}

          <div
            className="
              border-t
              border-slate-800
              p-4
            "
          >
            <div
              className="
                rounded-xl
                border
                border-red-500/20
                bg-red-500/5
                p-3
              "
            >
              <div className="flex items-center gap-2">

                <HardDrive
                  size={16}
                  className="text-red-400"
                />

                <span
                  className="
                    text-xs
                    font-medium
                    text-red-400
                  "
                >
                  DLQ Monitoring
                </span>

              </div>

              <p
                className="
                  mt-1
                  text-xs
                  text-slate-500
                "
              >
                {jobs.length} failed job
                {jobs.length === 1 ? "" : "s"}
              </p>
            </div>
          </div>

        </div>
      </aside>


      {/* ======================================================
          MAIN CONTENT
      ====================================================== */}

      <main className="lg:pl-64">

        {/* ====================================================
            HEADER
        ==================================================== */}

        <header
          className="
            sticky
            top-0
            z-10
            border-b
            border-slate-800
            bg-slate-950/90
            backdrop-blur
          "
        >
          <div
            className="
              flex
              h-20
              items-center
              justify-between
              px-4
              sm:px-6
              lg:px-8
            "
          >
            <div>

              <h2
                className="
                  text-lg
                  font-semibold
                  text-white
                "
              >
                Dead Letter Queue
              </h2>

              <p
                className="
                  text-xs
                  text-slate-500
                "
              >
                Permanently failed jobs
              </p>

            </div>


            {/* Refresh */}

            <button
              onClick={() => loadDLQ(false)}
              disabled={refreshing}
              className="
                rounded-lg
                border
                border-slate-800
                p-2
                text-slate-400
                transition
                hover:bg-slate-900
                hover:text-white
                disabled:opacity-50
              "
              title="Refresh DLQ"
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

        <div
          className="
            mx-auto
            max-w-7xl
            space-y-6
            p-4
            sm:p-6
            lg:p-8
          "
        >

          {/* ==================================================
              ERROR
          ================================================== */}

          {error && (
            <div
              className="
                rounded-xl
                border
                border-red-500/20
                bg-red-500/5
                px-5
                py-4
                text-sm
                text-red-400
              "
            >
              <div className="flex items-start gap-3">

                <XCircle
                  size={18}
                  className="mt-0.5 shrink-0"
                />

                <span>{error}</span>

              </div>
            </div>
          )}


          {/* ==================================================
              SUCCESS
          ================================================== */}

          {success && (
            <div
              className="
                rounded-xl
                border
                border-emerald-500/20
                bg-emerald-500/5
                px-5
                py-4
                text-sm
                text-emerald-400
              "
            >
              {success}
            </div>
          )}


          {/* ==================================================
              SUMMARY CARDS
          ================================================== */}

          <section
            className="
              grid
              gap-4
              sm:grid-cols-2
            "
          >

            {/* Failed Jobs */}

            <div
              className="
                rounded-xl
                border
                border-slate-800
                bg-slate-900/50
                p-5
              "
            >
              <div
                className="
                  flex
                  items-start
                  justify-between
                "
              >
                <div>

                  <p className="text-sm text-slate-500">
                    Failed Jobs
                  </p>

                  <p
                    className="
                      mt-2
                      text-3xl
                      font-semibold
                      tracking-tight
                      text-white
                    "
                  >
                    {jobs.length}
                  </p>

                </div>

                <div
                  className="
                    rounded-lg
                    bg-red-500/10
                    p-2.5
                    text-red-400
                  "
                >
                  <XCircle size={19} />
                </div>
              </div>

              <p
                className="
                  mt-3
                  text-xs
                  text-slate-600
                "
              >
                Jobs currently stored in Redis DLQ
              </p>

            </div>


            {/* Redis */}

            <div
              className="
                rounded-xl
                border
                border-slate-800
                bg-slate-900/50
                p-5
              "
            >
              <div
                className="
                  flex
                  items-start
                  justify-between
                "
              >
                <div>

                  <p className="text-sm text-slate-500">
                    Queue
                  </p>

                  <p
                    className="
                      mt-2
                      text-xl
                      font-semibold
                      text-white
                    "
                  >
                    Redis
                  </p>

                </div>

                <div
                  className="
                    rounded-lg
                    bg-blue-500/10
                    p-2.5
                    text-blue-400
                  "
                >
                  <HardDrive size={19} />
                </div>

              </div>

              <p
                className="
                  mt-3
                  text-xs
                  text-slate-600
                "
              >
                Dead Letter Queue storage
              </p>

            </div>

          </section>


          {/* ==================================================
              DLQ TABLE
          ================================================== */}

          <section
            className="
              overflow-hidden
              rounded-xl
              border
              border-slate-800
              bg-slate-900/50
            "
          >

            {/* Section Header */}

            <div
              className="
                flex
                items-center
                justify-between
                border-b
                border-slate-800
                px-5
                py-4
              "
            >
              <div>

                <h3
                  className="
                    font-semibold
                    text-white
                  "
                >
                  Failed Jobs
                </h3>

                <p
                  className="
                    mt-1
                    text-xs
                    text-slate-500
                  "
                >
                  Jobs that exhausted their retry attempts
                </p>

              </div>

              <div
                className="
                  flex
                  items-center
                  gap-2
                  text-xs
                  text-slate-500
                "
              >
                <Zap size={14} />

                Auto-refresh: 5s
              </div>

            </div>


            {/* Loading */}

            {loading && (
              <div
                className="
                  px-5
                  py-12
                  text-center
                "
              >
                <RefreshCw
                  size={22}
                  className="
                    mx-auto
                    animate-spin
                    text-slate-500
                  "
                />

                <p
                  className="
                    mt-3
                    text-sm
                    text-slate-500
                  "
                >
                  Loading Dead Letter Queue...
                </p>

              </div>
            )}


            {/* Empty */}

            {!loading &&
              jobs.length === 0 && (
                <div
                  className="
                    px-5
                    py-14
                    text-center
                  "
                >
                  <div
                    className="
                      mx-auto
                      flex
                      h-12
                      w-12
                      items-center
                      justify-center
                      rounded-xl
                      bg-emerald-500/10
                      text-emerald-400
                    "
                  >
                    <HardDrive size={21} />
                  </div>

                  <h4
                    className="
                      mt-4
                      text-sm
                      font-semibold
                      text-white
                    "
                  >
                    Dead Letter Queue is empty
                  </h4>

                  <p
                    className="
                      mx-auto
                      mt-1
                      max-w-md
                      text-sm
                      text-slate-600
                    "
                  >
                    No permanently failed jobs are currently
                    waiting for recovery.
                  </p>
                </div>
              )}


            {/* Table */}

            {!loading &&
              jobs.length > 0 && (
                <div className="overflow-x-auto">

                  <table
                    className="
                      w-full
                      min-w-[1000px]
                      text-left
                    "
                  >

                    <thead>

                      <tr
                        className="
                          border-b
                          border-slate-800
                          text-xs
                          uppercase
                          tracking-wider
                          text-slate-600
                        "
                      >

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
                          Last Error
                        </th>

                        <th className="px-5 py-3 font-medium">
                          Failed At
                        </th>

                        <th className="px-5 py-3 font-medium">
                          Action
                        </th>

                      </tr>

                    </thead>


                    <tbody
                      className="
                        divide-y
                        divide-slate-800
                      "
                    >

                      {jobs.map((job) => {

                        const isReplaying =
                          String(
                            replayingJobId
                          ) === String(job.id);

                        return (
                          <tr
                            key={job.id}
                            className="
                              transition
                              hover:bg-slate-900
                            "
                          >

                            {/* Job */}

                            <td className="px-5 py-4">

                              <div
                                className="
                                  flex
                                  items-center
                                  gap-3
                                "
                              >

                                <div
                                  className="
                                    rounded-lg
                                    bg-red-500/10
                                    p-2
                                    text-red-400
                                  "
                                >
                                  <XCircle size={16} />
                                </div>


                                <div>

                                  <p
                                    className="
                                      text-sm
                                      font-medium
                                      text-slate-200
                                    "
                                  >
                                    {job.name}
                                  </p>

                                  <code
                                    className="
                                      mt-1
                                      block
                                      text-xs
                                      text-slate-600
                                    "
                                  >
                                    {String(job.id)}
                                  </code>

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

                            <td
                              className="
                                px-5
                                py-4
                                text-sm
                                text-slate-400
                              "
                            >

                              <span className="font-medium text-slate-300">
                                {job.attempts ?? 0}
                              </span>

                              <span className="text-slate-600">
                                {" / "}
                                {job.max_attempts ?? "—"}
                              </span>

                            </td>


                            {/* Last Error */}

                            <td className="max-w-sm px-5 py-4">

                              <p
                                className="
                                  truncate
                                  text-sm
                                  text-red-400
                                "
                                title={
                                  job.last_error ||
                                  "No error information"
                                }
                              >
                                {job.last_error ||
                                  "No error information"}
                              </p>

                            </td>


                            {/* Failed At */}

                            <td
                              className="
                                whitespace-nowrap
                                px-5
                                py-4
                                text-sm
                                text-slate-400
                              "
                            >
                              {formatDate(
                                job.failed_at
                              )}
                            </td>


                            {/* Replay */}

                            <td className="px-5 py-4">

                              <button
                                onClick={() =>
                                  handleReplay(
                                    job.id
                                  )
                                }
                                disabled={isReplaying}
                                className="
                                  inline-flex
                                  items-center
                                  gap-2
                                  rounded-lg
                                  border
                                  border-blue-500/20
                                  bg-blue-500/10
                                  px-3
                                  py-2
                                  text-xs
                                  font-medium
                                  text-blue-400
                                  transition
                                  hover:bg-blue-500/20
                                  hover:text-blue-300
                                  disabled:cursor-not-allowed
                                  disabled:opacity-50
                                "
                              >

                                <RotateCcw
                                  size={14}
                                  className={
                                    isReplaying
                                      ? "animate-spin"
                                      : ""
                                  }
                                />

                                {isReplaying
                                  ? "Replaying..."
                                  : "Replay"}

                              </button>

                            </td>

                          </tr>
                        );
                      })}

                    </tbody>

                  </table>

                </div>
              )}

          </section>


          {/* ==================================================
              INFORMATION
          ================================================== */}

          <section
            className="
              rounded-xl
              border
              border-slate-800
              bg-slate-900/50
              p-5
            "
          >

            <div className="flex items-start gap-3">

              <div
                className="
                  rounded-lg
                  bg-slate-800
                  p-2
                  text-slate-400
                "
              >
                <HardDrive size={17} />
              </div>

              <div>

                <h4
                  className="
                    text-sm
                    font-medium
                    text-slate-200
                  "
                >
                  How DLQ replay works
                </h4>

                <p
                  className="
                    mt-1
                    max-w-3xl
                    text-xs
                    leading-5
                    text-slate-600
                  "
                >
                  Replaying a failed job atomically moves its
                  ID from the Redis Dead Letter Queue into the
                  pending queue. The job's PostgreSQL execution
                  state is then reset for a fresh retry lifecycle.
                  If the pending queue is full, the job remains
                  safely in the DLQ.
                </p>

              </div>

            </div>

          </section>


          {/* ==================================================
              FOOTER
          ================================================== */}

          <footer
            className="
              flex
              flex-col
              justify-between
              gap-2
              border-t
              border-slate-800
              pt-5
              text-xs
              text-slate-600
              sm:flex-row
            "
          >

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


export default DLQ;