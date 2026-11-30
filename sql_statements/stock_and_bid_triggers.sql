PRAGMA foreign_keys = ON;
-- Run this AFTER data.sql. The data already holds final stock and status, so loading it with these triggers in place would be rejected.


--   TRIGGER 1 -------------------------------------------------------------
-- Stock availability and stock update when a buyer places a buy-now order


CREATE TRIGGER trg_order_check_stock
BEFORE INSERT ON orders
FOR EACH ROW
WHEN EXISTS (SELECT 1 FROM buy_now WHERE listing_id = NEW.listing_id)
-- Only buy-now orders are checked, auction orders have no stock
BEGIN
	SELECT CASE
		WHEN (SELECT status FROM listing WHERE listing_id = NEW.listing_id) <> 'active'
		THEN RAISE(ABORT, 'ERROR: This listing is not active (sold, ended or withdrawn)')
		WHEN NEW.quantity > (SELECT quantity_available FROM buy_now WHERE listing_id = NEW.listing_id)
		THEN RAISE(ABORT, 'ERROR: Not enough stock for this order')
		WHEN NEW.buyer_id = (SELECT seller_id FROM listing WHERE listing_id = NEW.listing_id)
		THEN RAISE(ABORT, 'ERROR: A seller cannot buy their own listing')
		-- Buyer and Seller overlap, so the foreign keys alone allow this
	END;
	-- The first rule broken gives its own message
	-- ABORT instead of FAIL: ABORT undoes the whole statement, so a multi-row INSERT can't leave half its orders behind
END;


CREATE TRIGGER trg_order_update_stock
AFTER INSERT ON orders
FOR EACH ROW
WHEN EXISTS (SELECT 1 FROM buy_now WHERE listing_id = NEW.listing_id)
BEGIN
	UPDATE buy_now SET quantity_available = quantity_available - NEW.quantity WHERE listing_id = NEW.listing_id;
	-- AFTER, so stock only changes once the order has been saved

	UPDATE listing SET status = 'sold' WHERE listing_id = NEW.listing_id AND (SELECT quantity_available FROM buy_now WHERE listing_id = NEW.listing_id) = 0;
	-- Selling the last item marks the listing sold (same rule as my Q4 check 9)
END;


CREATE TRIGGER trg_order_lock_quantity
BEFORE UPDATE OF quantity, listing_id ON orders
FOR EACH ROW
BEGIN
	SELECT RAISE(ABORT, 'ERROR: An order''s quantity or listing cannot be changed after it is placed');
END;
-- Editing an order's quantity would leave stock wrong, because the stock update only runs on INSERT

----------------------------------------------------------------------------


--   TRIGGER 2 -------------------------------------------------------------
-- Bid validity: a new bid must fit the current state of its auction


CREATE TRIGGER trg_bid_check
BEFORE INSERT ON bid
FOR EACH ROW
BEGIN
	SELECT CASE
		WHEN (SELECT status FROM listing WHERE listing_id = NEW.listing_id) <> 'active'
		THEN RAISE(ABORT, 'ERROR: This auction is not active')
		WHEN datetime(NEW.bid_time) > (SELECT datetime(end_time) FROM auction WHERE listing_id = NEW.listing_id)
		THEN RAISE(ABORT, 'ERROR: This auction has already ended')
		-- Needed as well as status, because status stays 'active' until someone updates it
		WHEN NEW.buyer_id = (SELECT seller_id FROM listing WHERE listing_id = NEW.listing_id)
		THEN RAISE(ABORT, 'ERROR: A seller cannot bid on their own auction')
		WHEN NEW.amount < (SELECT start_price FROM auction WHERE listing_id = NEW.listing_id)
		THEN RAISE(ABORT, 'ERROR: A bid must be at least the start price')
		WHEN NEW.amount <= (SELECT MAX(amount) FROM bid WHERE listing_id = NEW.listing_id)
		THEN RAISE(ABORT, 'ERROR: A bid must be higher than the current highest bid')
		-- With no bids MAX is NULL, so this is skipped and only the start price applies
	END;
END;
-- Each rule needs another table (listing, auction or earlier bids), which a CHECK constraint can't look at

----------------------------------------------------------------------------
