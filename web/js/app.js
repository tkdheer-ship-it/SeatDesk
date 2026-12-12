import {
  bookTrip,
  fetchTrips,
  getCurrentUser,
  getToken,
  loginUser,
  registerUser,
  saveSession,
} from "./api.js?v=auth-register-1";

(function () {
  const loginForm = document.getElementById("login-form");
  const emailInput = document.getElementById("email");
  const passwordInput = document.getElementById("password");
  const registerForm = document.getElementById("register-form");

  const searchForm = document.getElementById("search-form");
  const originInput = document.getElementById("origin");
  const destinationInput = document.getElementById("destination");
  const maxFareInput = document.getElementById("max-fare");

  const messageEl = document.getElementById("message");
  const tripListEl = document.getElementById("trip-list");
  let messageVersion = 0;

  function setMessage(text) {
    messageVersion += 1;
    messageEl.textContent = text;
  }

  function clearTripList() {
    while (tripListEl.firstChild) {
      tripListEl.removeChild(tripListEl.firstChild);
    }
  }

  function renderTrips(items) {
    clearTripList();

    if (!items || items.length === 0) {
      const emptyEl = document.createElement("p");
      emptyEl.className = "empty";
      emptyEl.textContent = "No trips found";
      tripListEl.appendChild(emptyEl);
      return;
    }

    items.forEach(function (trip) {
      const card = document.createElement("article");
      card.className = "trip-card";

      const title = document.createElement("h3");
      title.textContent = trip.origin + " to " + trip.destination;

      const operatorP = document.createElement("p");
      operatorP.textContent = trip.operator + " - " + trip.bus_type;

      const departureP = document.createElement("p");
      departureP.textContent = trip.departure_at;

      const fareP = document.createElement("p");
      fareP.textContent = "INR " + trip.fare_inr;

      const seatsP = document.createElement("p");
      seatsP.textContent = trip.seats_left + " seats left";

      const bookBtn = document.createElement("button");
      bookBtn.type = "button";
      bookBtn.className = "book-btn";
      bookBtn.setAttribute("data-trip-id", String(trip.id));
      bookBtn.textContent = "Book Seat";

      card.appendChild(title);
      card.appendChild(operatorP);
      card.appendChild(departureP);
      card.appendChild(fareP);
      card.appendChild(seatsP);
      card.appendChild(bookBtn);

      tripListEl.appendChild(card);
    });
  }

  function isPositiveWholeNumber(value) {
    return /^\d+$/.test(value) && /[1-9]/.test(value);
  }

  function runSearch(skipMessageUpdate) {
    const origin = originInput.value.trim();
    const destination = destinationInput.value.trim();
    const maxFare = maxFareInput.value.trim();

    if (maxFare !== "" && !isPositiveWholeNumber(maxFare)) {
      if (!skipMessageUpdate) {
        setMessage("Max fare must be a positive whole number");
      }
      return;
    }

    const requestMessageVersion = messageVersion;
    fetchTrips(origin, destination, maxFare)
      .then(function (result) {
        renderTrips(result.items);

        if (!skipMessageUpdate && messageVersion === requestMessageVersion) {
          setMessage(result.total + " trips found");
        }
      })
      .catch(function (error) {
        if (!skipMessageUpdate && messageVersion === requestMessageVersion) {
          setMessage(error.message || "Could not reach SeatDesk");
        }
      });
  }

  searchForm.addEventListener("submit", function (event) {
    event.preventDefault();
    runSearch(false);
  });

  loginForm.addEventListener("submit", function (event) {
    event.preventDefault();

    const email = emailInput.value.trim();
    const password = passwordInput.value;

    loginUser(email, password)
      .then(async function (result) {
        saveSession({ access_token: result.data.access_token });
        const user = await getCurrentUser();
        saveSession({ access_token: result.data.access_token, user });
        setMessage("Logged in as " + email);
      })
      .catch(function (error) {
        setMessage(error.message || "Could not reach SeatDesk");
      });
  });

  registerForm.addEventListener("submit", function (event) {
    event.preventDefault();

    const fullName = document.getElementById("register-full-name").value.trim();
    const email = document.getElementById("register-email").value.trim();
    const password = document.getElementById("register-password").value;

    registerUser(email, password, fullName)
      .then(async function (result) {
        saveSession({ access_token: result.data.access_token });
        const user = await getCurrentUser();
        saveSession({ access_token: result.data.access_token, user });
        setMessage("Account created and logged in as " + user.full_name);
        registerForm.reset();
      })
      .catch(function (error) {
        setMessage(error.message || "Could not reach SeatDesk");
      });
  });

  tripListEl.addEventListener("click", function (event) {
    const target = event.target;

    if (
      !target ||
      !target.classList ||
      !target.classList.contains("book-btn")
    ) {
      return;
    }

    if (!getToken()) {
      setMessage("Please log in first");
      return;
    }

    const tripId = target.getAttribute("data-trip-id");

    bookTrip(tripId)
      .then(function (result) {
        if (result.status === 201 && result.data) {
          setMessage(
            "Seat held: booking #" +
            result.data.id +
            ", INR " +
            result.data.amount_inr
          );

          runSearch(true);
        }
      })
      .catch(function (error) {
        setMessage(error.message || "Could not reach SeatDesk");
      });
  });

  window.addEventListener("DOMContentLoaded", function () {
    runSearch(false);
  });
})();
