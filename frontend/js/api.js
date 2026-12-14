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

export function saveSession({ access_token, user } = {}) {
  if (access_token) {
    localStorage.setItem(TOKEN_KEY, access_token);
  }
  if (user) {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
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
    clearSession();
    window.dispatchEvent(new Event("seatdesk:session-expired"));
  }
  if (!response.ok) {
    throw new ApiError(errorMessage(data.detail), response.status, data);
  }
  return { status: response.status, data };
}

export async function fetchTrips(origin = "", destination = "", maxFare = "", travelDate = "") {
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
  if (travelDate.trim()) {
    params.push(`travel_date=${encodeURIComponent(travelDate.trim())}`);
  }
  params.push("limit=50");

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

export async function bookTrip(tripId, seats = 1) {
  return apiRequest("/bookings", {
    method: "POST",
    authenticated: true,
    body: JSON.stringify({ trip_id: Number(tripId), seats: Number(seats) }),
  });
}

export async function getBookings(page = 1) {
  const result = await apiRequest(`/bookings?limit=50&page=${Number(page)}`, { authenticated: true });
  return result.data;
}

export async function payBooking(bookingId) {
  return apiRequest(`/bookings/${Number(bookingId)}/pay`, {
    method: "POST",
    authenticated: true,
  });
}

export async function cancelBooking(bookingId) {
  return apiRequest(`/bookings/${Number(bookingId)}/cancel`, {
    method: "POST",
    authenticated: true,
  });
}

export async function updateBookingStatus(bookingId, status) {
  return apiRequest(`/bookings/${Number(bookingId)}/status`, {
    method: "PATCH",
    authenticated: true,
    body: JSON.stringify({ status }),
  });
}

export async function getOperatorTrips() {
  const result = await apiRequest("/operator/trips", { authenticated: true });
  return result.data;
}

export async function getUnassignedTrips() {
  const result = await apiRequest("/operator/unassigned-trips", { authenticated: true });
  return result.data;
}

export async function claimTrip(tripId) {
  return apiRequest(`/operator/trips/${Number(tripId)}/claim`, {
    method: "POST",
    authenticated: true,
  });
}

export async function createOperatorTrip(trip) {
  return apiRequest("/operator/trips", {
    method: "POST",
    authenticated: true,
    body: JSON.stringify(trip),
  });
}

export async function updateOperatorTrip(tripId, changes) {
  return apiRequest(`/operator/trips/${Number(tripId)}`, {
    method: "PATCH",
    authenticated: true,
    body: JSON.stringify(changes),
  });
}

export async function getOperatorSummary() {
  const result = await apiRequest("/operator/summary", { authenticated: true });
  return result.data;
}

export async function getOperatorRoutes() {
  const result = await apiRequest("/operator/routes", { authenticated: true });
  return result.data;
}

export async function getConductors() {
  const result = await apiRequest("/operator/conductors", { authenticated: true });
  return result.data;
}

export async function getConductorTrips() {
  const result = await apiRequest("/conductor/trips", { authenticated: true });
  return result.data;
}


\r\n
