let accessToken = "";

function apiBase() {
  return document.getElementById("apiBase").value.trim().replace(/\/$/, "");
}

function output(data) {
  const formatted = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  document.getElementById("output").textContent = formatted;
}

function setMetric(id, value) {
  document.getElementById(id).textContent = String(value);
}

function renderMetrics(data) {
  setMetric("metricUsers", data.users.total);
  setMetric("metricCustomers", data.users.customers);
  setMetric("metricProviders", data.users.providers);
  setMetric("metricServices", data.services.total);
  setMetric("metricBookings", data.bookings.total);
  setMetric("metricPending", data.bookings.pending);
  setMetric("metricAccepted", data.bookings.accepted);
  setMetric("metricRejected", data.bookings.rejected);
  setMetric("metricAcceptanceRate", `${data.bookings.acceptance_rate_percent}%`);
  setMetric("metricRejectionRate", `${data.bookings.rejection_rate_percent}%`);
}

async function request(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  const response = await fetch(`${apiBase()}${path}`, {
    ...options,
    headers,
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `Request failed: ${response.status}`);
  }
  return data;
}

document.getElementById("registerBtn").addEventListener("click", async () => {
  try {
    const payload = {
      email: document.getElementById("regEmail").value,
      full_name: document.getElementById("regName").value,
      password: document.getElementById("regPassword").value,
      role: document.getElementById("regRole").value,
      location: document.getElementById("regLocation").value,
    };
    const data = await request("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    output(data);
  } catch (error) {
    output(error.message);
  }
});

document.getElementById("loginBtn").addEventListener("click", async () => {
  try {
    const payload = {
      email: document.getElementById("loginEmail").value,
      password: document.getElementById("loginPassword").value,
    };
    const data = await request("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    accessToken = data.access_token;
    const me = await request("/auth/me");
    document.getElementById("whoami").textContent = `${me.email} (${me.role})`;
    output({ token: data, me });
  } catch (error) {
    output(error.message);
  }
});

document.getElementById("createServiceBtn").addEventListener("click", async () => {
  try {
    const payload = {
      category: document.getElementById("serviceCategory").value,
      title: document.getElementById("serviceTitle").value,
      description: document.getElementById("serviceDescription").value,
      location: document.getElementById("serviceLocation").value,
    };
    const data = await request("/services", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    output(data);
  } catch (error) {
    output(error.message);
  }
});

document.getElementById("listServicesBtn").addEventListener("click", async () => {
  try {
    const data = await request("/services", { method: "GET" });
    output(data);
  } catch (error) {
    output(error.message);
  }
});

document.getElementById("createBookingBtn").addEventListener("click", async () => {
  try {
    const payload = {
      service_id: Number(document.getElementById("bookingServiceId").value),
      requested_date: document.getElementById("bookingDate").value,
      note: document.getElementById("bookingNote").value,
      location: document.getElementById("bookingLocation").value,
    };
    const data = await request("/bookings", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    output(data);
  } catch (error) {
    output(error.message);
  }
});

document.getElementById("listBookingsBtn").addEventListener("click", async () => {
  try {
    const data = await request("/bookings/mine", { method: "GET" });
    output(data);
  } catch (error) {
    output(error.message);
  }
});

document.getElementById("loadMetricsBtn").addEventListener("click", async () => {
  try {
    const data = await request("/metrics/overview", { method: "GET" });
    renderMetrics(data);
    output(data);
  } catch (error) {
    output(error.message);
  }
});
