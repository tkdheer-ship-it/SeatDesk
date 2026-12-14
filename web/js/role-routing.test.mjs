import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import test from "node:test";

import { dashboardForRole, logoutSession, renderRoleDashboard, restoreUserSession } from "./role-routing.mjs";

test("role values map to distinct dashboards regardless of case", () => {
  assert.deepEqual(
    ["PASSENGER", "OPERATOR", "CONDUCTOR"].map((role) => dashboardForRole(role)?.key),
    ["passenger", "operator", "conductor"],
  );
  assert.equal(dashboardForRole("admin"), null);
});

test("each authenticated role dispatches to its own dashboard renderer", () => {
  const renderedRoles = [];
  const renderers = Object.fromEntries(["passenger", "operator", "conductor"].map((role) => [
    role,
    (user, dashboard) => renderedRoles.push([user.role, dashboard.key, dashboard.title]),
  ]));

  for (const role of ["PASSENGER", "OPERATOR", "CONDUCTOR"]) {
    const user = { role };
    const dispatched = renderRoleDashboard(user, renderers);
    dispatched.render();
    assert.equal(dispatched.dashboard.key, role.toLowerCase());
  }

  assert.deepEqual(renderedRoles.map((entry) => entry[1]), ["passenger", "operator", "conductor"]);
  assert.equal(new Set(renderedRoles.map((entry) => entry[2])).size, 3);
});

test("refresh reloads the authoritative user and dashboard from the API", async () => {
  for (const role of ["PASSENGER", "OPERATOR", "CONDUCTOR"]) {
    let savedUser = null;
    let clearCount = 0;
    let fetchCount = 0;
    const result = await restoreUserSession({
      getToken: () => "active-token",
      getCurrentUser: async () => {
        fetchCount += 1;
        return { id: 3, full_name: "Live Account", role };
      },
      saveUser: (user) => { savedUser = user; },
      clearSession: () => { clearCount += 1; },
    });
    assert.equal(fetchCount, 1);
    assert.equal(result.dashboard.key, role.toLowerCase());
    assert.equal(savedUser, result.user);
    assert.equal(clearCount, 0);
  }
});

test("refresh clears an expired or unsupported session", async () => {
  let cleared = 0;
  await assert.rejects(
    restoreUserSession({
      getToken: () => "expired-token",
      getCurrentUser: async () => {
        const error = new Error("Session expired");
        error.status = 401;
        throw error;
      },
      saveUser: () => assert.fail("Must not save an invalid user"),
      clearSession: () => { cleared += 1; },
    }),
    /Session expired/,
  );
  assert.equal(cleared, 1);

  await assert.rejects(
    restoreUserSession({
      getToken: () => "active-token",
      getCurrentUser: async () => ({ role: "unknown" }),
      saveUser: () => assert.fail("Must not save an unsupported role"),
      clearSession: () => { cleared += 1; },
    }),
    /supported SeatDesk role/,
  );
  assert.equal(cleared, 2);
});

test("logout clears session before navigating back to login", () => {
  const state = new Map([["seatdesk_token", "token"], ["seatdesk_user", "cached user"]]);
  let destination = "";
  logoutSession(
    () => state.clear(),
    () => {
      assert.equal(state.size, 0);
      destination = "#login-form";
    },
  );
  assert.equal(destination, "#login-form");
});

test("both login forms are intercepted and send credentials as JSON", async () => {
  const clients = [
    {
      html: new URL("../index.html", import.meta.url),
      app: new URL("./app.js", import.meta.url),
      api: new URL("./api.js", import.meta.url),
    },
    {
      html: new URL("../../frontend/index.html", import.meta.url),
      app: new URL("../../frontend/js/app.js", import.meta.url),
      api: new URL("../../frontend/js/api.js", import.meta.url),
    },
  ];

  for (const client of clients) {
    const [html, app, api] = await Promise.all([
      readFile(client.html, "utf8"),
      readFile(client.app, "utf8"),
      readFile(client.api, "utf8"),
    ]);
    assert.equal((html.match(/id="login-form"/g) || []).length, 1);
    assert.equal((html.match(/id="register-form"/g) || []).length, 1);
    assert.match(html, /<form id="login-form"[^>]*method="post"/);
    assert.match(app, /handleFormSubmit\(loginForm, async \(\) => \{/);
    assert.match(app, /function handleFormSubmit\(form, action, busyLabel\) \{\s*form\.addEventListener\("submit", \(event\) => \{\s*event\.preventDefault\(\)/);
    assert.match(app, /window\.addEventListener\("seatdesk:session-expired"/);
    assert.match(app, /labeledControl\("Travel date", "date"/);
    assert.match(app, /function isDeparturePast\(value\) \{\s*return Boolean\(value\) && value\.replace\("T", " "\)\.slice\(0, 19\) <= seatDeskTimestamp\(\);\s*\}/);
    assert.match(app, /\["held", "confirmed"\]\.includes\(booking\.status\) && !isDeparturePast\(booking\.departure_at\)/);
    assert.match(api, /body: JSON\.stringify\(\{ email, password \}\)/);
    assert.match(api, /travel_date=\$\{encodeURIComponent\(travelDate\.trim\(\)\)\}/);
    assert.match(api, /clearSession\(\);\s*window\.dispatchEvent\(new Event\("seatdesk:session-expired"\)\)/);
  }
});

test("each client loads one entry module and all its local imports exist", async () => {
  const clients = [
    { html: new URL("../index.html", import.meta.url), app: new URL("./app.js", import.meta.url) },
    { html: new URL("../../frontend/index.html", import.meta.url), app: new URL("../../frontend/js/app.js", import.meta.url) },
  ];

  for (const client of clients) {
    const [html, app] = await Promise.all([
      readFile(client.html, "utf8"),
      readFile(client.app, "utf8"),
    ]);
    const scripts = [...html.matchAll(/<script\b[^>]*type="module"[^>]*src="([^"]+)"[^>]*>/g)];
    assert.equal(scripts.length, 1);
    await access(new URL(scripts[0][1], client.html));

    const imports = [...app.matchAll(/from\s+["']([^"']+)["']/g)];
    assert.ok(imports.length > 0);
    const importPaths = imports.map(([, specifier]) => specifier);
    assert.equal(new Set(importPaths).size, importPaths.length);
    for (const specifier of importPaths) await access(new URL(specifier, client.app));
  }
});
