-- Run after 68648_question_6_triggers.sql, one test at a time (Execute current line, Shift+F5), screenshotting each result.
-- Run the tests in order: some pass tests change stock that later tests rely on.
-- Use a copy of the database, or press Revert Changes afterwards, so the test orders and bids aren't kept.
-- All test times are 2026-11-06 18:00:00, the "now" of my generated data, so the results don't depend on when this is run.


--   TRIGGER 1 TESTS ---------------------------------------------------------
-- Listing 685 Tefal Air Fryer: active, 8 in stock, price 450, seller 40. Buyer 11 is a normal buyer


-- Before: check the starting stock
SELECT l.listing_id, l.status, b.quantity_available FROM listing l JOIN buy_now b ON b.listing_id = l.listing_id WHERE l.listing_id IN (685, 696, 700);

-- 1.1 PASS: buyer 11 buys 1 air fryer
INSERT INTO orders (quantity, street, city, postcode, country, date_placed, item_price, shipping_price, listing_id, buyer_id) VALUES (1, 'Flat 2, Parkinson Lodge', 'Arnoldfurt', 'B8 5AP', 'United Kingdom', '2026-11-06 18:00:00', 450, 12, 685, 11);
SELECT l.status, b.quantity_available FROM listing l JOIN buy_now b ON b.listing_id = l.listing_id WHERE l.listing_id = 685;
-- Expected: still active, stock 8 -> 7

-- 1.2 PASS (edge case): buying exactly the last 2 of listing 696 marks it sold
INSERT INTO orders (quantity, street, city, postcode, country, date_placed, item_price, shipping_price, listing_id, buyer_id) VALUES (2, 'Flat 2, Parkinson Lodge', 'Arnoldfurt', 'B8 5AP', 'United Kingdom', '2026-11-06 18:00:00', 27.99, 7, 696, 11);
SELECT l.status, b.quantity_available FROM listing l JOIN buy_now b ON b.listing_id = l.listing_id WHERE l.listing_id = 696;
-- Expected: stock 2 -> 0, status active -> sold

-- 1.3 FAIL: not enough stock (20 ordered, 7 left)
INSERT INTO orders (quantity, street, city, postcode, country, date_placed, item_price, shipping_price, listing_id, buyer_id) VALUES (20, 'Flat 2, Parkinson Lodge', 'Arnoldfurt', 'B8 5AP', 'United Kingdom', '2026-11-06 18:00:00', 450, 12, 685, 11);
-- Expected: ERROR: Not enough stock for this order

-- 1.4 FAIL (edge case): listing 696 sold out in test 1.2, so it can't be bought again
INSERT INTO orders (quantity, street, city, postcode, country, date_placed, item_price, shipping_price, listing_id, buyer_id) VALUES (1, 'Flat 2, Parkinson Lodge', 'Arnoldfurt', 'B8 5AP', 'United Kingdom', '2026-11-06 18:00:00', 27.99, 7, 696, 11);
-- Expected: ERROR: This listing is not active (sold, ended or withdrawn)

-- 1.5 FAIL: listing 6 was withdrawn but still has stock
INSERT INTO orders (quantity, street, city, postcode, country, date_placed, item_price, shipping_price, listing_id, buyer_id) SELECT 1, 'Flat 2, Parkinson Lodge', 'Arnoldfurt', 'B8 5AP', 'United Kingdom', '2026-11-06 18:00:00', price, 2.5, 6, 11 FROM buy_now WHERE listing_id = 6;
-- Expected: ERROR: This listing is not active (sold, ended or withdrawn)

-- 1.6 FAIL: user 74 is a buyer and a seller, and tries to buy their own listing 843
INSERT INTO orders (quantity, street, city, postcode, country, date_placed, item_price, shipping_price, listing_id, buyer_id) SELECT 1, street, city, postcode, country, '2026-11-06 18:00:00', 22, 7, 843, 74 FROM users WHERE user_id = 74;
-- Expected: ERROR: A seller cannot buy their own listing

-- 1.7 FAIL (edge case): one INSERT with two rows on listing 700 (2 in stock). The first row is fine, the second (2 more) is not
INSERT INTO orders (quantity, street, city, postcode, country, date_placed, item_price, shipping_price, listing_id, buyer_id) VALUES (1, 'Flat 2, Parkinson Lodge', 'Arnoldfurt', 'B8 5AP', 'United Kingdom', '2026-11-06 18:00:00', 9.5, 9, 700, 11), (2, 'Flat 2, Parkinson Lodge', 'Arnoldfurt', 'B8 5AP', 'United Kingdom', '2026-11-06 18:00:00', 9.5, 9, 700, 11);
SELECT l.status, b.quantity_available, (SELECT COUNT(*) FROM orders WHERE listing_id = 700 AND date_placed = '2026-11-06 18:00:00') AS new_orders FROM listing l JOIN buy_now b ON b.listing_id = l.listing_id WHERE l.listing_id = 700;
-- Expected: ERROR: Not enough stock for this order. Then stock still 2 and 0 new orders, because ABORT undid the first row too

-- 1.8 FAIL: changing the quantity of the order from test 1.1
UPDATE orders SET quantity = 5 WHERE listing_id = 685 AND buyer_id = 11 AND date_placed = '2026-11-06 18:00:00';
-- Expected: ERROR: An order's quantity or listing cannot be changed after it is placed

-- 1.9 PASS: other order columns can still be updated
UPDATE orders SET shipping_status = 'dispatched', dispatch_date = '2026-11-07' WHERE listing_id = 685 AND buyer_id = 11 AND date_placed = '2026-11-06 18:00:00';

-- 1.10 PASS (side effect check): pay for the two test orders, then re-run q4_consistency_checks.sql
INSERT INTO payment (amount, payment_method, payment_date, status, order_id) SELECT t.price_paid, 'paypal', '2026-11-06 18:00:00', 'accepted', t.order_id FROM v_order_totals t JOIN orders o ON o.order_id = t.order_id WHERE o.date_placed = '2026-11-06 18:00:00';
-- Without a payment, Q4 check 2 would count these 2 orders, because a payment row always comes after its order
-- Expected: every Q4 check still gives 0, including check 9 (sold-out listings are marked sold)

----------------------------------------------------------------------------


--   TRIGGER 2 TESTS ---------------------------------------------------------
-- Auction 837 Adidas Running Watch: active, ends 2026-11-08 17:42:43, start 12.49, 4 bids, highest 19, seller 100 (also a buyer)
-- Auction 862 H&M Slim Chinos: active, no bids yet, start 54.99


-- Before: current state of both auctions
SELECT * FROM v_auction_summary WHERE listing_id IN (837, 862);

-- 2.1 PASS: buyer 42 bids 21 as bid number 5
INSERT INTO bid (bid_number, amount, bid_time, listing_id, buyer_id) VALUES (5, 21, '2026-11-06 18:00:00', 837, 42);
SELECT * FROM v_auction_summary WHERE listing_id = 837;
-- Expected: high bid 19 -> 21, bid_count 4 -> 5

-- 2.2 FAIL (edge case): first bid on 862 is below the start price of 54.99
INSERT INTO bid (bid_number, amount, bid_time, listing_id, buyer_id) VALUES (1, 50, '2026-11-06 18:00:00', 862, 42);
-- Expected: ERROR: A bid must be at least the start price

-- 2.3 PASS (edge case): first bid on 862 exactly at the start price
INSERT INTO bid (bid_number, amount, bid_time, listing_id, buyer_id) VALUES (1, 54.99, '2026-11-06 18:00:00', 862, 11);
SELECT * FROM v_auction_summary WHERE listing_id = 862;
-- Expected: high bid NULL -> 54.99, bid_count 0 -> 1

-- 2.4 FAIL (edge case): bid equal to the current high bid of 21 on 837
INSERT INTO bid (bid_number, amount, bid_time, listing_id, buyer_id) VALUES (6, 21, '2026-11-06 18:00:00', 837, 56);
-- Expected: ERROR: A bid must be higher than the current highest bid

-- 2.5 FAIL: the seller (user 100) bids on their own auction
INSERT INTO bid (bid_number, amount, bid_time, listing_id, buyer_id) VALUES (6, 25, '2026-11-06 18:00:00', 837, 100);
-- Expected: ERROR: A seller cannot bid on their own auction

-- 2.6 FAIL (edge case): status is still 'active' but the bid is after end_time
INSERT INTO bid (bid_number, amount, bid_time, listing_id, buyer_id) VALUES (6, 25, '2026-11-09 09:00:00', 837, 56);
-- Expected: ERROR: This auction has already ended

-- 2.7 FAIL: bidding on auction 3, which is already sold
INSERT INTO bid (bid_number, amount, bid_time, listing_id, buyer_id) SELECT bid_count + 1, current_high_bid + 10, '2026-11-06 18:00:00', 3, 42 FROM v_auction_summary WHERE listing_id = 3;
-- Expected: ERROR: This auction is not active

----------------------------------------------------------------------------
