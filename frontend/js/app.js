(function () {
  const TOKEN_KEY = "seatdesk_token";

  const loginForm = document.getElementById("login-form");
  const emailInput = document.getElementById("email");
  const passwordInput = document.getElementById("password");

  const searchForm = document.getElementById("search-form");
  const originInput = document.getElementById("origin");
  const destinationInput = document.getElementById("destination");
  const maxFareInput = document.getElementById("max-fare");

  const messageEl = document.getElementById("message");
  const tripListEl = document.getElementById("trip-list");

  function setMessage(text) {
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
    return /^[1-9]\d*$/.test(value);
  }

  function runSearch(skipMessageUpdate) {
    const origin = originInput.value.trim();
    const destination = destinationInput.value.trim();
    const maxFare = maxFareInput.value.trim();

    if (maxFare !== "" && !isPositiveWholeNumber(maxFare)) {
      setMessage("Max fare must be a positive whole number");
      return;
    }

    fetchTrips(origin, destination, maxFare)
      .then(function (result) {
        if (result.ok) {
          renderTrips(result.data.items);

          if (!skipMessageUpdate) {
            setMessage(result.data.total + " trips found");
          }
        } else if (
          result.data &&
          typeof result.data.detail === "string"
        ) {
          setMessage(result.data.detail);
        }
      })
      .catch(function () {
        setMessage("Could not reach SeatDesk");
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
      .then(function (result) {
        if (
          result.status === 200 &&
          result.data &&
          result.data.access_token
        ) {
          localStorage.setItem(TOKEN_KEY, result.data.access_token);
          setMessage("Logged in as " + email);
        } else if (
          result.data &&
          typeof result.data.detail === "string"
        ) {
          setMessage(result.data.detail);
        }
      })
      .catch(function () {
        setMessage("Could not reach SeatDesk");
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

    const token = localStorage.getItem(TOKEN_KEY);

    if (!token) {
      setMessage("Please log in first");
      return;
    }

    const tripId = target.getAttribute("data-trip-id");

    bookTrip(tripId, token)
      .then(function (result) {
        if (result.status === 201 && result.data) {
          setMessage(
            "Seat held: booking #" +
            result.data.id +
            ", INR " +
            result.data.amount_inr
          );

          runSearch(true);
        } else if (
          result.data &&
          typeof result.data.detail === "string"
        ) {
          setMessage(result.data.detail);
        }
      })
      .catch(function () {
        setMessage("Could not reach SeatDesk");
      });
  });

  window.addEventListener("DOMContentLoaded", function () {
    runSearch(false);
  });
})();
