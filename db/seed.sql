-- Sample data (fictional people, fake contact details).
--
-- Transfer dates are relative to now(), so the report queries always have
-- something to show. Every fee follows the rule: max(2.00, 3% of amount).
-- Note: "this month" rows are a few hours old, so if you seed in the first
-- few hours of the 1st of a month, some of them land in the previous month.

INSERT INTO customers (full_name, email, phone) VALUES
    ('Tendai Moyo',    'tendai.moyo@example.com',    '+263770000001'),  -- 1
    ('Rudo Chikwanha', 'rudo.chikwanha@example.com', '+263770000002'),  -- 2
    ('Farai Ndlovu',   'farai.ndlovu@example.com',   '+263770000003'),  -- 3: has a recipient, never sent
    ('Chipo Mutasa',   'chipo.mutasa@example.com',   '+263770000004');  -- 4: no recipients yet

INSERT INTO recipients (customer_id, full_name, phone, country_code) VALUES
    (1, 'Nyasha Moyo',      '+263780000001', 'ZW'),  -- 1
    (1, 'Tafadzwa Moyo',    '+27820000002',  'ZA'),  -- 2
    (2, 'Kudzai Chikwanha', '+263780000003', 'ZW'),  -- 3
    (2, 'Blessing Sibanda', '+263780000004', 'ZW'),  -- 4
    (3, 'Tatenda Ndlovu',   '+263780000005', 'ZW');  -- 5

INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at, updated_at) VALUES
    (1, 1,  100.00,  3.00,  103.00, 'PAID',      now() - interval '4 hours',  now() - interval '4 hours'),   -- 1
    (1, 2,   50.00,  2.00,   52.00, 'PENDING',   now() - interval '2 hours',  now() - interval '2 hours'),   -- 2  stuck
    (1, 1, 1000.00, 30.00, 1030.00, 'PAID',      now() - interval '3 hours',  now() - interval '3 hours'),   -- 3
    (1, 2,  250.00,  7.50,  257.50, 'CANCELLED', now() - interval '2 hours',  now() - interval '1 hour'),    -- 4
    (2, 3,   66.67,  2.00,   68.67, 'PENDING',   now() - interval '8 hours',  now() - interval '8 hours'),   -- 5  stuck
    (2, 4,  500.00, 15.00,  515.00, 'FAILED',    now() - interval '5 hours',  now() - interval '5 hours'),   -- 6
    (2, 3,   10.00,  2.00,   12.00, 'PENDING',   now() - interval '10 minutes', now() - interval '10 minutes'), -- 7  recent
    (2, 4,  300.00,  9.00,  309.00, 'PAID',      date_trunc('month', now()) - interval '5 days',  date_trunc('month', now()) - interval '5 days'),   -- 8  last month
    (1, 1,  120.00,  3.60,  123.60, 'PAID',      date_trunc('month', now()) - interval '12 days', date_trunc('month', now()) - interval '12 days'),  -- 9  last month
    (2, 3,   75.50,  2.27,   77.77, 'PAID',      now() - interval '6 hours',  now() - interval '6 hours'),   -- 10 2.265 rounds up
    (1, 2,  400.00, 12.00,  412.00, 'PENDING',   now() - interval '5 hours',  now() - interval '5 hours');   -- 11 stuck
