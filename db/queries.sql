-- Report queries. Run them against the seeded database:
--   docker compose exec db psql -U wiremit -d wiremit -f /queries/queries.sql


-- (a) PENDING transfers older than 1 hour, with customer and recipient names.
--     Oldest first: the longest-stuck transfer needs attention first.
SELECT t.id        AS transfer_id,
       c.full_name AS customer_name,
       r.full_name AS recipient_name,
       t.amount,
       t.created_at
FROM transfers t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < now() - interval '1 hour'
ORDER BY t.created_at;


-- (b) Total amount and total fees per customer for this month, highest first.
--     "This month" is the calendar month in Harare time, whatever timezone the
--     server uses. FAILED and CANCELLED transfers are left out: no money moved
--     and no fee was earned.
SELECT c.id          AS customer_id,
       c.full_name   AS customer_name,
       sum(t.amount) AS total_amount,
       sum(t.fee)    AS total_fees
FROM transfers t
JOIN customers c ON c.id = t.customer_id
WHERE t.status IN ('PENDING', 'PAID')
  AND t.created_at >= date_trunc('month', now() AT TIME ZONE 'Africa/Harare') AT TIME ZONE 'Africa/Harare'
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC;


-- (c) Customers who have never sent a transfer.
--     NOT EXISTS rather than NOT IN: NOT IN returns no rows at all if the
--     subquery ever contains a NULL.
SELECT c.id, c.full_name, c.email
FROM customers c
WHERE NOT EXISTS (SELECT 1 FROM transfers t WHERE t.customer_id = c.id)
ORDER BY c.id;
