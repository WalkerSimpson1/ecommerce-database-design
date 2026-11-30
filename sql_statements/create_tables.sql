PRAGMA foreign_keys = ON;
-- The setting resets on every new connection, so I'm running it before everything.
-- I'm not using the Edit Pragmas tab because my DDL commands are being saved as a .sql, which doesnt save editted pragmas

CREATE TABLE users (
    user_id INTEGER NOT NULL,
-- I'm using INTEGER instead of INT so SQlite generates user ids automatically
-- I wanted ids to be all the same digits (so 1 like 000000001 - up to 1 billion users in that example), as it seemed more like how real businesses did it.
-- However, I had trouble with a hard cap and making user_id text instead of int to display the leading 0s.  

    username VARCHAR(50) NOT NULL,
    email VARCHAR(50) NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    street VARCHAR(50) NOT NULL,
    city VARCHAR(50) NOT NULL,
    postcode VARCHAR(50) NOT NULL,
    country VARCHAR(50) NOT NULL,
    join_date DATE NOT NULL DEFAULT (date('now', 'localtime')),
-- Got this from the triggers seminar
	
    CONSTRAINT pk_users PRIMARY KEY (user_id),
    CONSTRAINT uq_users_username UNIQUE (username),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_email CHECK (email LIKE '%_@_%._%'),
-- Got this from combining the CHECK and LIKE functions we covered, though had to go back to the wildcards because in W3.1 it was pretty simple (%Houston%)

    CONSTRAINT ck_users_join_date CHECK (join_date IS date(join_date))
-- This rejects anything that isn't a valid YYYY-MM-DD date
);

CREATE TABLE buyer (
    saved_payment VARCHAR(50),
    user_id INTEGER NOT NULL,
	
    CONSTRAINT pk_buyer PRIMARY KEY (user_id),
    CONSTRAINT fk_buyer_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE,
-- If a user is deleted, their buyer row is automatically deleted as well.

    CONSTRAINT ck_buyer_saved_payment CHECK (saved_payment IS NULL OR saved_payment IN ('card','paypal','apple_pay','google_pay'))
-- IN used with a list restricts it to a set list of values.
-- These were the main payment methods via e-commerce I found.
-- Decided to have saved_payment as the overall method rather than an actual card number because I don't have encryption in this database.
-- So perhaps this can be used to just automate which type of payment popup appears in checkout.

);

CREATE TABLE seller (
    store_name VARCHAR(50),
    return_policy VARCHAR(50) NOT NULL,
    payout_account VARCHAR(50) NOT NULL,
    user_id INTEGER NOT NULL,
	
    CONSTRAINT pk_seller PRIMARY KEY (user_id),
    CONSTRAINT fk_seller_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT uq_seller_store_name UNIQUE (store_name)
-- In class we only have UNIQUE on NOT NULL columns.
-- Here, I didn't want every seller to have to make a store name, so I made the store_name both nullabe and unique

);

CREATE TABLE listing (
    listing_id INTEGER NOT NULL,
    title VARCHAR(50) NOT NULL,
    description VARCHAR(500) NOT NULL,
    item_condition VARCHAR(50) NOT NULL,
    category VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    shipping_rate NUMERIC(10,2) NOT NULL DEFAULT 0,
    start_date DATE NOT NULL DEFAULT (date('now')),
    seller_id INTEGER NOT NULL,
	
    CONSTRAINT pk_listing PRIMARY KEY (listing_id),
    CONSTRAINT fk_listing_seller FOREIGN KEY (seller_id)
        REFERENCES seller (user_id) ON DELETE RESTRICT,
-- Other people rely on listing data, so I made deleting your account impossible if you have any listings (active or inactive).
-- This was a tough methodological choice, more will be outlined in the PDF.

    CONSTRAINT ck_listing_condition CHECK (item_condition IN ('new','used')),
-- Of course there are more conditions then new and used, I expect the person I am designing this for to tailor it to his website (perhaps new, mint, good, used, heavily worn?)

    CONSTRAINT ck_listing_category CHECK (category IN ('Electronics','Fashion','Home & Garden','Collectibles','Sports','Toys','Books')),
-- Similarly, I just made a quick list of retail categories. I expect someone I am designing this for to tailor it as well, the Walmart website has 20 Departments.

    CONSTRAINT ck_listing_status CHECK (status IN ('active','sold','ended','withdrawn')),
    CONSTRAINT ck_listing_shipping CHECK (shipping_rate >= 0),
    CONSTRAINT ck_listing_start_date CHECK (start_date IS date(start_date))
);

CREATE TABLE listing_photos (
    photo_url VARCHAR(500) NOT NULL,
    listing_id INTEGER NOT NULL,
	
    CONSTRAINT pk_listing_photos PRIMARY KEY (listing_id, photo_url),
    CONSTRAINT fk_photos_listing FOREIGN KEY (listing_id)
        REFERENCES listing (listing_id) ON DELETE CASCADE
-- Deleting all of the listing photos if the listing gets deleted, can't perform analytics on photos with class tools.
-- Composite PK also stops the same photo being attached twice.

);

CREATE TABLE auction (
    start_price NUMERIC(10,2) NOT NULL,
    reserve_price NUMERIC(10,2),
    end_time TIMESTAMP NOT NULL,
-- TIMESTAMP is just a label in SQLite	
	
    listing_id INTEGER NOT NULL,
	
    CONSTRAINT pk_auction PRIMARY KEY (listing_id),
    CONSTRAINT fk_auction_listing FOREIGN KEY (listing_id)
        REFERENCES listing (listing_id) ON DELETE CASCADE,
-- Deletes auction if listing is deleted.

    CONSTRAINT ck_auction_start_price CHECK (start_price > 0),
    CONSTRAINT ck_auction_reserve CHECK (reserve_price IS NULL OR reserve_price >= start_price),
-- This check compares two columns in the same row, rather than against a fixed value.
-- 	The reserve price has to be larger than the start price by definition (would be useless if not).
	
    CONSTRAINT ck_auction_end_time CHECK (datetime(end_time) IS NOT NULL)
-- SQLite has no TIMESTAMP type, so end_time is stored as TEXT.
-- datetime(end_time) tries to read it as a date and time, if it can it returns it as YYYY-MM-DD HH:MM:SS.
-- If it cant it returns as null and the IS NOT NULL constraint rejects the row.

);

CREATE TABLE buy_now (
    price NUMERIC(10,2) NOT NULL,
    quantity_available INTEGER NOT NULL DEFAULT 1,
    listing_id INTEGER NOT NULL,
	
    CONSTRAINT pk_buy_now PRIMARY KEY (listing_id),
    CONSTRAINT fk_buy_now_listing FOREIGN KEY (listing_id)
        REFERENCES listing (listing_id) ON DELETE CASCADE,
-- Deletes if listing is deleted.
		
    CONSTRAINT ck_buy_now_price CHECK (price > 0),
    CONSTRAINT ck_buy_now_qty CHECK (quantity_available >= 0 AND typeof(quantity_available) = 'integer')
-- I had to make it so that the quanitity available can only be an integer. 
-- INTEGER is only a label (preference not rule) in SQLite, so I have to enforce via another way.
-- typeof returns 'integer' if the stored value is one, so I'm using that return to enforce.

);

CREATE TABLE allow_offers (
    minimum_offer NUMERIC(10,2),
    auto_accept NUMERIC(10,2),
    listing_id INTEGER NOT NULL,
	
    CONSTRAINT pk_allow_offers PRIMARY KEY (listing_id),
    CONSTRAINT fk_allow_offers_buy_now FOREIGN KEY (listing_id)
        REFERENCES buy_now (listing_id) ON DELETE CASCADE,
-- Deletes offer listing if overall listing is deleted		

    CONSTRAINT ck_allow_offers_min CHECK (minimum_offer IS NULL OR minimum_offer > 0),
    CONSTRAINT ck_allow_offers_auto CHECK (auto_accept IS NULL OR auto_accept  > 0),
    CONSTRAINT ck_allow_offers_range CHECK (minimum_offer IS NULL OR auto_accept IS NULL OR auto_accept >= minimum_offer)
-- Using check with other columns in the same row as I did in the auction table, this time with the auto_accept being above the minimum offer	

);

CREATE TABLE watches (
    date_added DATE NOT NULL DEFAULT (date('now')),
    buyer_id INTEGER NOT NULL,
    listing_id INTEGER NOT NULL,
	
    CONSTRAINT pk_watches PRIMARY KEY (buyer_id, listing_id),
-- Having both as PK blocks duplicate watches.
	
    CONSTRAINT fk_watches_buyer FOREIGN KEY (buyer_id)
        REFERENCES buyer (user_id) ON DELETE CASCADE,
-- Deletes users watchlist if user got deleted.	
		
    CONSTRAINT fk_watches_listing FOREIGN KEY (listing_id)
        REFERENCES listing (listing_id) ON DELETE CASCADE,
-- Deletes watch if listing got deleted.
		
    CONSTRAINT ck_watches_date CHECK (date_added IS date(date_added))
);

CREATE TABLE bid (
    bid_number INTEGER NOT NULL,
-- Partial key

    amount NUMERIC(10,2) NOT NULL,
    bid_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    listing_id INTEGER NOT NULL,
    buyer_id INTEGER NOT NULL,
	
    CONSTRAINT pk_bid PRIMARY KEY (listing_id, bid_number),
-- Full key	
	
    CONSTRAINT fk_bid_auction FOREIGN KEY (listing_id)
        REFERENCES auction (listing_id) ON DELETE CASCADE,
-- CASCADE with the auction - delete owner and weak entities have to go
-- Looking at bid data before auctions are deleted would be interesting though.
		
    CONSTRAINT fk_bid_buyer FOREIGN KEY (buyer_id)
        REFERENCES buyer (user_id) ON DELETE RESTRICT,
-- Cant delete a buyer who has placed bids
-- CASCADE would delete all of a buyers bids, changing the result of auctions after they ended
-- SET NULL would leave bids from nobody, which makes no sense, and either way buyer_id is NOT NULL
-- Same with not being able to delete seller who has listed		
		
    CONSTRAINT uq_bid_amount UNIQUE (listing_id, amount),
-- We haven't done two column UNIQUES in class.
-- This is so that there cant be two bids of the same amount for a auctiomn	
	
    CONSTRAINT ck_bid_number CHECK (bid_number >= 1),
    CONSTRAINT ck_bid_amount CHECK (amount > 0),
    CONSTRAINT ck_bid_time CHECK (datetime(bid_time) IS NOT NULL)
);

CREATE TABLE offer (
    offer_id INTEGER NOT NULL,
    amount NUMERIC(10,2) NOT NULL,
    made_by VARCHAR(50) NOT NULL,
    offer_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
-- Note default pending
    counter_offer_id INTEGER,
    buyer_id INTEGER NOT NULL,
    listing_id INTEGER NOT NULL,
	
    CONSTRAINT pk_offer PRIMARY KEY (offer_id),
    CONSTRAINT fk_offer_buyer FOREIGN KEY (buyer_id)
        REFERENCES buyer (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_offer_listing FOREIGN KEY (listing_id)
        REFERENCES allow_offers (listing_id) ON DELETE CASCADE,
    CONSTRAINT fk_offer_counter FOREIGN KEY (counter_offer_id)
        REFERENCES offer (offer_id) ON DELETE SET NULL,
-- Self referencing FK
-- Taken from W2.3's EMPLOYEE "Super_ssn REFERENCES EMPLOYEE(Ssn) ON DELETE SET NULL".
		
    CONSTRAINT uq_offer_counter UNIQUE (counter_offer_id),
    CONSTRAINT ck_offer_made_by CHECK (made_by IN ('buyer','seller')),
    CONSTRAINT ck_offer_amount CHECK (amount > 0),
    CONSTRAINT ck_offer_status CHECK (status IN ('pending','accepted','declined','countered')),
    CONSTRAINT ck_offer_not_self CHECK (counter_offer_id IS NULL OR counter_offer_id <> offer_id),
-- Checking by two columns of a row, as before.	
-- Making sure counter offer id cant be the same as offer id.
	
    CONSTRAINT ck_offer_countered CHECK ((status = 'countered') = (counter_offer_id IS NOT NULL)),
-- 	Constraining so that status being countered must come with a id to the counter offer.
	
    CONSTRAINT ck_offer_time CHECK (datetime(offer_time) IS NOT NULL)
);

CREATE TABLE orders (
    order_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    --
	
	street VARCHAR(50) NOT NULL,
    city VARCHAR(50) NOT NULL,
    postcode VARCHAR(50) NOT NULL,
    country VARCHAR(50) NOT NULL,
    date_placed TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    shipping_status VARCHAR(50) NOT NULL DEFAULT 'pending',
    dispatch_date DATE,
    delivery_date DATE,
    item_price NUMERIC(10,2) NOT NULL,
    shipping_price NUMERIC(10,2) NOT NULL DEFAULT 0,
	fee_rate NUMERIC(4,3) NOT NULL DEFAULT 0.125,
    
	-- Values are stored in order row itself instead of being looked up from listing or users so that the address and price don't change if the user/seller change them post-order. 
	-- Will talk about this more in PDF.
	-- EBAY Fee was estimated at 10%-15%, so I split the difference at 12.5% (https://linkmybooks.com/blog/what-percentage-does-ebay-take-from-sales-in-2026-full-fee-breakdown)
	
	--
	listing_id INTEGER NOT NULL,
-- One order one listing, no baskets, will go into further detail in the PDF.
    buyer_id INTEGER NOT NULL,
	
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_listing FOREIGN KEY (listing_id)
        REFERENCES listing (listing_id) ON DELETE RESTRICT,
-- Order history cant disappear.
    CONSTRAINT fk_orders_buyer FOREIGN KEY (buyer_id)
        REFERENCES buyer (user_id) ON DELETE RESTRICT,
-- Order history cant disappear.
    CONSTRAINT ck_orders_quantity CHECK (quantity >= 1 AND typeof(quantity) = 'integer'),
-- Same as in buy_now table	
	
    CONSTRAINT ck_orders_item_price CHECK (item_price > 0),
    CONSTRAINT ck_orders_shipping CHECK (shipping_price >= 0),
    CONSTRAINT ck_orders_fee_rate CHECK (fee_rate >= 0 AND fee_rate < 1),
    CONSTRAINT ck_orders_date_placed CHECK (datetime(date_placed) IS NOT NULL),
    CONSTRAINT ck_orders_ship_status CHECK (shipping_status IN('pending','dispatched','delivered')),
	-- I believe EBAY and e-commerce sites actually use the more precise data from courriers (e.g. "Left Regional Hub: BOSTON MASSACHUSSETS", "Label Printed", etc).
	-- However, I'm leaving it as this simple "pending-dispatched-delivered" before my hypothetical client integrates courrier data.
	
    CONSTRAINT ck_orders_ship_dates CHECK ((shipping_status = 'pending' AND dispatch_date IS NULL AND delivery_date IS NULL)
		OR (shipping_status = 'dispatched' AND dispatch_date IS NOT NULL AND delivery_date IS NULL)
		OR (shipping_status = 'delivered' AND dispatch_date IS NOT NULL AND delivery_date IS NOT NULL)),
-- In class we have not yet combined AND/OR across multiple columns
-- I needed to do this because the three delivery status must to be in direct sequence (if not, something went wrong).		
		
    CONSTRAINT ck_orders_dispatch CHECK (dispatch_date IS NULL OR (dispatch_date IS date(dispatch_date) AND dispatch_date >= date(date_placed))),
-- The date(date_placed) at the end cuts the timestamp to date format so dispatch date can be constrained against the date the order was placed.	
	
    CONSTRAINT ck_orders_delivery CHECK (delivery_date IS NULL OR (delivery_date IS date(delivery_date) AND delivery_date >= dispatch_date))
-- Delivery date must be after dispatch date naturally
);

CREATE TABLE payment (
    payment_id INTEGER NOT NULL,
    amount NUMERIC(10,2) NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    card_last_4 CHAR(4),
-- nullable because of multiple payment forms
    payment_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    decline_reason VARCHAR(200),
    order_id INTEGER NOT NULL,
	
    CONSTRAINT pk_payment PRIMARY KEY (payment_id),
    CONSTRAINT fk_payment_order FOREIGN KEY (order_id)
        REFERENCES orders (order_id) ON DELETE RESTRICT,
    CONSTRAINT ck_payment_method CHECK (payment_method IN ('card','paypal','apple_pay','google_pay')),
-- ** Refer to when I created buyer table for why these are the payment methods
    CONSTRAINT ck_payment_status CHECK (status IN ('pending','accepted','declined','refunded')),
    CONSTRAINT ck_payment_amount CHECK (amount > 0),
    CONSTRAINT ck_payment_date CHECK (datetime(payment_date) IS NOT NULL), 
	CONSTRAINT ck_payment_card_iff_card CHECK ((payment_method = 'card') = (card_last_4 IS NOT NULL)),
    CONSTRAINT ck_payment_reason_iff_declined CHECK ((status = 'declined') = (decline_reason IS NOT NULL))
-- Here I use the same true-equals-true technique I used for offer.
-- card payment method has to come with the last 4 being there.
-- a declined status has to have a reason.
	);

CREATE TABLE feedback (
    feedback_id INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    comment VARCHAR(500),
    feedback_date DATE NOT NULL DEFAULT (date('now')),
    order_id INTEGER NOT NULL,
	
    CONSTRAINT pk_feedback PRIMARY KEY (feedback_id),
    CONSTRAINT fk_feedback_order FOREIGN KEY (order_id)
        REFERENCES orders (order_id) ON DELETE RESTRICT,
    CONSTRAINT uq_feedback_order UNIQUE (order_id),
    CONSTRAINT ck_feedback_rating CHECK (rating BETWEEN 1 AND 5 AND typeof(rating) = 'integer'),
    CONSTRAINT ck_feedback_date CHECK (feedback_date IS date(feedback_date))
);

CREATE UNIQUE INDEX uq_payment_one_accepted ON payment (order_id) WHERE status = 'accepted';
-- In the E-R model I made it so that an order can have several payment attempts.
-- I didn't want a auction to be lost simply because someone mistyped a card number, or paypal account info.

-- However, without a rule of 1 acceoted payment, the order could have two attempted payments accepted - charging a buyer twice.
-- My first fix, UNIQUE (order_id) wouldn't work because an order could only ever have one payment, and declined attempts couldnt be kept.
-- So I had to find a way to keep the history of declined or pending payments, while having at most one accepted payment.
-- This stack overflow page helped me with the solution https://stackoverflow.com/questions/34495479/add-constraint-to-make-column-unique-per-group-of-rows


CREATE VIEW v_seller_rating AS
SELECT s.user_id AS seller_id,
       ROUND(AVG(f.rating), 1) AS stars,
       COUNT(f.feedback_id) AS feedback_count
	   
FROM seller s

LEFT OUTER JOIN listing l ON l.seller_id = s.user_id
LEFT OUTER JOIN orders o ON o.listing_id = l.listing_id
LEFT OUTER JOIN feedback f ON f.order_id = o.order_id
GROUP BY s.user_id;
-- This was a derived attribute in my E-R Diagram
-- LEFT OUTER JOIN keeps sellers with no feedback not yet rated (NULL), instead of disappearing them from the view. A plain INNER join would disappear them


CREATE VIEW v_auction_summary AS
SELECT a.listing_id,
       a.start_price,
       a.reserve_price,
       a.end_time,
       MAX(b.amount) AS current_high_bid,
       COUNT(b.bid_number) AS bid_count
	   
FROM auction a

LEFT OUTER JOIN bid b ON b.listing_id = a.listing_id
GROUP BY a.listing_id;
-- This is what sellers would be looking at as an auction is live.
-- Buyers probably wouldnt have access to the listing id, start price, and reserve price.
-- LEFT OUTER JOIN keeps auctions with no bids, just like for the seller_rating view

CREATE VIEW v_order_totals AS
SELECT o.order_id, o.buyer_id, l.seller_id,
       ROUND(o.item_price * o.quantity + o.shipping_price, 2)  AS price_paid,
       ROUND(o.item_price * o.quantity * (1 - o.fee_rate) + o.shipping_price, 2)  AS price_received
	   
FROM orders o
JOIN listing l ON l.listing_id = o.listing_id;
-- This is to calculate the total amount recived by sellers per order

