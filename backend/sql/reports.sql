-- R1: Route-wise booking, seats and amount (exclude cancelled)
SELECT r.origin, r.destination,
       COUNT(b.id) AS booking_count,
       COALESCE(SUM(b.seats), 0) AS seats_booked,
       COALESCE(SUM(b.amount_inr), 0) AS amount_inr
FROM routes r
JOIN trips t ON t.route_id = r.id
JOIN bookings b ON b.trip_id = t.id
WHERE b.status <> 'cancelled'
GROUP BY r.id, r.origin, r.destination
ORDER BY r.id;

-- R2: Bus types with non-cancelled booking amount above 60000
SELECT t.bus_type, SUM(b.amount_inr) AS amount_inr
FROM trips t JOIN bookings b ON b.trip_id = t.id
WHERE b.status <> 'cancelled'
GROUP BY t.bus_type
HAVING SUM(b.amount_inr) > 60000;

-- R3: Trips with no booking of any status
SELECT t.id, r.origin, r.destination, COUNT(b.id) AS bookings
FROM trips t JOIN routes r ON r.id = t.route_id
LEFT JOIN bookings b ON b.trip_id = t.id
GROUP BY t.id, r.origin, r.destination
HAVING COUNT(b.id) = 0
ORDER BY t.id;

-- R4: Held bookings older than 15 minutes, using the SeatDesk IST clock
SELECT id, created_at
FROM bookings
WHERE status = 'held'
  AND datetime(created_at) < datetime('now', '+5 hours 30 minutes', '-15 minutes')
ORDER BY id;

-- R5: Ledger totals by entry type
SELECT entry_type, COUNT(*) AS entry_count, SUM(amount_inr) AS total_amount_inr
FROM ledger
GROUP BY entry_type
ORDER BY entry_type;
