--   QUERY 1 -------------------------------------------------------------
-- Order History for Buyer X (In this case Buyer 11)


WITH latest_payment AS (
	SELECT order_id, status, payment_method,
	COUNT(*) OVER (PARTITION BY order_id) AS attempts,
	-- PARTITION BY order_id restarts the count for each order
	ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY payment_date DESC, payment_id DESC) AS rn
	-- Using ROW_NUMBER and not RANK because RANK gives ties the same number, which could return two rows ranked 1
	-- ORDER BY payment_date DESC numbers the newest payment attempt 1
	-- payment_id DESC breaks ties if two attempts share a timestamp
	FROM payment
	
	-- Why a CTE? - WHERE runs before window functions, so I can't write something like where row_number = 1 directly
)

SELECT o.order_id, date(o.date_placed) AS date_placed, l.title, s.store_name, t.price_paid, lp.attempts AS payment_attempts, lp.status AS payment_status, lp.payment_method, o.shipping_status, f.rating
-- Each row chosen is for a question a buyer would wonder about their order: What, when, who from, what I paid, did the payment go through, where it is, did I review it.

FROM orders o
-- FROM Table is orders because it is intuitive to have each output row as one order
JOIN listing l ON l.listing_id = o.listing_id
JOIN seller s ON s.user_id = l.seller_id
JOIN v_order_totals t ON t.order_id = o.order_id
JOIN latest_payment lp ON lp.order_id = o.order_id AND lp.rn = 1
LEFT JOIN feedback f ON f.order_id = o.order_id
-- Plain joins used / inner join when a match is guaranteed
-- Left join is for when it is not (feedback)

WHERE o.buyer_id = 11
-- buyer_id would be the users id, chose 11 because their 9 orders include a retried payment and an unpaid order
ORDER BY o.date_placed DESC;
-- newest orders are put first like most e-commerce websites.

----------------------------------------------------------------------------


--   QUERY 2 -------------------------------------------------------------
-- RFM Segmentation of Paying Buyers (Recency, Frequency, Monetary)


WITH rfm AS (
	SELECT o.buyer_id,
	ROUND(julianday((SELECT MAX(date_placed) FROM orders)) - julianday(MAX(o.date_placed))) AS recency_days,
	-- julianday turns a date into a day number, so subtracting gives the days since the buyer's last order
	-- The reference date is the latest order in the database, not date('now'), so the results don't change depending on when it is run
	COUNT(*) AS frequency,
	ROUND(SUM(t.price_paid), 2) AS monetary
	-- price_paid comes from my v_order_totals view, so the price formula isn't repeated
	FROM orders o
	JOIN v_order_totals t ON t.order_id = o.order_id
	WHERE EXISTS (SELECT 1 FROM payment p WHERE p.order_id = o.order_id AND p.status = 'accepted')
	-- Only orders with an accepted payment count, so declined-only and refunded orders are left out
	-- EXISTS and not a join on payment, because a join would duplicate orders that have several payment rows
	GROUP BY o.buyer_id
	-- One row per buyer with their three RFM measures
),

scored AS (
	SELECT *,
	NTILE(3) OVER (ORDER BY recency_days DESC) AS r_score,
	NTILE(3) OVER (ORDER BY frequency, monetary) AS f_score,
	NTILE(3) OVER (ORDER BY monetary) AS m_score
	-- NTILE(3) splits buyers into thirds on each measure, 3 is the best third
	-- recency is ordered DESC because fewer days since the last order is better
	-- monetary breaks ties in frequency, since lots of buyers have the same number of orders
	FROM rfm
)

SELECT CASE WHEN r_score = 3 AND f_score = 3 THEN '1 Champion'
	WHEN f_score = 3 THEN '2 Loyal, lapsing'
	WHEN r_score = 3 THEN '3 Recent'
	WHEN m_score = 3 THEN '4 Big spender, lapsing'
	ELSE '5 At risk' END AS segment,
-- CASE checks in order, so each buyer gets the first segment they match
-- Numbers in front of the names make ORDER BY sort the segments from best to worst
COUNT(*) AS buyers, ROUND(AVG(recency_days)) AS avg_days_since_last_order, ROUND(AVG(frequency), 1) AS avg_orders, ROUND(SUM(monetary), 2) AS total_spend,
ROUND(100.0 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 1) AS pct_of_spend
-- SUM(SUM(monetary)) OVER () is the total spend across all segments, so each segment's share can be shown
-- 100.0 instead of 100 so SQLite doesn't do integer division

FROM scored
GROUP BY segment
ORDER BY segment;
-- Champions are about 10% of buyers but almost half of all spend

----------------------------------------------------------------------------
