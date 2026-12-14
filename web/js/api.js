const LOCAL_API_URL = "http://127.0.0.1:8000";
const DEPLOYED_API_URL = "https://seatdesk-backend-n6ry.onrender.com";

export const API_BASE_URL = ["localhost", "127.0.0.1"].includes(window.location.hostname)
  ? LOCAL_API_URL
  : DEPLOYED_API_URL;

const TOKEN_KEY = "seatdesk_token";
const USER_KEY = "seatdesk_user";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  const storedUser = localStorage.getItem(USER_KEY);
  if (!storedUser) {
    return null;
  }

  try {
    return JSON.parse(storedUser);
  } catch {
    localStorage.removeItem(USER_KEY);
    return null;
  }
}

export function saveSession({ access_token, user } = {}) {
  if (access_token) {
    localStorage.setItem(TOKEN_KEY, access_token);
  }
  if (user) {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
}

export function clearSession({ redirectToLogin = false } = {}) {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);

  if (redirectToLogin) {
    const loginForm = document.getElementById("login-form");
    if (loginForm) {
      window.location.hash = "login-form";
      loginForm.scrollIntoView({ behavior: "smooth", block: "center" });
      loginForm.querySelector("#email")?.focus({ preventScroll: true });
    } else {
      window.location.assign("/#login-form");
    }
  }
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function errorMessage(detail) {
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || "Invalid request").join("; ");
  }
  return "SeatDesk request failed";
}

async function apiRequest(path, options = {}) {
  const { auth, authenticated, ...requestOptions } = options;
  const headers = new Headers(options.headers || {});
  if (options.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const token = getToken();
  if (auth !== false && token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...requestOptions,
      headers,
    });
  } catch (error) {
    throw new ApiError("Could not reach SeatDesk", 0, error);
  }

  let data = {};
  try {
    data = await response.json();
  } catch {
    data = {};
  }

  if (response.status === 401 && authenticated === true) {
    clearSession({ redirectToLogin: true });
  }
  if (!response.ok) {
    throw new ApiError(errorMessage(data.detail), response.status, data);
  }
  return { status: response.status, data };
}

export async function fetchTrips(origin = "", destination = "", maxFare = "") {
  const params = [];
  if (origin.trim()) {
    params.push(`origin=${encodeURIComponent(origin.trim())}`);
  }
  if (destination.trim()) {
    params.push(`destination=${encodeURIComponent(destination.trim())}`);
  }
  if (maxFare.trim()) {
    params.push(`max_fare=${encodeURIComponent(maxFare.trim())}`);
  }

  const query = params.length ? `?${params.join("&")}` : "";
  const result = await apiRequest(`/trips${query}`, { auth: false });
  return result.data;
}

export async function loginUser(email, password) {
  return apiRequest("/auth/login", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ email, password }),
  });
}

export async function registerUser(email, password, full_name) {
  return apiRequest("/auth/register", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ email, password, full_name }),
  });
}

export async function getCurrentUser() {
  const result = await apiRequest("/auth/me", { authenticated: true });
  return result.data;
}

export async function bookTrip(tripId) {
  return apiRequest("/bookings", {
    method: "POST",
    authenticated: true,
    body: JSON.stringify({ trip_id: Number(tripId), seats: 1 }),
  });
}


