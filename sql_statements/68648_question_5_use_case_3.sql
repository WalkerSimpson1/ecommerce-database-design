--   QUERY 1 -------------------------------------------------------------
-- Auction Outcomes by Number of Bids


SELECT CASE WHEN v.bid_count = 0 THEN '1) 0 bids'
	WHEN v.bid_count <= 4 THEN '2) 1-4 bids'
	WHEN v.bid_count <= 9 THEN '3) 5-9 bids'
	WHEN v.bid_count <= 19 THEN '4) 10-19 bids'
	ELSE '5) 20+ bids' END AS bid_band,
-- CASE groups auctions into bands by how many bids they got. The numbers make ORDER BY sort them correctly
COUNT(*) AS auctions,
ROUND(100.0 * SUM(l.status = 'sold') / COUNT(*), 1) AS pct_sold,
-- l.status = 'sold' is 1 when true and 0 when false, so SUM counts the sold auctions
ROUND(AVG(v.current_high_bid / v.start_price), 2) AS avg_final_multiple
-- How many times the start price the auction finished at. Auctions with no bids give NULL and AVG ignores them

FROM v_auction_summary v
JOIN listing l ON l.listing_id = v.listing_id
-- v_auction_summary is my view that already has bid_count and current_high_bid for each auction

WHERE l.status IN ('sold', 'ended')
-- Only finished auctions, because active ones don't have a result yet and withdrawn ones were stopped by the seller
GROUP BY bid_band
ORDER BY bid_band;
-- More bids means a much higher chance of selling and a higher final price

----------------------------------------------------------------------------


--   QUERY 2 -------------------------------------------------------------
-- Last-Minute Bidding (Sniping) and Final Price


WITH winning_bids AS (
	SELECT (julianday(v.end_time) - julianday(b.bid_time)) * 24 * 60 AS mins_before_end,
	-- julianday difference is in days, so * 24 * 60 turns it into minutes before the auction ended
	v.bid_count, v.current_high_bid / v.start_price AS final_multiple
	FROM v_auction_summary v
	JOIN listing l ON l.listing_id = v.listing_id
	JOIN bid b ON b.listing_id = v.listing_id AND b.amount = v.current_high_bid
	-- Joining on the highest amount finds the winning bid. Bid amounts are UNIQUE per auction, so there is only one
	WHERE l.status = 'sold'
)

SELECT CASE WHEN mins_before_end <= 5 THEN '1) Last 5 minutes'
	WHEN mins_before_end <= 60 THEN '2) Last hour'
	ELSE '3) Earlier' END AS winning_bid_placed,
COUNT(*) AS sold_auctions, ROUND(AVG(bid_count), 1) AS avg_bids, ROUND(AVG(final_multiple), 2) AS avg_final_multiple

FROM winning_bids
GROUP BY winning_bid_placed
ORDER BY winning_bid_placed;
-- Auctions won in the last few minutes finish higher, but there are only a few of them

----------------------------------------------------------------------------


--   QUERY 3 -------------------------------------------------------------
-- Offer Negotiations: How Many Rounds and What Discount Gets Accepted


WITH RECURSIVE chain (offer_id, counter_offer_id, listing_id, round_no, opening_amount, amount, status) AS (
	SELECT offer_id, counter_offer_id, listing_id, 1, amount, amount, status
	FROM offer
	WHERE offer_id NOT IN (SELECT counter_offer_id FROM offer WHERE counter_offer_id IS NOT NULL)
	-- Starting point: offers that aren't a counter to another offer, so the first offer in each negotiation
	-- IS NOT NULL is needed because NOT IN returns nothing if the list contains a NULL
	
	UNION ALL
	
	SELECT o.offer_id, o.counter_offer_id, o.listing_id, c.round_no + 1, c.opening_amount, o.amount, o.status
	FROM chain c
	JOIN offer o ON o.offer_id = c.counter_offer_id
	-- Recursive step: follows counter_offer_id to the next offer and adds 1 to the round
	-- opening_amount is carried along so the last row still knows what the first offer was
)

SELECT c.round_no AS rounds, COUNT(*) AS negotiations,
ROUND(100.0 * SUM(c.status = 'accepted') / COUNT(*), 1) AS pct_accepted,
ROUND(AVG(100.0 * (1 - c.opening_amount / bn.price)), 1) AS avg_opening_discount_pct,
ROUND(AVG(CASE WHEN c.status = 'accepted' THEN 100.0 * (1 - c.amount / bn.price) END), 1) AS avg_accepted_discount_pct
-- Discount is how far below the buy now price the offer was. CASE without ELSE gives NULL, so only accepted offers are averaged

FROM chain c
JOIN buy_now bn ON bn.listing_id = c.listing_id
WHERE c.counter_offer_id IS NULL
-- The last offer in each negotiation is the one that wasn't countered, so this keeps one row per negotiation
GROUP BY c.round_no
ORDER BY c.round_no;
-- Negotiations that go back and forth more often end in a deal

----------------------------------------------------------------------------
