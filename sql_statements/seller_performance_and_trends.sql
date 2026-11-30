--   QUERY 1 -------------------------------------------------------------
-- Top 3 Sellers in Each Category by Revenue


WITH seller_category AS (
	SELECT l.seller_id, l.category, COUNT(*) AS orders, ROUND(SUM(t.price_paid), 2) AS revenue
	FROM orders o
	JOIN listing l ON l.listing_id = o.listing_id
	JOIN v_order_totals t ON t.order_id = o.order_id
	WHERE EXISTS (SELECT 1 FROM payment p WHERE p.order_id = o.order_id AND p.status = 'accepted')
	-- Only paid orders count as revenue, so declined-only and refunded orders are left out
	GROUP BY l.seller_id, l.category
	-- One row per seller per category, since a seller can sell in more than one category
),

ranked AS (
	SELECT sc.*,
	RANK() OVER (PARTITION BY sc.category ORDER BY sc.revenue DESC) AS revenue_rank,
	-- PARTITION BY category restarts the ranking for each category
	-- Using RANK so two sellers with the same revenue share a place
	ROUND(100.0 * sc.revenue / SUM(sc.revenue) OVER (PARTITION BY sc.category), 1) AS pct_of_category
	-- SUM OVER (PARTITION BY category) is the category's total revenue, so this is each seller's share of it
	FROM seller_category sc
	
	-- Why a CTE? - WHERE runs before window functions, so I can't filter on revenue_rank in the same SELECT
)

SELECT r.category, r.revenue_rank, r.seller_id, s.store_name, r.orders, r.revenue, r.pct_of_category, v.stars, v.feedback_count
-- stars and feedback_count come from my v_seller_rating view, to compare revenue with how buyers rate the seller

FROM ranked r
JOIN seller s ON s.user_id = r.seller_id
JOIN v_seller_rating v ON v.seller_id = r.seller_id
-- v_seller_rating has a row for every seller, so a plain join loses no one. Sellers without feedback show NULL stars

WHERE r.revenue_rank <= 3
ORDER BY r.category, r.revenue_rank;
-- Revenue rank doesn't always match stars, which is useful for deciding who to promote

----------------------------------------------------------------------------


--   QUERY 2 -------------------------------------------------------------
-- Monthly Revenue Trend


WITH monthly AS (
	SELECT strftime('%Y-%m', o.date_placed) AS month, COUNT(*) AS orders, ROUND(SUM(t.price_paid), 2) AS revenue
	-- strftime('%Y-%m') cuts each date down to its month, the same way as in Seminar 4
	FROM orders o
	JOIN v_order_totals t ON t.order_id = o.order_id
	WHERE EXISTS (SELECT 1 FROM payment p WHERE p.order_id = o.order_id AND p.status = 'accepted')
	GROUP BY month
	-- One row per month
)

SELECT month, orders, revenue,
ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month)) / LAG(revenue) OVER (ORDER BY month), 1) AS growth_pct,
-- LAG gets the previous month's revenue, so this is the change from last month as a percentage
-- The first month has no previous month, so its growth is NULL
ROUND(AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m,
-- Average of this month and the two before it, which smooths out months with a few very expensive sales
ROUND(SUM(revenue) OVER (ORDER BY month), 2) AS running_total
-- Running total of revenue since the first month

FROM monthly
ORDER BY month;
-- The latest month is only partly over, so its growth looks lower or higher than it really is

----------------------------------------------------------------------------


--   QUERY 3 -------------------------------------------------------------
-- Problem Sellers Compared to the Platform Average


WITH seller_stats AS (
	SELECT l.seller_id, COUNT(f.feedback_id) AS ratings, ROUND(AVG(f.rating), 2) AS avg_rating,
	ROUND(AVG(julianday(o.dispatch_date) - julianday(date(o.date_placed))), 1) AS avg_dispatch_days
	-- julianday gives the days between placing and dispatching an order. Undispatched orders have NULL and AVG ignores them
	FROM orders o
	JOIN listing l ON l.listing_id = o.listing_id
	LEFT JOIN feedback f ON f.order_id = o.order_id
	-- Left join because not every order has feedback, but it still counts for dispatch time
	GROUP BY l.seller_id
)

SELECT ss.*,
(SELECT ROUND(AVG(rating), 2) FROM feedback) AS platform_avg_rating,
(SELECT ROUND(AVG(julianday(dispatch_date) - julianday(date(date_placed))), 1) FROM orders) AS platform_avg_dispatch_days
-- Scalar subqueries give the platform averages, shown next to each seller for comparison

FROM seller_stats ss
WHERE ss.ratings >= 3
-- At least 3 ratings, so a seller isn't flagged because of a single bad review
	AND (ss.avg_rating < (SELECT AVG(rating) FROM feedback) - 1
	OR ss.avg_dispatch_days > 2 * (SELECT AVG(julianday(dispatch_date) - julianday(date(date_placed))) FROM orders))
	-- Flagged if their rating is more than 1 star below average, or they take more than twice as long as average to dispatch
ORDER BY ss.avg_rating;
-- Worst rated first

----------------------------------------------------------------------------
