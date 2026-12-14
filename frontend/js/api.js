const LOCAL_API_URL = "http://127.0.0.1:8000";
const DEPLOYED_API_URL = "https://seatdesk-backend-n6ry.onrender.com";
const API_BASE_URL = ["localhost", "127.0.0.1"].includes(window.location.hostname)
  ? LOCAL_API_URL
  : DEPLOYED_API_URL;

function fetchTrips(origin, destination, maxFare) {
  const params = [];

  if (origin) {
    params.push("origin=" + encodeURIComponent(origin));
  }

  if (destination) {
    params.push("destination=" + encodeURIComponent(destination));
  }

  if (maxFare) {
    params.push("max_fare=" + encodeURIComponent(maxFare));
  }

  const queryString = params.length > 0
    ? "?" + params.join("&")
    : "";

  const url = API_BASE_URL + "/trips" + queryString;

  return fetch(url).then(function (res) {
    return res.json().then(function (data) {
      return {
        status: res.status,
        ok: res.ok,
        data: data
      };
    });
  });
}

function loginUser(email, password) {
  return fetch(API_BASE_URL + "/auth/login", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      email: email,
      password: password
    })
  }).then(function (res) {
    return res.json().then(function (data) {
      return {
        status: res.status,
        ok: res.ok,
        data: data
      };
    });
  });
}

function bookTrip(tripId, token) {
  return fetch(API_BASE_URL + "/bookings", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": "Bearer " + token
    },
    body: JSON.stringify({
      trip_id: Number(tripId),
      seats: 1
    })
  }).then(function (res) {
    return res.json().then(function (data) {
      return {
        status: res.status,
        ok: res.ok,
        data: data
      };
    });
  });
}
