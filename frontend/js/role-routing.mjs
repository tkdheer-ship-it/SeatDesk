export const ROLE_DASHBOARDS = Object.freeze({
  passenger: Object.freeze({ key: "passenger", title: "Passenger dashboard", label: "Passenger" }),
  operator: Object.freeze({ key: "operator", title: "Operator dashboard", label: "Operator" }),
  conductor: Object.freeze({ key: "conductor", title: "Conductor dashboard", label: "Conductor" }),
});

export function normalizeRole(role) {
  return typeof role === "string" ? role.trim().toLowerCase() : "";
}

export function dashboardForRole(role) {
  return ROLE_DASHBOARDS[normalizeRole(role)] || null;
}

export function renderRoleDashboard(user, renderers) {
  const dashboard = dashboardForRole(user?.role);
  if (!dashboard) throw new Error("This account does not have a supported SeatDesk role");
  const render = renderers[dashboard.key];
  if (typeof render !== "function") throw new Error(`Missing ${dashboard.key} dashboard renderer`);
  return { dashboard, render: () => render(user, dashboard) };
}

export async function restoreUserSession({ getToken, getCurrentUser, saveUser, clearSession }) {
  if (!getToken()) return null;

  let unsupportedRole = false;
  try {
    const user = await getCurrentUser();
    const dashboard = dashboardForRole(user?.role);
    if (!dashboard) {
      unsupportedRole = true;
      throw new Error("This account does not have a supported SeatDesk role");
    }
    saveUser(user);
    return { user, dashboard };
  } catch (error) {
    if (unsupportedRole || error.status === 401) clearSession();
    throw error;
  }
}

export function logoutSession(clearSession, redirectToLogin) {
  clearSession();
  redirectToLogin();
}
