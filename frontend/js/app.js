import {
  bookTrip,
  cancelBooking,
  claimTrip,
  clearSession,
  createOperatorTrip,
  fetchTrips,
  getBookings,
  getConductors,
  getConductorTrips,
  getCurrentUser,
  getOperatorRoutes,
  getOperatorSummary,
  getOperatorTrips,
  getToken,
  getUnassignedTrips,
  loginUser,
  payBooking,
  registerUser,
  saveSession,
  updateBookingStatus,
  updateOperatorTrip,
} from "./api.js?v=role-dashboards-4";
import { logoutSession, renderRoleDashboard, restoreUserSession } from "./role-routing.mjs";

const authPanel = document.getElementById("auth-panel");
const dashboardRoot = document.getElementById("dashboard-root");
const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");
const logoutButton = document.getElementById("logout-button");
const accountNav = document.getElementById("account-nav");
const accountLabel = document.getElementById("account-label");
const messageEl = document.getElementById("message");
let currentUser = null;
let controlId = 0;

window.addEventListener("seatdesk:session-expired", () => {
  renderLogin();
  setMessage("Your session expired. Please sign in again.", "error");
});

function element(tag, className = "", text = undefined) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = String(text);
  return node;
}

function setMessage(text = "", kind = "info") {
  messageEl.textContent = text;
  if (kind === "error") messageEl.dataset.kind = "error";
  else delete messageEl.dataset.kind;
}

function button(text, onClick, className = "") {
  const control = element("button", className, text);
  control.type = "button";
  control.addEventListener("click", () => withBusyControl(control, onClick, "Workingâ€¦"));
  return control;
}

async function withBusyControl(control, action, busyLabel) {
  if (control?.disabled) return;
  const originalLabel = control?.textContent;
  if (control) {
    control.disabled = true;
    control.setAttribute("aria-busy", "true");
    control.textContent = busyLabel;
  }
  try {
    return await action();
  } finally {
    if (control?.isConnected) {
      control.disabled = false;
      control.removeAttribute("aria-busy");
      control.textContent = originalLabel;
    }
  }
}

function handleFormSubmit(form, action, busyLabel) {
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const submitButton = form.querySelector('button[type="submit"]');
    void withBusyControl(submitButton, () => action(event), busyLabel);
  });
}

function sectionCard(title, description = "") {
  const section = element("section", "section-card");
  section.appendChild(element("h2", "", title));
  if (description) section.appendChild(element("p", "section-description", description));
  return section;
}

function labeledControl(labelText, type, value = "", options = {}) {
  const wrapper = element("div", "control-group");
  const id = `seatdesk-control-${++controlId}`;
  const label = element("label", "", labelText);
  label.htmlFor = id;
  const input = element(type === "select" ? "select" : "input");
  input.id = id;
  if (type !== "select") input.type = type;
  if (type === "select") {
    for (const optionData of options.choices || []) {
      const option = element("option", "", optionData.label);
      option.value = optionData.value;
      input.appendChild(option);
    }
  }
  if (options.required) input.required = true;
  if (options.min !== undefined) input.min = String(options.min);
  if (options.max !== undefined) input.max = String(options.max);
  if (options.step !== undefined) input.step = String(options.step);
  if (options.placeholder) input.placeholder = options.placeholder;
  input.value = value ?? "";
  wrapper.append(label, input);
  return { wrapper, input };
}

function emptyState(message) {
  return element("p", "empty-state", message);
}

function formatMoney(amount) {
  return `â‚¹${Number(amount || 0).toLocaleString("en-IN")}`;
}

function formatDeparture(value) {
  return value ? `${value.replace("T", " ")} IST` : "Departure not set";
}

function toApiDeparture(value) {
  if (!value) return "";
  return `${value.replace("T", " ")}:00`;
}

function toDateTimeInput(value) {
  return value ? value.replace(" ", "T").slice(0, 16) : "";
}

function seatDeskTimestamp() {
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-US", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date()).map(({ type, value }) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}:${parts.second}`;
}

function isDeparturePast(value) {
  return Boolean(value) && value.replace("T", " ").slice(0, 19) <= seatDeskTimestamp();
}

function addDashboardHeader(user, dashboard) {
  const header = element("div", "dashboard-header");
  const titleGroup = element("div");
  titleGroup.append(
    element("span", "role-pill", dashboard.label),
    element("h1", "", dashboard.title),
    element("p", "", `Signed in as ${user.full_name}`),
  );
  header.appendChild(titleGroup);
  dashboardRoot.appendChild(header);
  dashboardRoot.dataset.role = dashboard.key;
  accountLabel.textContent = `${user.full_name} Â· ${dashboard.label}`;
  accountNav.hidden = false;
}

function renderLogin() {
  currentUser = null;
  dashboardRoot.replaceChildren();
  dashboardRoot.hidden = true;
  dashboardRoot.removeAttribute("data-role");
  accountNav.hidden = true;
  authPanel.hidden = false;
}

function tripCard(trip, { passenger = false, unassigned = false } = {}) {
  const card = element("article", "trip-card");
  const cardHeader = element("div", "trip-card-header");
  cardHeader.appendChild(element("h3", "", `${trip.origin} â†’ ${trip.destination}`));
  if (unassigned) cardHeader.appendChild(element("span", "status-badge", "Unassigned"));
  card.appendChild(cardHeader);
  card.append(
    element("p", "", `${formatDeparture(trip.departure_at)} Â· ${trip.bus_type}`),
    element("p", "", `${formatMoney(trip.fare_inr)} per seat Â· ${trip.seats_left} seats available`),
  );

  if (passenger) {
    const actions = element("div", "trip-actions");
    const seatControl = labeledControl("Seats", "select", "1", {
      choices: Array.from({ length: Math.max(0, Math.min(6, trip.seats_left)) }, (_, index) => ({
        value: String(index + 1),
        label: String(index + 1),
      })),
    });
    seatControl.input.className = "seat-select";
    seatControl.input.disabled = trip.seats_left <= 0;
    actions.appendChild(seatControl.wrapper);
    actions.appendChild(button("Book seats", async () => {
      await runAction(async () => {
        const result = await bookTrip(trip.id, seatControl.input.value);
        setMessage(`Booking #${result.data.id} created (${result.data.status}).`);
        await renderDashboard(currentUser);
      });
    }, ""));
    card.appendChild(actions);
  } else if (unassigned) {
    card.appendChild(button("Assign to my operator account", async () => {
      await runAction(async () => {
        await claimTrip(trip.id);
        setMessage("Trip assigned to your operator account.");
        await renderDashboard(currentUser);
      });
    }));
  }

  return card;
}

async function runAction(action) {
  try {
    await action();
  } catch (error) {
    if (getToken()) setMessage(error.message || "SeatDesk request failed", "error");
  }
}

function renderBookingTable(section, bookings, { staff = false, onChanged } = {}) {
  if (!bookings.length) {
    section.appendChild(emptyState("No bookings to show yet."));
    return;
  }
  const wrap = element("div", "table-wrap");
  const table = element("table");
  const head = element("thead");
  const headerRow = element("tr");
  const columns = staff
    ? ["Booking", "Passenger", "Trip", "Departure", "Seats", "Amount", "Status", "Actions"]
    : ["Booking", "Trip", "Departure", "Seats", "Amount", "Status", "Actions"];
  columns.forEach((column) => headerRow.appendChild(element("th", "", column)));
  head.appendChild(headerRow);
  table.appendChild(head);
  const body = element("tbody");

  for (const booking of bookings) {
    const row = element("tr");
    const values = [
      `#${booking.id}`,
      ...(staff ? [booking.passenger_name || `Passenger #${booking.passenger_id}`] : []),
      `${booking.origin || "Trip"} â†’ ${booking.destination || `#${booking.trip_id}`}`,
      formatDeparture(booking.departure_at),
      booking.seats,
      formatMoney(booking.amount_inr),
    ];
    values.forEach((value) => row.appendChild(element("td", "", value)));
    const statusCell = element("td");
    statusCell.appendChild(element("span", `status-badge status-${booking.status}`, booking.status));
    row.appendChild(statusCell);
    const actionCell = element("td");
    const actions = element("div", "inline-actions");

    if (staff && onChanged && booking.status === "confirmed") {
      actions.appendChild(button("Mark boarded", () => onChanged(booking.id, "boarded"), "button-quiet"));
    } else if (staff && onChanged && booking.status === "boarded") {
      actions.appendChild(button("Complete trip", () => onChanged(booking.id, "completed"), "button-quiet"));
    } else if (!staff && booking.status === "held") {
      actions.appendChild(button("Pay", () => runAction(async () => {
        await payBooking(booking.id);
        setMessage(`Booking #${booking.id} confirmed.`);
        await renderDashboard(currentUser);
      })));
    }
    if (!staff && ["held", "confirmed"].includes(booking.status) && !isDeparturePast(booking.departure_at)) {
      actions.appendChild(button("Cancel", () => runAction(async () => {
        await cancelBooking(booking.id);
        setMessage(`Booking #${booking.id} cancelled.`);
        await renderDashboard(currentUser);
      }), "button-danger"));
    }
    if (!actions.childElementCount) actions.appendChild(element("span", "", "â€”"));
    actionCell.appendChild(actions);
    row.appendChild(actionCell);
    body.appendChild(row);
  }

  table.appendChild(body);
  wrap.appendChild(table);
  section.appendChild(wrap);
}

async function renderPassengerDashboard() {
  const layout = element("div", "dashboard-columns");
  const searchSection = sectionCard("Search available trips", "Compare routes, departure times, fares and remaining seats.");
  const searchForm = element("form", "form-grid");
  const origin = labeledControl("Origin", "text", "", { placeholder: "e.g. Patna" });
  const destination = labeledControl("Destination", "text", "", { placeholder: "e.g. Delhi" });
  const today = seatDeskTimestamp().slice(0, 10);
  const travelDate = labeledControl("Travel date", "date", "", { min: today });
  const maxFare = labeledControl("Maximum fare (â‚¹)", "number", "", { min: 1, step: 1 });
  const searchButton = element("button", "", "Search trips");
  searchButton.type = "submit";
  searchForm.append(origin.wrapper, destination.wrapper, travelDate.wrapper, maxFare.wrapper, searchButton);
  const results = element("div", "trip-grid");
  searchSection.append(searchForm, results);

  const bookingsSection = sectionCard("My booking history", "Your bookings and their latest status.");
  layout.append(searchSection, bookingsSection);
  dashboardRoot.appendChild(layout);

  const loadTrips = async () => {
    results.replaceChildren();
    try {
      const page = await fetchTrips(origin.input.value, destination.input.value, maxFare.input.value, travelDate.input.value);
      results.appendChild(element("p", "section-description", `${page.total} trips found`));
      if (!page.items.length) results.appendChild(emptyState("No trips match these search details."));
      page.items.forEach((trip) => results.appendChild(tripCard(trip, { passenger: true })));
    } catch (error) {
      results.appendChild(emptyState(error.message || "Could not load trips."));
    }
  };
  handleFormSubmit(searchForm, loadTrips, "Searchingâ€¦");
  const bookings = await getBookings();
  renderBookingTable(bookingsSection, bookings.items || []);
  await loadTrips();
}

function routeChoices(routes) {
  return [{ value: "", label: "Choose route" }, ...routes.map((route) => ({
    value: String(route.id),
    label: `${route.origin} â†’ ${route.destination}`,
  }))];
}

function conductorChoices(conductors) {
  return [{ value: "", label: "No conductor assigned" }, ...conductors.map((conductor) => ({
    value: String(conductor.id),
    label: conductor.full_name,
  }))];
}

function renderOperatorTripEdit(trip, routes, conductors) {
  const details = element("details", "trip-edit");
  details.appendChild(element("summary", "", "Edit trip and conductor assignment"));
  const form = element("form", "trip-edit-grid");
  const route = labeledControl("Route", "select", String(trip.route_id), { choices: routeChoices(routes) });
  const operator = labeledControl("Operator display name", "text", trip.operator, { required: true });
  const departure = labeledControl("Departure (IST)", "datetime-local", toDateTimeInput(trip.departure_at), { required: true });
  const busType = labeledControl("Bus type", "text", trip.bus_type, { required: true });
  const fare = labeledControl("Fare per seat (â‚¹)", "number", String(trip.fare_inr), { min: 1, step: 1, required: true });
  const seats = labeledControl("Total seats", "number", String(trip.total_seats), { min: Math.max(1, trip.booked_seats), max: 100, step: 1, required: true });
  const conductor = labeledControl("Assigned conductor", "select", trip.conductor_id == null ? "" : String(trip.conductor_id), { choices: conductorChoices(conductors) });
  const submit = element("button", "", "Save trip");
  submit.type = "submit";
  form.append(route.wrapper, operator.wrapper, departure.wrapper, busType.wrapper, fare.wrapper, seats.wrapper, conductor.wrapper, submit);
  handleFormSubmit(form, async () => {
    await runAction(async () => {
      await updateOperatorTrip(trip.id, {
        route_id: Number(route.input.value),
        operator: operator.input.value.trim(),
        departure_at: toApiDeparture(departure.input.value),
        bus_type: busType.input.value.trim(),
        fare_inr: Number(fare.input.value),
        total_seats: Number(seats.input.value),
        conductor_id: conductor.input.value ? Number(conductor.input.value) : null,
      });
      setMessage(`Trip #${trip.id} updated.`);
      await renderDashboard(currentUser);
    });
  }, "Savingâ€¦");
  details.appendChild(form);
  return details;
}

function operatorTripCard(trip, routes, conductors) {
  const card = element("article", "trip-card");
  card.appendChild(element("h3", "", `${trip.origin} â†’ ${trip.destination}`));
  card.append(
    element("p", "", `${formatDeparture(trip.departure_at)} Â· ${trip.bus_type}`),
    element("p", "", `${formatMoney(trip.fare_inr)} Â· ${trip.booked_seats}/${trip.total_seats} seats booked`),
    element("p", "", `Conductor: ${trip.conductor_name || "Not assigned"}`),
    renderOperatorTripEdit(trip, routes, conductors),
  );
  return card;
}

function renderCreateTripForm(section, routes, conductors, user) {
  const form = element("form", "form-grid");
  const route = labeledControl("Route", "select", "", { choices: routeChoices(routes) });
  const operator = labeledControl("Operator display name", "text", user.full_name, { required: true });
  const departure = labeledControl("Departure (IST)", "datetime-local", "", { required: true });
  const busType = labeledControl("Bus type", "text", "AC Seater", { required: true });
  const fare = labeledControl("Fare per seat (â‚¹)", "number", "", { min: 1, step: 1, required: true });
  const seats = labeledControl("Total seats", "number", "40", { min: 1, max: 100, step: 1, required: true });
  const conductor = labeledControl("Assign conductor", "select", "", { choices: conductorChoices(conductors) });
  const submit = element("button", "", "Create trip");
  submit.type = "submit";
  submit.disabled = routes.length === 0;
  form.append(route.wrapper, operator.wrapper, departure.wrapper, busType.wrapper, fare.wrapper, seats.wrapper, conductor.wrapper, submit);
  handleFormSubmit(form, async () => {
    await runAction(async () => {
      await createOperatorTrip({
        route_id: Number(route.input.value),
        operator: operator.input.value.trim(),
        departure_at: toApiDeparture(departure.input.value),
        bus_type: busType.input.value.trim(),
        fare_inr: Number(fare.input.value),
        total_seats: Number(seats.input.value),
        conductor_id: conductor.input.value ? Number(conductor.input.value) : null,
      });
      setMessage("Trip created and assigned to your operator account.");
      await renderDashboard(currentUser);
    });
  }, "Creatingâ€¦");
  section.appendChild(form);
  if (!routes.length) section.appendChild(emptyState("Add a route before creating trips."));
}

function renderMetric(label, value) {
  const item = element("div", "metric");
  item.append(element("span", "", label), element("strong", "", value));
  return item;
}

async function renderOperatorDashboard(user) {
  const [summary, trips, unassigned, routes, conductors, bookings] = await Promise.all([
    getOperatorSummary(),
    getOperatorTrips(),
    getUnassignedTrips(),
    getOperatorRoutes(),
    getConductors(),
    getBookings(),
  ]);

  const stats = sectionCard("Operations overview", "Activity for trips assigned to your operator account.");
  const metrics = element("div", "metrics");
  const bookingCount = Object.values(summary.bookings_by_status || {}).reduce((sum, count) => sum + count, 0);
  metrics.append(
    renderMetric("Managed trips", trips.length),
    renderMetric("Bookings", bookingCount),
    renderMetric("Net revenue", formatMoney(summary.revenue_inr)),
    renderMetric("Busiest route", summary.busiest_route || "â€”"),
  );
  stats.appendChild(metrics);
  dashboardRoot.appendChild(stats);

  const createSection = sectionCard("Create a trip", "New trips are owned by your operator account; choose an optional conductor.");
  renderCreateTripForm(createSection, routes, conductors, user);
  dashboardRoot.appendChild(createSection);

  const tripsSection = sectionCard("My trips", "Edit trip details and manage conductor assignments.");
  const tripGrid = element("div", "trip-grid");
  if (trips.length) trips.forEach((trip) => tripGrid.appendChild(operatorTripCard(trip, routes, conductors)));
  else tripGrid.appendChild(emptyState("No trips are assigned to this operator yet."));
  tripsSection.appendChild(tripGrid);
  dashboardRoot.appendChild(tripsSection);

  const unassignedSection = sectionCard("Unassigned trips", "Legacy trips can be claimed once. Claims are enforced by the backend.");
  const unassignedGrid = element("div", "trip-grid");
  if (unassigned.length) unassigned.forEach((trip) => unassignedGrid.appendChild(tripCard(trip, { unassigned: true })));
  else unassignedGrid.appendChild(emptyState("There are no unassigned trips."));
  unassignedSection.appendChild(unassignedGrid);
  dashboardRoot.appendChild(unassignedSection);

  const bookingsSection = sectionCard("Bookings for my trips", "Passenger names and booking status are limited to your assigned trips.");
  renderBookingTable(bookingsSection, bookings.items || [], {
    staff: true,
    onChanged: (id, status) => runAction(async () => {
      await updateBookingStatus(id, status);
      setMessage(`Booking #${id} marked ${status}.`);
      await renderDashboard(currentUser);
    }),
  });
  dashboardRoot.appendChild(bookingsSection);
}

async function renderConductorDashboard() {
  const [trips, bookings] = await Promise.all([getConductorTrips(), getBookings()]);
  const now = seatDeskTimestamp();
  const upcomingTrips = trips.filter((trip) => trip.departure_at > now);
  const pastTrips = trips.filter((trip) => trip.departure_at <= now);
  const assigned = sectionCard("My assigned trips", "Upcoming trips assigned to your conductor account.");
  const metrics = element("div", "metrics");
  const actionableBookings = (bookings.items || []).filter((booking) => ["confirmed", "boarded"].includes(booking.status)).length;
  metrics.append(renderMetric("Assigned trips", trips.length), renderMetric("Active passengers", actionableBookings));
  assigned.appendChild(metrics);
  const tripGrid = element("div", "trip-grid");
  if (upcomingTrips.length) upcomingTrips.forEach((trip) => tripGrid.appendChild(tripCard(trip)));
  else tripGrid.appendChild(emptyState("No trips are assigned to you yet. Ask an operator to assign you to a trip."));
  assigned.appendChild(tripGrid);
  dashboardRoot.appendChild(assigned);

  const history = sectionCard("Past trip history", "Completed and past assigned trips remain available for review.");
  const historyGrid = element("div", "trip-grid");
  if (pastTrips.length) pastTrips.forEach((trip) => historyGrid.appendChild(tripCard(trip)));
  else historyGrid.appendChild(emptyState("No past assigned trips yet."));
  history.appendChild(historyGrid);
  dashboardRoot.appendChild(history);

  const bookingsSection = sectionCard("Passengers and bookings", "Passenger and booking details are returned only for your assigned trips.");
  renderBookingTable(bookingsSection, bookings.items || [], {
    staff: true,
    onChanged: (id, status) => runAction(async () => {
      await updateBookingStatus(id, status);
      setMessage(`Booking #${id} marked ${status}.`);
      await renderDashboard(currentUser);
    }),
  });
  dashboardRoot.appendChild(bookingsSection);
}

async function renderDashboard(user) {
  const rendered = renderRoleDashboard(user, {
    passenger: () => renderPassengerDashboard(),
    operator: () => renderOperatorDashboard(user),
    conductor: () => renderConductorDashboard(),
  });
  currentUser = user;
  authPanel.hidden = true;
  dashboardRoot.hidden = false;
  dashboardRoot.replaceChildren();
  addDashboardHeader(user, rendered.dashboard);
  await rendered.render();
}

handleFormSubmit(loginForm, async () => {
  setMessage("Signing inâ€¦");
  let user;
  try {
    const result = await loginUser(document.getElementById("email").value.trim(), document.getElementById("password").value);
    saveSession({ access_token: result.data.access_token });
    user = await getCurrentUser();
    saveSession({ access_token: result.data.access_token, user });
  } catch (error) {
    clearSession();
    renderLogin();
    setMessage(error.message || "Could not sign in to SeatDesk.", "error");
    return;
  }
  try {
    await renderDashboard(user);
    setMessage(`Signed in as ${user.full_name}.`);
  } catch (error) {
    if (getToken()) {
      setMessage(`Signed in, but the dashboard could not load: ${error.message || "SeatDesk request failed"}`, "error");
    }
  }
}, "Signing inâ€¦");

handleFormSubmit(registerForm, async () => {
  setMessage("Creating your accountâ€¦");
  try {
    const fullName = document.getElementById("register-full-name").value.trim();
    const email = document.getElementById("register-email").value.trim();
    const password = document.getElementById("register-password").value;
    const result = await registerUser(email, password, fullName);
    saveSession({ access_token: result.data.access_token });
    const user = await getCurrentUser();
    saveSession({ access_token: result.data.access_token, user });
    registerForm.reset();
    try {
      await renderDashboard(user);
      setMessage(`Account created for ${user.full_name}.`);
    } catch (error) {
      setMessage(`Account created, but the dashboard could not load: ${error.message || "SeatDesk request failed"}`, "error");
    }
  } catch (error) {
    if (getToken()) setMessage(error.message || "Could not create your account.", "error");
  }
}, "Creating accountâ€¦");

logoutButton.addEventListener("click", () => {
  logoutSession(clearSession, () => {
    renderLogin();
    window.location.hash = "login-form";
    document.getElementById("login-form").scrollIntoView({ behavior: "smooth", block: "center" });
    document.getElementById("email").focus({ preventScroll: true });
    setMessage("You have been logged out.");
  });
});

async function initialize() {
  if (!getToken()) {
    renderLogin();
    return;
  }
  let restored;
  try {
    restored = await restoreUserSession({
      getToken,
      getCurrentUser,
      saveUser: (user) => saveSession({ user }),
      clearSession,
    });
  } catch (error) {
    renderLogin();
    setMessage(error.message || "Could not restore your SeatDesk session.", "error");
    return;
  }
  if (restored) {
    try {
      await renderDashboard(restored.user);
      setMessage(`Welcome back, ${restored.user.full_name}.`);
    } catch (error) {
      if (getToken()) {
        setMessage(`Your session is active, but the dashboard could not load: ${error.message || "SeatDesk request failed"}`, "error");
      }
    }
  } else {
      renderLogin();
  }
}

initialize();
