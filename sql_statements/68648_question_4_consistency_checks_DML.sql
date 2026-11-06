PRAGMA foreign_key_check;
-- The foreign_key_check function scans every foreign key in every table and lists any row whose FK value points to a non-existent row.
-- No rows means it passes
-- I got this from google ai, but more info can be found here: https://www.sqlite.org/pragma.html#pragma_foreign_key_check


SELECT '1. Is each listing exactly one type?' AS check_name, COUNT(*) AS violations
FROM listing l
WHERE (l.listing_id IN (SELECT listing_id FROM auction) AND l.listing_id IN (SELECT listing_id FROM buy_now))
   OR (l.listing_id NOT IN (SELECT listing_id FROM auction) AND l.listing_id NOT IN (SELECT listing_id FROM buy_now))
UNION
-- First bracket catches listings in both tables
-- Second bracket catches listings in neither

SELECT '2. Does every order have at least one payment?', COUNT(*)
FROM orders o
WHERE NOT EXISTS (SELECT * FROM payment p WHERE p.order_id = o.order_id)
UNION
-- For each order o inner query looks for payments with that order's ID
-- NOT EXISTS is true when the inner query finds nothing


SELECT '3. Does every accepted payment charge exactly the order total?', COUNT(*)
FROM payment p JOIN v_order_totals t ON t.order_id = p.order_id
WHERE p.status = 'accepted' AND p.amount <> t.price_paid
UNION
-- Here I join each payment on its order's total from the view
-- Then I keep only the successful charges
-- Then I count the mismatches with <>

SELECT '4. Is each bid higher than the one before?', COUNT(*)
FROM bid b1 JOIN bid b2 ON b2.listing_id = b1.listing_id AND b2.bid_number = b1.bid_number + 1
WHERE b2.amount <= b1.amount
UNION
-- Self join the bid table under b1 and b2
-- Pair each bid with the next bid
-- Keep the pairs where the later bid failed to be an increase with <=

SELECT '5. Are there no bids after its auction ended?', COUNT(*)
FROM bid b JOIN auction a ON a.listing_id = b.listing_id
WHERE datetime(b.bid_time) > datetime(a.end_time)
UNION
-- Here I'm joining each bid on it's auction
-- datetime() converts both text values into the standard datetime forat, so they compare correctly as times
-- > keeps bids later than the end time, which should obviosuly be 0
 
SELECT '6. Nobody bids on their own listing', COUNT(*)
FROM bid b JOIN listing l ON l.listing_id = b.listing_id
WHERE b.buyer_id = l.seller_id
UNION
-- Join each bid to its listing
-- Where b.buyer_id = l.seller_id keeps each row where the bidder is the seller

SELECT '7. Nobody buys their own listing', COUNT(*)
FROM orders o JOIN listing l ON l.listing_id = o.listing_id
WHERE o.buyer_id = l.seller_id
UNION
-- Same mechanics as 6, but using orders

SELECT '8. Does the order price of each auction equal its winning bid?', COUNT(*)
FROM orders o JOIN v_auction_summary s ON s.listing_id = o.listing_id
WHERE o.item_price <> s.current_high_bid
UNION
-- Join orders to the auction summary view
-- Then I count mismatches between the item price (final price) and the highest bid

SELECT '9. Are there any listings with 0 stocks?', COUNT(*)
FROM buy_now b JOIN listing l ON l.listing_id = b.listing_id
WHERE b.quantity_available = 0 AND l.status <> 'sold'
UNION
-- Here I join each buy-now to its parent listing, as stock lives in buy_now and status lives in listing 
-- Then I keep rows where stock is 0 and the status is anything other than 'sold'

SELECT '10. Is there any feedback on a order which wasnt delivered?', COUNT(*)
FROM feedback f JOIN orders o ON o.order_id = f.order_id
WHERE o.shipping_status <> 'delivered' OR f.feedback_date < o.delivery_date
UNION
-- Join each feedback row to it's order
-- Catching feedback where the shipping status isnt delivered or the feedback date is before the delivery date

SELECT '11. Does each counter offer belong to the same listing and buyer?', COUNT(*)
FROM offer o JOIN offer c ON c.offer_id = o.counter_offer_id
WHERE c.buyer_id <> o.buyer_id OR c.listing_id <> o.listing_id
ORDER BY check_name;
-- Self join on offer
-- Using OR to catch mismatched buyers or listing

SELECT category, status, COUNT(*) AS listings
FROM listing
GROUP BY category, status
ORDER BY category, status;
-- This shows the spread