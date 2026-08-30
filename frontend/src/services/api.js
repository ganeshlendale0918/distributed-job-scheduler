const API_BASE_URL = "http://127.0.0.1:8000/api/v1";


// ============================================================
// BASE REQUEST HELPER
// ============================================================

async function request(endpoint, options = {}) {
  const response = await fetch(
    `${API_BASE_URL}${endpoint}`,
    {
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
      ...options,
    }
  );

  if (!response.ok) {
    let message = `API request failed: ${response.status} ${response.statusText}`;

    try {
      const errorData = await response.json();

      if (errorData?.detail) {
        message =
          typeof errorData.detail === "string"
            ? errorData.detail
            : JSON.stringify(errorData.detail);
      }
    } catch {
      // Ignore JSON parsing errors.
    }

    throw new Error(message);
  }

  return response.json();
}


// ============================================================
// HEALTH
// ============================================================

export async function getHealth() {
  return request("/health");
}


// ============================================================
// METRICS
// ============================================================

export async function getMetrics() {
  return request("/metrics");
}


// ============================================================
// JOBS
// ============================================================

export async function getJobs() {
  return request("/jobs/");
}


// ============================================================
// SINGLE JOB
// ============================================================

export async function getJob(jobId) {
  return request(`/jobs/${jobId}`);
}


// ============================================================
// CREATE JOB
// ============================================================

export async function createJob(job) {
  return request("/jobs/", {
    method: "POST",
    body: JSON.stringify(job),
  });
}


// ============================================================
// UPDATE JOB
// ============================================================

export async function updateJob(jobId, data) {
  return request(`/jobs/${jobId}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}


// ============================================================
// CANCEL JOB
// ============================================================

export async function cancelJob(jobId) {
  return request(`/jobs/${jobId}/cancel`, {
    method: "POST",
  });
}


// ============================================================
// DEAD LETTER QUEUE
// ============================================================

export async function getDLQJobs() {
  return request("/jobs/dlq");
}


// ============================================================
// REPLAY FAILED JOB
// ============================================================

export async function replayJob(jobId) {
  return request(`/jobs/${jobId}/replay`, {
    method: "POST",
  });
}