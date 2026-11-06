#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_data.py
================
Writes ONE file, data.sql, containing INSERT statements for the marketplace
SQLite schema (users, buyer, seller, listing, listing_photos, auction, buy_now,
allow_offers, watches, bid, offer, orders, payment, feedback).

Run:      python generate_data.py
Then:     open the database in DB Browser for SQLite -> Execute SQL -> open data.sql -> run.

This script has NO connection to SQLite (no sqlite3 import) and reads/writes no CSVs.
Because nothing can reject a bad row while generating, every rule from the DDL is
enforced in Python and then re-checked in validate() BEFORE the file is written.

Reproducibility: Faker.seed(42) and random.seed(42) -> the same Faker version gives the same file.
"Today" is fixed (TODAY / NOW below) so the data never depends on the real clock.

Design notes
------------
* IDs are assigned in Python and written explicitly (no database to hand them back).
  Listings, offers, orders, payments and feedback are numbered in chronological order;
  users are numbered by join_date.
* Dependency order in the file: users -> buyer/seller -> listing -> listing_photos/auction/
  buy_now -> allow_offers -> watches/bid -> offer -> (UPDATEs) -> orders -> payment -> feedback.
* Offer chains: every offer is INSERTed as 'pending' with no counter; after all INSERTs,
  one UPDATE per countered offer sets status='countered' and counter_offer_id. This keeps
  every statement valid under ck_offer_countered and fk_offer_counter.
* Dates are YYYY-MM-DD, timestamps YYYY-MM-DD HH:MM:SS (what the CHECKs require).
* join_date is BACK-FILLED: every user's join_date is set strictly before their first
  recorded activity (listing, bid, offer, watch or order).
* Edge cases are planted deliberately (see EDGE_NAMES) and each affected row carries a
  trailing "-- EDGE CASE" comment in data.sql; an index of them is printed at the end.
"""

import datetime as dt
import math
import random
import re
from collections import Counter, defaultdict

from faker import Faker

# =============================================================================
# 0. CONFIGURATION  (volumes, seed, dates) - change here, not in the code below
# =============================================================================
SEED = 42
OUTPUT_FILE = "data.sql"

TODAY = dt.date(2026, 11, 6)                      # fixed "today" (no real clock)
NOW = dt.datetime(2026, 11, 6, 18, 0, 0)          # fixed "now": no event is later than this
WINDOW_START = dt.date(2025, 1, 1)                # data window: 2025-01-01 .. 2026-11-06
FIRST_LISTING_DATE = dt.date(2025, 1, 6)          # leaves room for join_date to be strictly earlier

USER_TYPE_COUNTS = {"buyer": 265, "seller": 100, "both": 100, "neither": 35}          # 500 users
BUYER_PROFILE_COUNTS = {"frequent": 20, "regular": 100, "one_time": 90,
                        "losing_bidder": 45, "watcher_only": 70, "inactive": 40}      # 365 buyers
SELLER_PROFILE_COUNTS = {"power": 10, "regular": 80, "occasional": 90, "new": 15, "problem": 5}  # 200
LISTING_COUNT_RANGE = {"power": (30, 40), "regular": (4, 6), "occasional": (1, 3),
                       "new": (0, 2), "problem": (4, 6)}
# Sold listings per seller profile (shares of the 400 sold: 55 / 33 / 9 / 3 / 0 %).
SOLD_BY_PROFILE = {"power": 220, "regular": 132, "occasional": 36, "problem": 12, "new": 0}

N_LISTINGS, N_ORDERS = 1000, 500
STATUS_COUNTS = {"auction": {"sold": 180, "active": 120, "ended": 120, "withdrawn": 30},
                 "buy_now": {"sold": 220, "active": 180, "ended": 130, "withdrawn": 20}}
CATEGORIES = ["Electronics", "Fashion", "Collectibles", "Home & Garden", "Sports", "Toys", "Books"]
CAT_TYPE_COUNTS = {   # per-category auction / buy-now counts (450 auctions, 550 buy-now, 1000 total)
    "auction": {"Electronics": 100, "Fashion": 30, "Collectibles": 112, "Home & Garden": 72,
                "Sports": 60, "Toys": 38, "Books": 38},
    "buy_now": {"Electronics": 120, "Fashion": 170, "Collectibles": 48, "Home & Garden": 78,
                "Sports": 50, "Toys": 42, "Books": 42}}
CAT_PRICE = {"Electronics": (15, 1200), "Fashion": (5, 300), "Collectibles": (3, 2500),
             "Home & Garden": (8, 600), "Sports": (10, 800), "Toys": (3, 200), "Books": (2, 80)}
CAT_NEW_SHARE = {"Electronics": 0.50, "Fashion": 0.40, "Collectibles": 0.20, "Home & Garden": 0.50,
                 "Sports": 0.40, "Toys": 0.50, "Books": 0.20}
FREE_SHIPPING_SHARE = 0.25

ALLOW_OFFERS_QUOTA = {"sold": 115, "active": 85, "ended": 60, "withdrawn": 15}   # = 275 of 550 buy-nows
N_ACCEPTED_ON_SOLD = 90        # sold single-stock allow_offers listings that sold through an accepted offer
E1, E2 = 45, 55                # extra orders on sold multi-stock / on active partly-sold buy-nows (sum 100)
N_WITHDRAWN_WITH_BIDS = 4
GIFT_SHARE = 0.05
SAME_COUNTRY_TARGET = 0.80
# offer conversations (600 offer rows): accepted / declined / pending, by chain length (rows)
ACCEPTED_LENGTHS = [1] * 55 + [2] * 30 + [3] * 12 + [4] * 3
DECLINED_LENGTHS = [1] * 145 + [2] * 105 + [3] * 8 + [4] * 2
PENDING_LENGTHS = [1] * 30 + [2] * 10
# payments: outcome counts over the 500 orders
N_PENDING_PAY, N_REFUNDED, N_DECLINED_ONLY, N_RETRY = 10, 5, 15, 60     # rest (410) accepted first time

LOCALE_COUNTRY = {"en_GB": "United Kingdom", "en_IE": "Ireland", "fr_FR": "France",
                  "de_DE": "Germany", "en_US": "United States"}
COUNTRY_CODE = {"United Kingdom": "GB", "Ireland": "IE", "France": "FR", "Germany": "DE",
                "United States": "US"}

EDGE_NAMES = {
    1: "reserve not met", 2: "zero-bid auction", 3: "winning bid exactly equals reserve",
    4: "25+ bid war with last-minute snipe", 5: "withdrawn auction with bids",
    6: "sold-out buy-now", 7: "buy-now with 1 unit left",
    8: "buyer->seller->buyer accepted offer chain", 9: "offer below minimum declined",
    10: "offer at/above auto_accept accepted", 11: "2 declines then accepted on a new method",
    12: "declined-only order", 13: "refund", 14: "free shipping (cross-border order)",
    15: "US order", 16: "gift address", 17: "same-day dispatch", 18: "seller with no listings",
    19: "both-user buying from others", 20: "1-star review with no comment",
    21: "Collectibles sale over 2000 GBP"}

# =============================================================================
# 1. SMALL HELPERS
# =============================================================================
def r2(x):                       # money -> 2 dp
    return round(float(x), 2)

def days(n):    return dt.timedelta(days=n)
def hours(n):   return dt.timedelta(hours=n)
def minutes(n): return dt.timedelta(minutes=n)
def seconds(n): return dt.timedelta(seconds=n)

def rand_dt(a, b):
    """Uniform random datetime in [a, b] (whole seconds)."""
    if b <= a:
        return a.replace(microsecond=0)
    return (a + (b - a) * random.random()).replace(microsecond=0)

def rand_date(a, b):
    return a + days(random.randint(0, max((b - a).days, 0)))

def skewed_date(a, b, power=1.4):
    """Random date in [a, b]; power>1 leans late, power<1 leans early."""
    span = (b - a).days
    return a if span <= 0 else a + days(int(span * random.betavariate(power, 1.0)))

def wsample(items, weights, k):
    """Weighted sampling WITHOUT replacement (Efraimidis-Spirakis keys)."""
    keyed = sorted(((random.random() ** (1.0 / w), i) for i, w in enumerate(weights) if w > 0), reverse=True)
    return [items[i] for _, i in keyed[:k]]

def without(items, picked):
    ids = {id(x) for x in picked}
    return [x for x in items if id(x) not in ids]

class Raw(str):
    """A string written to the SQL file verbatim (no quotes) - used for fee_rate 0.125."""

def fmt_date(d):  return d.strftime("%Y-%m-%d")
def fmt_ts(t):    return t.strftime("%Y-%m-%d %H:%M:%S")

def sql_val(v):
    """Python value -> SQL literal. None -> NULL, apostrophes doubled, money to 2 dp."""
    if v is None:
        return "NULL"
    if isinstance(v, Raw):
        return str(v)
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return f"{v:.2f}"
    if isinstance(v, dt.datetime):          # (datetime is a subclass of date, so test it first)
        return "'" + fmt_ts(v) + "'"
    if isinstance(v, dt.date):
        return "'" + fmt_date(v) + "'"
    return "'" + str(v).replace("'", "''") + "'"

EMAIL_RE = re.compile(r"^.+@.+\..+$")        # Python mirror of  CHECK (email LIKE '%_@_%._%')

EDGE_LOG = []                                 # (case no, table, object) - filled by mark()
def mark(case, table, obj):
    """Tag an object so its INSERT row gets a trailing '-- EDGE CASE' comment."""
    tags = obj.setdefault("_edge", {}).setdefault(table, [])
    tag = f"#{case} {EDGE_NAMES[case]}"
    if tag not in tags:
        tags.append(tag)
        EDGE_LOG.append((case, table, obj))

# =============================================================================
# 2. TEXT POOLS (titles, descriptions, comments) - templates, no lorem ipsum
# =============================================================================
POOLS = {
 "Electronics": dict(
    brands=["Sony", "Samsung", "Apple", "Logitech", "Anker", "JBL", "Bose", "Canon", "Dell", "Lenovo", "Garmin", "Philips", "Asus", "HP"],
    items=["Wireless Headphones", "Bluetooth Speaker", "4K Monitor", "Laptop", "Smartwatch", "Digital Camera", "Mechanical Keyboard", "Tablet", "Power Bank", "Soundbar", "Action Camera", "Wi-Fi Router", "E-Reader", "Webcam"],
    details=["Black", "Silver", "White", "64GB", "128GB", "2023 model", "With charger", "Space Grey"],
    new=["Sealed", "Boxed", "Unopened"], used=["Fully working", "Light wear", "No box", "Tested"],
    sent_new=["Brand new and sealed in the original box with full manufacturer warranty.", "Unopened and unused, comes with all original accessories and cables."],
    sent_used=["Fully tested and in good working order, with only light signs of use.", "Factory reset and ready to use, charger included."]),
 "Fashion": dict(
    brands=["Levi's", "Nike", "Adidas", "Barbour", "Zara", "H&M", "Ted Baker", "Superdry", "Clarks", "Fat Face", "Hugo Boss", "Reiss"],
    items=["Men's Denim Jacket", "Women's Wool Coat", "Running Trainers", "Leather Handbag", "Summer Dress", "Zip Hoodie", "Slim Chinos", "Silk Scarf", "Ankle Boots", "Waxed Jacket", "Knit Jumper", "Leather Belt"],
    details=["Size M", "UK 8", "Navy", "Black", "Size 10", "Size L", "Tan", "Grey"],
    new=["New with tags", "Unworn"], used=["Worn once", "Good condition", "Light wear"],
    sent_new=["New with tags and never worn, from a smoke-free home.", "Brand new in its original packaging, bought in the wrong size."],
    sent_used=["Worn a handful of times and washed to the label, no stains or tears.", "Excellent condition with only minor signs of wear."]),
 "Collectibles": dict(
    brands=["Victorian", "Art Deco", "Vintage", "Antique", "Mid-Century", "Rare", "Limited Edition", "Georgian", "1970s"],
    items=["Pocket Watch", "Silver Tea Set", "Porcelain Figurine", "Coin Collection", "Stamp Album", "Vinyl Record Lot", "Brass Telescope", "Fountain Pen", "Enamel Sign", "Pottery Vase", "Banknote Set", "Typewriter", "Film Camera", "Carriage Clock"],
    details=["Complete set", "With certificate", "Boxed", "Original case", "Signed"],
    new=["Mint, unopened", "Sealed"], used=["Age-related wear", "Some patina", "Restored", "Working"],
    sent_new=["Mint and unopened, stored away from direct sunlight.", "Still sealed as issued, a clean example for any collection."],
    sent_used=["Genuine piece in good collectable condition with age-appropriate wear.", "Some patina consistent with its age, nothing that detracts from the item."]),
 "Home & Garden": dict(
    brands=["Dyson", "IKEA", "Bosch", "Le Creuset", "Tefal", "Karcher", "Gardena", "Habitat", "Joseph Joseph", "Russell Hobbs"],
    items=["Cordless Vacuum", "Stand Mixer", "Garden Chair Set", "Pressure Washer", "Cast Iron Casserole", "Floor Lamp", "Bookcase", "Air Fryer", "Rattan Planter", "Bedding Set", "Hedge Trimmer", "Coffee Machine"],
    details=["4-piece", "Cream", "1.5L", "Boxed", "Grey", "Large"],
    new=["Brand new", "Sealed"], used=["Lightly used", "Fully working", "Good condition"],
    sent_new=["Brand new and boxed, never used.", "Unused and still in its original packaging."],
    sent_used=["Used for a short time but works perfectly and has been cleaned.", "In good condition with minor marks from normal use."]),
 "Sports": dict(
    brands=["Adidas", "Wilson", "Decathlon", "Trek", "Speedo", "Yonex", "Babolat", "Salomon", "Head", "Mizuno"],
    items=["Tennis Racket", "Cycling Helmet", "Yoga Mat", "Football Boots", "Dumbbell Set", "Golf Driver", "Running Watch", "Cycling Jersey", "Camping Tent", "Fishing Rod", "Swim Goggles Set", "Cricket Bat"],
    details=["Size M", "Adult", "Black", "Blue", "Pro model", "UK 9"],
    new=["Brand new", "Tags attached"], used=["Used twice", "Good condition", "Light wear"],
    sent_new=["Brand new and unused, still with the tags attached.", "Never used, bought as a gift and surplus to requirements."],
    sent_used=["Used only a couple of times and stored indoors.", "Great condition with only light wear from normal use."]),
 "Toys": dict(
    brands=["LEGO", "Hasbro", "Mattel", "Playmobil", "Fisher-Price", "Ravensburger", "Hornby", "Melissa & Doug", "VTech"],
    items=["Building Set", "Board Game", "Jigsaw 1000pc", "Doll House", "Train Set", "Plush Bear", "RC Car", "Action Figure Set", "Wooden Blocks", "Play Kitchen"],
    details=["Ages 6+", "Complete", "Boxed", "Large set", "Ages 3+"],
    new=["Sealed", "Brand new"], used=["Complete, all pieces", "Played with", "Good condition"],
    sent_new=["Brand new and sealed in the box.", "Unopened, a great gift for a child."],
    sent_used=["Complete with all pieces, checked and cleaned.", "Played with but looked after, no missing parts."]),
 "Books": dict(
    brands=["Penguin", "Oxford", "Collins", "Usborne", "Haynes", "Lonely Planet", "Phaidon", "Dorling Kindersley"],
    items=["Cookbook", "Novel Collection", "Travel Guide", "Car Manual", "World Atlas", "Children's Story Bundle", "Biography", "Textbook", "Gardening Guide", "History Book Set"],
    details=["Set of 5", "Hardback", "Paperback", "First edition", "Illustrated"],
    new=["Unread"], used=["Clean pages", "Light shelf wear"],
    sent_new=["Brand new copy, unread and in perfect condition.", "Unread and unmarked, from a clearance of my shelves."],
    sent_used=["Pages are clean with no highlighting, light wear to the cover.", "Well-read but intact, spine and pages in good order."]),
}
INTROS = ["{brand} {item} ({detail}).", "Selling this {brand} {item}, {detail}.", "Offering a {brand} {item} - {detail}."]
EXTRA_SENT = ["Smoke-free and pet-free home.", "Happy to answer any questions before you buy.",
              "Posted within two working days with tracking.", "Carefully packed for postage.",
              "Postage only, collection is not available."]
OFFER_SENT = ["Open to sensible offers.", "Offers welcome."]

COMMENTS = {
 5: ["Excellent seller, item exactly as described and arrived quickly. Thank you!", "Perfect. Would happily buy from again.", "Fast dispatch and very well packaged. Highly recommend.", "Couldn't be happier with this, great communication throughout."],
 4: ["Good item, took a little longer to arrive than I'd hoped.", "Happy with the purchase, packaging could have been better.", "As described, would buy again.", "Good value and the seller answered my questions promptly."],
 3: ["Item was okay but not quite as described.", "Average. Arrived late but the item itself was fine.", "Does the job, though the photos made it look better than it is."],
 2: ["Arrived late and the condition was worse than the photos suggested.", "Poor communication from the seller and slow to dispatch.", "Not as described, I wouldn't buy from this seller again."],
 1: ["Never matched the description, very disappointed.", "The item was faulty and the seller wasn't helpful.", "Had to send this back, would not recommend."]}

RETURN_POLICIES = ["No returns", "14-day returns", "30-day returns", "30-day free returns", "60-day returns"]
RETURN_WEIGHTS = {"power": [5, 15, 35, 35, 10], "regular": [15, 25, 30, 20, 10],
                  "occasional": [30, 25, 25, 12, 8], "new": [30, 25, 25, 12, 8], "problem": [70, 15, 10, 3, 2]}

fakers = {}     # one Faker per locale (a user's whole address comes from ONE locale)

# =============================================================================
# 3. USERS, BUYER PROFILES, SELLER PROFILES
# =============================================================================
def stratified_locales(n):
    """n users -> locale list: 80% en_GB, 10% en_US, 10% EU (IE/FR/DE evenly)."""
    n_uk, n_us = round(0.80 * n), round(0.10 * n)
    eu = ["en_IE", "fr_FR", "de_DE"]
    random.shuffle(eu)
    locs = ["en_GB"] * n_uk + ["en_US"] * n_us + [eu[i % 3] for i in range(n - n_uk - n_us)]
    random.shuffle(locs)
    return locs

def make_address(loc):
    f = fakers[loc]
    street = f.street_address().replace("\n", ", ")
    for _ in range(20):                         # keep within VARCHAR(50) and avoid "0 High Street"
        if len(street) <= 50 and not street.startswith("0 "):
            break
        street = f.street_address().replace("\n", ", ")
    return {"street": street[:50], "city": f.city()[:50], "postcode": f.postcode()[:50],
            "country": LOCALE_COUNTRY[loc]}

def make_username(f, used):
    """Faker user_name + 2-4 digits, ASCII only, unique."""
    for _ in range(200):
        base = re.sub(r"[^a-z0-9._]", "", f.user_name().lower())[:40] or "user"
        name = f"{base}{random.randint(10, 9999)}"
        if name not in used:
            used.add(name)
            return name
    raise RuntimeError("could not build a unique username")

def make_email(f, used):
    """Faker free_email, unique, <=50 chars and matching the DDL's email CHECK."""
    for _ in range(200):
        e = re.sub(r"[^a-z0-9._@-]", "", f.free_email().lower())
        if len(e) <= 50 and EMAIL_RE.match(e) and e not in used:
            used.add(e)
            return e
    raise RuntimeError("could not build a unique email")

def build_users():
    """500 users: shuffled over ids, country stratified within each user type."""
    types = [t for t, n in USER_TYPE_COUNTS.items() for _ in range(n)]
    random.shuffle(types)
    locale_of = {}
    for t in USER_TYPE_COUNTS:
        idx = [i for i, x in enumerate(types) if x == t]
        for i, loc in zip(idx, stratified_locales(len(idx))):
            locale_of[i] = loc
    users, names, emails = [], set(), set()
    for i, t in enumerate(types):
        loc = locale_of[i]
        f = fakers[loc]
        u = {"uid": i + 1, "type": t, "locale": loc, "first_name": f.first_name()[:50],
             "last_name": f.last_name()[:50], "join_date": None, "buyer": None, "seller": None}
        u.update(make_address(loc))
        u["username"] = make_username(f, names)
        u["email"] = make_email(f, emails)
        users.append(u)
    return users

def assign_buyer_profiles(users):
    """Profiles, order quotas (exactly 500 orders), saved_payment (20% NULL)."""
    buyers = [u for u in users if u["type"] in ("buyer", "both")]
    profs = [p for p, n in BUYER_PROFILE_COUNTS.items() for _ in range(n)]
    random.shuffle(profs)
    for u, p in zip(buyers, profs):
        u["buyer_profile"], u["order_quota"] = p, 0
    group = lambda p: [u for u in buyers if u["buyer_profile"] == p]
    for u in group("one_time"):
        u["order_quota"] = 1
    reg = group("regular")                       # half 2 orders, half 3 orders
    for j, u in enumerate(reg):
        u["order_quota"] = 2 if j < len(reg) // 2 else 3
    freq = group("frequent")                     # 6-10 each, total fixed so orders sum to 500
    target = N_ORDERS - len(group("one_time")) - sum(u["order_quota"] for u in reg)
    q = [random.randint(6, 10) for _ in freq]
    while sum(q) != target:
        i = random.randrange(len(q))
        if sum(q) < target and q[i] < 10:
            q[i] += 1
        elif sum(q) > target and q[i] > 6:
            q[i] -= 1
    for u, n in zip(freq, q):
        u["order_quota"] = n
    n_null = round(0.20 * len(buyers))                           # ~20% of buyers have no saved method
    n_keep = len(buyers) - n_null
    saved = [m for m, w in zip(PAYMENT_METHODS, PAYMENT_WEIGHTS) for _ in range(round(n_keep * w / 100))]
    while len(saved) < n_keep:
        saved.append(PAYMENT_METHODS[0])
    saved = saved[:n_keep] + [None] * n_null
    random.shuffle(saved)
    for u, sv in zip(buyers, saved):
        u["card_last4"], u["card_alt"] = "%04d" % random.randint(0, 9999), "%04d" % random.randint(0, 9999)
        u["buyer"] = {"saved_payment": sv}
    return buyers

def assign_seller_profiles(users):
    """Profiles, store names (unique, nullable), return policy, masked payout account."""
    sellers = [u for u in users if u["type"] in ("seller", "both")]
    profs = [p for p, n in SELLER_PROFILE_COUNTS.items() for _ in range(n)]
    random.shuffle(profs)
    store_share = {"power": 1.0, "regular": 0.5, "occasional": 0.0, "new": 0.2, "problem": 0.4}
    taken = set()
    for u, p in zip(sellers, profs):
        u["seller_profile"] = p
        name = None
        if random.random() < store_share[p]:
            for _ in range(100):
                cand = fakers[u["locale"]].company()[:50].strip()
                if cand not in taken:
                    taken.add(cand)
                    name = cand
                    break
        u["seller"] = {"store_name": name,
                       "return_policy": random.choices(RETURN_POLICIES, RETURN_WEIGHTS[p])[0],
                       "payout_account": f"{COUNTRY_CODE[u['country']]}** **** {random.randint(0, 9999):04d}"}
    return sellers

# =============================================================================
# 4. LISTINGS
# =============================================================================
PAYMENT_METHODS = ["card", "paypal", "apple_pay", "google_pay"]
PAYMENT_WEIGHTS = [50, 30, 12, 8]

def offer_round(x, P):
    step = 0.5 if P < 200 else 5.0
    return r2(max(step, round(x / step) * step))

def draw_price(cat):
    """Log-uniform price leaning low, 'charm' rounded, clamped to the category range."""
    lo, hi = CAT_PRICE[cat]
    x = lo * (hi / lo) ** (random.random() ** 1.6)
    if x < 20:      p = round(x * 2) / 2
    elif x < 100:   p = float(round(x))
    elif x < 1000:  p = float(round(x / 5) * 5)
    else:           p = float(round(x / 10) * 10)
    if p >= 10 and random.random() < 0.5:
        p -= 0.01
    return r2(min(max(p, lo), hi))

def plan_listing_counts(sellers):
    """Listings per seller within profile ranges, nudged so the total is exactly 1000."""
    count = {s["uid"]: random.randint(*LISTING_COUNT_RANGE[s["seller_profile"]]) for s in sellers}
    zero = next(s for s in sellers if s["seller_profile"] == "new")
    count[zero["uid"]] = 0                       # EDGE 18: a seller with no listings
    flex = [s for s in sellers if s["seller_profile"] != "new"]
    total = sum(count.values())
    while total != N_LISTINGS:
        s = random.choice(flex)
        lo, hi = LISTING_COUNT_RANGE[s["seller_profile"]]
        if total < N_LISTINGS and count[s["uid"]] < hi:
            count[s["uid"]] += 1; total += 1
        elif total > N_LISTINGS and count[s["uid"]] > lo:
            count[s["uid"]] -= 1; total -= 1
    return count, zero

def plan_sold_counts(sellers, count):
    """How many of each seller's listings are 'sold' (busier sellers sell more; New sell nothing)."""
    sold = {s["uid"]: 0 for s in sellers}
    for prof, quota in SOLD_BY_PROFILE.items():
        group = [s for s in sellers if s["seller_profile"] == prof and count[s["uid"]] > 0]
        if not quota:
            continue
        if prof == "problem":                    # each Problem seller needs >=2 sales so a rating exists
            for s in group:
                sold[s["uid"]] = 2
            quota -= 2 * len(group)
        w = {s["uid"]: count[s["uid"]] * random.uniform(0.4, 1.6) for s in group}
        while quota > 0:
            avail = [s for s in group if sold[s["uid"]] < count[s["uid"]]]
            pick = random.choices(avail, weights=[w[s["uid"]] for s in avail])[0]
            sold[pick["uid"]] += 1
            quota -= 1
    return sold

def assign_start(L):
    """start_dt/start_date (+ end_dt for auctions) consistent with status (see header notes)."""
    prof = L["seller"]["seller_profile"]
    is_auc = L["type"] == "auction"
    d = L.get("duration", 0)
    earliest = TODAY - days(120) if prof == "new" else FIRST_LISTING_DATE
    if L["status"] == "active":                  # active listings start in the last 30 days
        sd = TODAY - days(random.randint(0, d - 1 if is_auc else 30))   # active auction: end is still in the future
    else:
        latest = TODAY - days(d + 1) if is_auc else TODAY - days(3 if L["status"] == "sold" else 7)
        if prof == "problem" and L["status"] == "sold":
            latest = min(latest, dt.date(2026, 6, 30))                  # old enough to be delivered + rated
        sd = skewed_date(earliest, latest)
    hour = random.randint(8, 14 if sd == TODAY else 19)
    L["start_dt"] = dt.datetime.combine(sd, dt.time(hour, random.randint(0, 59), random.randint(0, 59)))
    L["start_date"] = sd
    if is_auc:
        L["end_dt"] = L["start_dt"] + days(d)

def trim_title(t, n=50):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0]

def make_text(L):
    """Title = brand + item + detail (<=50 chars); description = 1-3 realistic sentences."""
    p = POOLS[L["category"]]
    cond = L["item_condition"]
    brand, item = random.choice(p["brands"]), random.choice(p["items"])
    detail = random.choice(p["details"] + p[cond])
    sents = [random.choice(INTROS).format(brand=brand, item=item, detail=detail)]
    n = random.choices([1, 2, 3], [20, 45, 35])[0]
    if n >= 2:
        sents.append(random.choice(p["sent_" + cond]))
    if n == 3:
        sents.append(random.choice(OFFER_SENT) if L["allow_offers"] else random.choice(EXTRA_SENT))
    return trim_title(f"{brand} {item} {detail}"), " ".join(sents)[:500]

def select_allow_offers(buy_nows):
    """Pick the 275 allow_offers buy-nows. Fashion is favoured; sold ones must be single-stock."""
    for status, quota in ALLOW_OFFERS_QUOTA.items():
        pool = [L for L in buy_nows if L["status"] == status]
        if status == "sold":
            pool = [L for L in pool if L["stock0"] == 1]
        wt = lambda L: 6.0 if L["category"] == "Fashion" else 1.0
        forced = []
        if status == "active":                   # 10 must be able to take an accepted offer on stock >=2
            elig = [L for L in pool if L["stock0"] >= 2 and L["start_date"] <= TODAY - days(1)]
            forced = wsample(elig, [wt(L) for L in elig], 10)
        rest = without(pool, forced)
        picks = forced + wsample(rest, [wt(L) for L in rest], quota - len(forced))
        for L in picks:
            P = L["price"]
            mn, au = offer_round(P * random.uniform(0.55, 0.65), P), offer_round(P * random.uniform(0.86, 0.94), P)
            null_mn, null_au = random.random() < 0.15, random.random() < 0.15
            if null_mn and null_au and random.random() < 0.8:    # both NULL only rarely
                null_mn, null_au = random.choice([(True, False), (False, True)])
            L["allow_offers"] = {"minimum_offer": None if null_mn else mn,
                                 "auto_accept": None if null_au else max(au, mn)}

def build_listings(sellers):
    count, zero_seller = plan_listing_counts(sellers)
    sold = plan_sold_counts(sellers, count)
    L_all = [{"seller": s, "sold": j < sold[s["uid"]]} for s in sellers for j in range(count[s["uid"]])]
    assert len(L_all) == N_LISTINGS
    sold_l = [L for L in L_all if L["sold"]]
    rest_l = [L for L in L_all if not L["sold"]]
    random.shuffle(sold_l); random.shuffle(rest_l)
    # type + status: fixed totals (180/220 sold, etc.), shuffled over seller slots
    sold_types = ["auction"] * STATUS_COUNTS["auction"]["sold"] + ["buy_now"] * STATUS_COUNTS["buy_now"]["sold"]
    random.shuffle(sold_types)
    assert len(sold_types) == len(sold_l)
    for L, t in zip(sold_l, sold_types):
        L["type"], L["status"] = t, "sold"
    rest = [(t, st) for t in ("auction", "buy_now") for st, n in STATUS_COUNTS[t].items() if st != "sold" for _ in range(n)]
    random.shuffle(rest)
    assert len(rest) == len(rest_l)
    for L, (t, st) in zip(rest_l, rest):
        L["type"], L["status"] = t, st
    # categories: fixed per-type totals
    for t in ("auction", "buy_now"):
        grp = [L for L in L_all if L["type"] == t]
        cats = [c for c in CATEGORIES for _ in range(CAT_TYPE_COUNTS[t][c])]
        random.shuffle(cats)
        for L, c in zip(grp, cats):
            L["category"] = c
    free_idx = set(random.sample(range(len(L_all)), round(FREE_SHIPPING_SHARE * len(L_all))))
    for i, L in enumerate(L_all):
        cat = L["category"]
        L["item_condition"] = "new" if random.random() < CAT_NEW_SHARE[cat] else "used"
        L["price"] = draw_price(cat)             # buy-now price, or auction start_price
        L["shipping_rate"] = 0.0 if i in free_idx else random.choice([2.5 + 0.5 * k for k in range(26)])
        L["allow_offers"] = None
        L["_photos"] = random.choices([1, 2, 3, 4, 5, 6], [8, 15, 28, 28, 13, 8])[0]
        if L["type"] == "auction":
            L["duration"] = random.choices([3, 5, 7, 10], [15, 25, 40, 20])[0]
        else:                                    # stock: 1 for used, 1-10 for new
            L["stock0"] = 1 if L["item_condition"] == "used" else random.choices(range(1, 11), [30, 18, 14, 10, 8, 6, 5, 4, 3, 2])[0]
        assign_start(L)
    # chronological listing ids
    L_all.sort(key=lambda L: L["start_dt"])
    for i, L in enumerate(L_all, 1):
        L["listing_id"] = i
    buy_nows = [L for L in L_all if L["type"] == "buy_now"]
    # EDGE 21: a used Collectibles buy-now, single unit, sold for over 2000 GBP
    cands = [L for L in buy_nows if L["category"] == "Collectibles" and L["status"] == "sold" and L["stock0"] == 1]
    big = random.choice(cands)
    big["item_condition"], big["price"] = "used", float(random.randrange(2050, 2460, 10))
    select_allow_offers(buy_nows)
    for L in L_all:
        L["title"], L["description"] = make_text(L)
    mark(18, "seller", zero_seller)
    return L_all

# =============================================================================
# 5. ORDER SLOTS  (which listings produce orders, and for whom)
# =============================================================================
def partition(total, k):
    """Split `total` units into k positive parts."""
    if k == 1:
        return [total]
    cuts = sorted(random.sample(range(1, total), k - 1))
    return [b - a for a, b in zip([0] + cuts, cuts + [total])]

def plan_order_slots(listings):
    """One slot per order: 180 auction wins + 220 sold buy-nows + 100 extras = 500."""
    slots = []
    def slot(L, source, qty):
        s = {"listing": L, "source": source, "qty": qty, "recent": False}
        slots.append(s)
        return s
    for L in listings:
        if L["type"] == "auction" and L["status"] == "sold":
            slot(L, "auction", 1)
    sold_bn = [L for L in listings if L["type"] == "buy_now" and L["status"] == "sold"]
    offer_sold = {id(L) for L in random.sample([L for L in sold_bn if L["allow_offers"]], N_ACCEPTED_ON_SOLD)}
    # sold multi-stock buy-nows: extra orders (units must add up to the stock => sold out)
    sm = [L for L in sold_bn if L["stock0"] >= 2]
    k = {L["listing_id"]: 1 for L in sold_bn}
    so = random.choice([L for L in sm if 3 <= L["stock0"] <= 5])
    k[so["listing_id"]] = 3                      # EDGE 6: sold-out buy-now (3 orders, units sum to stock)
    need = E1 - 2
    while need > 0:
        opts = [L for L in sm if k[L["listing_id"]] < min(3, L["stock0"])]
        k[random.choice(opts)["listing_id"]] += 1
        need -= 1
    for L in sold_bn:
        if id(L) in offer_sold:
            slot(L, "offer", 1)
        else:
            for q in partition(L["stock0"], k[L["listing_id"]]):
                slot(L, "direct", q)
    # active buy-nows that have sold some stock but stay active
    ae = [L for L in listings if L["type"] == "buy_now" and L["status"] == "active"
          and L["stock0"] >= 2 and L["start_date"] <= TODAY - days(1)
          and L["seller"]["seller_profile"] != "new"]               # New sellers have no sales at all
    plan = {}
    for L in random.sample([L for L in ae if L["allow_offers"]], 10):
        plan[L["listing_id"]] = [("offer", 1)]
    # EDGE 7: an active buy-now whose orders leave exactly 1 unit (stock 3-4 -> 2-3 single-unit orders)
    ul = random.choice([L for L in ae if L["stock0"] in (3, 4) and L["listing_id"] not in plan])
    plan[ul["listing_id"]] = [("direct", 1)] * (ul["stock0"] - 1)
    for L in random.sample([L for L in ae if L["listing_id"] not in plan], 19):
        plan[L["listing_id"]] = [("direct", 1)]
    byid = {L["listing_id"]: L for L in ae}
    total, guard = sum(len(v) for v in plan.values()), 0
    while total < E2 and guard < 10000:
        guard += 1
        lid = random.choice(list(plan.keys()))
        if lid == ul["listing_id"]:
            continue
        if sum(q for _, q in plan[lid]) + 1 <= byid[lid]["stock0"] - 1:
            plan[lid].append(("direct", 1))
            total += 1
    assert total == E2, "not enough active multi-stock capacity for the extra orders"
    for lid, orders in plan.items():
        L = byid[lid]
        used = sum(q for _, q in orders)
        for src, q in orders:
            if lid != ul["listing_id"] and src == "direct" and used + 1 <= L["stock0"] - 1 and random.random() < 0.15:
                q, used = 2, used + 1            # some orders buy 2 units
            slot(L, src, q)
    direct_active = [s for s in slots if s["source"] == "direct" and s["listing"]["status"] == "active"]
    for s in random.sample(direct_active, N_PENDING_PAY):
        s["recent"] = True                       # these become the 'pending payment' orders (under 2 days old)
    used_units = defaultdict(int)                # remaining stock = starting stock - units ordered
    for s in slots:
        used_units[s["listing"]["listing_id"]] += s["qty"]
    for L in listings:
        if L["type"] == "buy_now":
            L["remaining"] = L["stock0"] - used_units[L["listing_id"]]
    assert len(slots) == N_ORDERS, len(slots)
    return slots

def assign_buyers(slots, buyers):
    """Match buyer 'tokens' (each buyer repeated by their order quota) to order slots.
    Rules: a buyer never buys their own listing; ~80% of orders are same-country."""
    tokens = [b for b in buyers for _ in range(b["order_quota"])]
    assert len(tokens) == len(slots)
    random.shuffle(tokens)
    n = len(slots)
    seller_of = [s["listing"]["seller"] for s in slots]
    asg = [None] * n
    pool = tokens[:]
    order = list(range(n)); random.shuffle(order)
    for i in order:
        for _ in range(80):
            j = random.randrange(len(pool))
            if pool[j] is not seller_of[i]:
                break
        else:
            j = next((x for x, b in enumerate(pool) if b is not seller_of[i]), 0)
        asg[i] = pool[j]; pool[j] = pool[-1]; pool.pop()
    same = lambda i, b: 1 if b["country"] == seller_of[i]["country"] else 0
    # repair any self-purchase left by the greedy pass, then swap buyers until ~80% are same-country
    for _ in range(200000):
        bad = [i for i in range(n) if asg[i] is seller_of[i]]
        if not bad:
            break
        i, j = bad[0], random.randrange(n)
        if asg[j] is not seller_of[i] and asg[i] is not seller_of[j]:
            asg[i], asg[j] = asg[j], asg[i]
    cur, target = sum(same(i, asg[i]) for i in range(n)), round(SAME_COUNTRY_TARGET * n)
    for _ in range(600000):
        if cur >= target:
            break
        i, j = random.randrange(n), random.randrange(n)
        bi, bj = asg[i], asg[j]
        if bi is bj or bj is seller_of[i] or bi is seller_of[j]:
            continue
        delta = same(i, bj) + same(j, bi) - same(i, bi) - same(j, bj)
        if delta > 0:
            asg[i], asg[j] = bj, bi
            cur += delta
    for s, b in zip(slots, asg):
        s["buyer"] = b

# =============================================================================
# 6. AUCTIONS AND BIDS
# =============================================================================
def inc_band(price):
    """(min, max, step) bid increment for the current price band."""
    if price < 10:    return (0.5, 0.5, 0.5)
    if price < 100:   return (1, 5, 1)
    if price < 1000:  return (5, 25, 5)
    return (25, 50, 25)

def round_step(x, step):   return round(round(x / step) * step, 2)
def ceil_step(x, step):    return round(math.ceil(x / step - 1e-9) * step, 2)

def build_amounts(S, n, target_final):
    """Ascending bid amounts: opening bid >= start price, increments follow the price bands,
    nudged so the final bid approaches target_final (the bid COUNT limits how far it can climb).
    The final bid never exceeds 4x the start price."""
    lo, hi, step = inc_band(S)
    amounts = [ceil_step(S * random.uniform(1.0, 1.15), step)]
    for i in range(1, n):
        cur = amounts[-1]
        lo, hi, step = inc_band(cur)
        want = max(0.0, (target_final - cur) / (n - i))
        inc = min(max(round_step(want * random.uniform(0.6, 1.4), step), lo), hi)
        room = 4.0 * S - cur
        if room >= lo:
            inc = min(inc, math.floor(room / step + 1e-9) * step)
        amounts.append(r2(cur + inc))
    return amounts

def price_cap_n(S, n):
    """Largest bid count <= n whose MINIMUM increments (from the highest opening bid) stay within 4x start price."""
    while n > 1:
        p = ceil_step(1.15 * S, inc_band(S)[2])
        for _ in range(n - 1):
            p += inc_band(p)[0]
        if p <= 4.0 * S:
            break
        n -= 1
    return n

def target_multiplier(n):
    if n >= 20: return random.uniform(2.2, 4.0)      # popular items: up to 4x
    if n >= 9:  return random.uniform(1.5, 3.0)
    if n >= 2:  return random.uniform(1.15, 2.5)
    return 1.0

def make_increasing(times, gap=seconds(20)):
    out = [times[0]]
    for t in times[1:]:
        out.append(max(t, out[-1] + gap))
    return out

def make_bid_times(L, n, war=False):
    t0 = L["start_dt"] + minutes(5)
    if L["status"] == "active":
        t1 = NOW - minutes(10)
    elif L["status"] == "withdrawn":             # pulled early: bids stop before the scheduled end
        t1 = L["start_dt"] + (L["end_dt"] - L["start_dt"]) * random.uniform(0.3, 0.9)
    else:
        t1 = L["end_dt"] - seconds(random.randint(60, 4 * 3600))
    if war:                                      # EDGE 4: the last bid lands 1-3 minutes before the end
        t1 = L["end_dt"] - seconds(random.randint(60, 180))
        tail = 9
        early = sorted(rand_dt(t0, L["end_dt"] - hours(2)) for _ in range(n - tail))
        late = sorted(rand_dt(L["end_dt"] - minutes(30), t1) for _ in range(tail - 1)) + [t1]
        times = early + late
    else:                                        # more bids near the end of an auction
        us = sorted(random.random() ** 0.5 for _ in range(n - 1))
        times = [t0 + (t1 - t0) * u for u in us] + [t1]
    return make_increasing([t.replace(microsecond=0) for t in times])

def pool_size(n):
    if n == 1:  return 1
    if n < 9:   return random.randint(2, min(n, 5))
    if n < 20:  return random.randint(3, 7)
    return random.randint(5, 9)

BID_PROFILE_WEIGHT = {"frequent": 6, "regular": 3, "one_time": 1, "losing_bidder": 4}

def assign_bid_counts(auctions):
    """Skewed bids per auction: ~15% zero, ~65% 1-8, ~15% 9-19, ~5% 20-30 (then capped by price/time)."""
    by = lambda s: [L for L in auctions if L["status"] == s]
    sold, ended, active, wd = by("sold"), by("ended"), by("active"), by("withdrawn")
    wd_with = random.sample(wd, N_WITHDRAWN_WITH_BIDS)           # EDGE 5
    ended_zero = random.sample(ended, 25)                        # EDGE 2: ended with no bids
    active_zero = random.sample(active, 17)
    for L in auctions:
        L["n_bids"] = 0
    with_bids = sold + without(ended, ended_zero) + without(active, active_zero) + wd_with
    stat_w = {"sold": 6.0, "ended": 1.5, "active": 1.0, "withdrawn": 0.05}
    elapsed = lambda L: (NOW - L["start_dt"]).days
    # 20-30 bids: mostly sold auctions of reasonably priced items
    war = random.choice([L for L in sold if L["price"] >= 40])
    war["_war"] = True
    cand = without(with_bids, [war])
    hi = [war] + wsample(cand, [stat_w[L["status"]] * (1.0 if L["price"] >= 30 else 0.1) *
                                (1.0 if L["status"] != "active" or elapsed(L) >= 5 else 0.05) for L in cand], 21)
    cand = without(cand, hi)
    mid = wsample(cand, [stat_w[L["status"]] * (1.0 if L["price"] >= 10 else 0.2) *
                         (1.0 if L["status"] != "active" or elapsed(L) >= 3 else 0.1) for L in cand], 68)
    hi_ids, mid_ids = {id(x) for x in hi}, {id(x) for x in mid}
    for L in with_bids:
        if id(L) in hi_ids:
            n = 28 if L.get("_war") else random.randint(20, 30)
        elif id(L) in mid_ids:
            n = random.randint(9, 19)
        else:
            n = random.choices(range(1, 9), [20, 18, 16, 14, 12, 9, 6, 5])[0]
        n = price_cap_n(L["price"], n)
        if L["status"] == "active":              # an auction cannot have more bids than time allows
            n = min(n, max(1, int((NOW - L["start_dt"]).total_seconds() / 3600 * 1.2)))
        L["n_bids"] = n

def build_auctions_and_bids(listings, slots, buyers):
    auctions = [L for L in listings if L["type"] == "auction"]
    winner_of = {s["listing"]["listing_id"]: s for s in slots if s["source"] == "auction"}
    assign_bid_counts(auctions)
    cands = [b for b in buyers if b["buyer_profile"] in BID_PROFILE_WEIGHT]
    base_w = [BID_PROFILE_WEIGHT[b["buyer_profile"]] for b in cands]
    all_bids = []
    for L in auctions:
        S, n, seller = L["price"], L["n_bids"], L["seller"]
        L["bids"], L["reserve"], L["final_price"] = [], None, None
        res_roll = random.random() < 0.5
        if n == 0:                               # zero-bid auction: reserve is NULL half the time
            if res_roll:
                L["reserve"] = r2(round_step(random.uniform(1.2 * S, 2 * S), 0.5))
            continue
        amounts = None
        if L["status"] == "ended":               # ended WITH bids = reserve not met (EDGE 1)
            while True:
                M = target_multiplier(n) * random.uniform(0.5, 0.9)
                amounts = build_amounts(S, n, S * max(1.0, M))
                F = amounts[-1]
                r_lo = max(1.2 * S, F + 0.5)
                if r_lo <= 2 * S or n == 1:
                    break
                n -= 1
            R = round_step(random.uniform(r_lo, max(r_lo, 2 * S)), 0.5)
            L["reserve"] = r2(min(max(R, F + 0.5), 2 * S))    # strictly above the top bid, at most 2x start
        else:
            amounts = build_amounts(S, n, S * target_multiplier(n))
            F = amounts[-1]
            if L["status"] == "sold":            # reserve (if any) must have been met
                if F >= 1.25 * S and random.random() < 0.35:
                    L["reserve"] = r2(max(S, min(F, round_step(random.uniform(1.2 * S, min(2 * S, F)), 0.5))))
            elif res_roll:
                L["reserve"] = r2(round_step(random.uniform(1.2 * S, 2 * S), 0.5))
        L["n_bids"] = n
        # bidders: nobody outbids themselves, the seller never bids, the sold auction's winner bids last
        k = 7 if L.get("_war") else pool_size(n)
        win = winner_of[L["listing_id"]]["buyer"] if L["status"] == "sold" else None
        w = [bw * (1.6 if b["country"] == seller["country"] else 1.0) if (b is not seller and b is not win) else 0
             for b, bw in zip(cands, base_w)]
        pool = ([win] if win else []) + wsample(cands, w, k - 1 if win else k)    # the winner is already in the pool
        if n >= 2 and len(pool) < 2:
            in_pool = {id(x) for x in pool}
            pool += wsample(cands, [0 if (b is seller or id(b) in in_pool) else bw for b, bw in zip(cands, base_w)], 1)
        seq = [None] * n
        seq[n - 1] = win if win else random.choice(pool)
        for i in range(n - 2, -1, -1):
            seq[i] = random.choice([p for p in pool if p is not seq[i + 1]])
        times = make_bid_times(L, n, war=bool(L.get("_war")))
        for i in range(n):
            bid = {"listing": L, "bid_number": i + 1, "amount": amounts[i], "bid_time": times[i], "buyer": seq[i]}
            L["bids"].append(bid)
            all_bids.append(bid)
        if L["status"] == "sold":
            L["final_price"] = amounts[-1]
            winner_of[L["listing_id"]]["price"] = amounts[-1]
    # every 'losing bidder' must have placed at least one bid
    seen = {b["buyer"]["uid"] for b in all_bids}
    multi = [A for A in auctions if len(A["bids"]) >= 3]
    for lb in [b for b in buyers if b["buyer_profile"] == "losing_bidder" and b["uid"] not in seen]:
        for _ in range(2000):
            A = random.choice(multi)
            i = random.randrange(len(A["bids"]))
            bl = A["bids"]
            if A["seller"] is lb or (A["status"] == "sold" and i == len(bl) - 1):
                continue
            if (i > 0 and bl[i - 1]["buyer"] is lb) or (i < len(bl) - 1 and bl[i + 1]["buyer"] is lb):
                continue
            bl[i]["buyer"] = lb
            break
    # EDGE 3: a sold auction whose winning bid exactly equals its reserve
    elig = [L for L in auctions if L["status"] == "sold" and 3 <= L["n_bids"] <= 12
            and 1.25 * L["price"] <= L["final_price"] <= 2 * L["price"]]
    eq = random.choice(elig)
    eq["reserve"] = eq["final_price"]
    return all_bids

# =============================================================================
# 7. OFFERS (conversations / chains)
# =============================================================================
def chain_amounts(P, mn, au, n, outcome):
    """Amounts for one conversation. Row 1 is the buyer's offer, then seller, buyer, seller...
    Offers below the minimum are declined; offers >= auto_accept are accepted."""
    hi_cap = (au - 0.5) if au else 0.92 * P                 # a buyer offer must stay below auto_accept
    floor = mn if mn else 0.45 * P
    rnd = lambda x: offer_round(x, P)
    step = 0.5 if P < 200 else 5.0
    if n == 1:
        if outcome == "accepted":
            if au and random.random() < 0.6:
                amt = min(P, au * random.uniform(1.0, 1.05))          # at/above auto_accept
            else:
                amt = random.uniform(floor, max(floor, hi_cap))       # seller accepts a mid-range offer
        elif outcome == "declined":
            if mn and mn >= 2.0 and random.random() < 0.45:
                return [min(rnd(mn * random.uniform(0.55, 0.92)), r2(mn - step))]   # below the minimum
            amt = random.uniform(floor, floor + 0.5 * max(0.0, hi_cap - floor))     # lowball, declined
        else:
            amt = random.uniform(floor, max(floor, hi_cap))
        return [min(rnd(amt), P)]
    b1 = random.uniform(max(floor, 0.5 * P), max(floor, min(0.8 * P, hi_cap)))
    s1 = random.uniform(0.88 * P, 0.97 * P)
    buyer, seller, seq = [b1], [s1], [b1, s1]
    for i in range(2, n):
        if i % 2 == 0:
            buyer.append(buyer[-1] + (seller[-1] - buyer[-1]) * random.uniform(0.3, 0.6)); seq.append(buyer[-1])
        else:
            seller.append(seller[-1] - (seller[-1] - buyer[-1]) * random.uniform(0.3, 0.6)); seq.append(seller[-1])
    seq = [min(rnd(x), P) for x in seq]
    for i in range(2, n):                                    # keep each side strictly moving
        seq[i] = max(seq[i], r2(seq[i - 2] + step)) if i % 2 == 0 else min(seq[i], r2(seq[i - 2] - step))
    cap = r2(math.floor(hi_cap / step) * step)               # buyer rows stay below auto_accept
    for i in range(0, n, 2):
        seq[i] = max(step, min(seq[i], cap))
    return seq

def chain_times(n, t_final, earliest):
    """Row times, working backwards from the final row so the chain ends at t_final."""
    times = [t_final]
    for i in range(n - 1):
        t = times[-1] - minutes(random.uniform(20, 1800))
        floor = earliest + minutes(3 * (n - 2 - i))
        if t < floor:
            t = max(floor, times[-1] - minutes(5))
        times.append(t.replace(microsecond=0))
    return times[::-1]

def make_conversation(L, buyer, outcome, n, t_final, earliest):
    ao = L["allow_offers"]
    amounts = chain_amounts(L["price"], ao["minimum_offer"], ao["auto_accept"], n, outcome)
    times = chain_times(n, t_final, earliest)
    rows = [{"amount": a, "made_by": "buyer" if i % 2 == 0 else "seller", "offer_time": t,
             "status": "countered" if i < n - 1 else outcome, "buyer": buyer, "listing": L, "counter": None}
            for i, (a, t) in enumerate(zip(amounts, times))]
    for i in range(n - 1):
        rows[i]["counter"] = rows[i + 1]
    return rows

def time_slots(slots):
    """date_placed for every order slot; also records each listing's first sale time."""
    for s in slots:
        L = s["listing"]
        if s["source"] == "auction":             # order comes shortly after the auction ends
            lag = hours(0.1 + min(36, random.expovariate(1 / 6)))
            s["placed"] = min(L["end_dt"] + lag, NOW - hours(14))
        elif s["source"] == "offer":             # order follows the accepted offer
            s["placed"] = s["offer_time"] + minutes(random.uniform(3, 480))
        elif s["recent"]:                        # pending-payment orders: under 2 days old
            lo = max(L["start_dt"] + hours(2), NOW - hours(46))
            s["placed"] = rand_dt(lo, NOW - minutes(30))
        elif L["status"] == "sold":
            s["placed"] = min(L["start_dt"] + hours(2 + min(960, random.expovariate(1 / 96))), NOW - hours(14))
        else:
            s["placed"] = rand_dt(L["start_dt"] + hours(2), NOW - hours(14))
        s["placed"] = s["placed"].replace(microsecond=0)
    for L in {id(s["listing"]): s["listing"] for s in slots}.values():
        L["first_sale_dt"] = min(s["placed"] for s in slots if s["listing"] is L)

def build_offers(listings, slots, buyers):
    rows = []
    # accepted conversations: one per 'offer' slot (the accepted price becomes the order's item_price)
    specs = ACCEPTED_LENGTHS[:]
    random.shuffle(specs)
    offer_slots = [s for s in slots if s["source"] == "offer"]
    assert len(offer_slots) == len(specs)
    for s, n in zip(offer_slots, specs):
        L = s["listing"]
        if L["status"] == "sold":
            t_final = L["start_dt"] + hours(2 + min(960, random.expovariate(1 / 96)))
        else:
            t_final = rand_dt(L["start_dt"] + hours(2), NOW - hours(22))
        t_final = min(t_final, NOW - hours(22)).replace(microsecond=0)
        conv = make_conversation(L, s["buyer"], "accepted", n, t_final, L["start_dt"] + minutes(10))
        rows += conv
        s["price"], s["offer_time"] = conv[-1]["amount"], t_final
    time_slots(slots)
    # other conversations: declined / pending, from buyers who may make offers
    ob = [b for b in buyers if b["buyer_profile"] in ("frequent", "regular", "one_time", "losing_bidder")]
    ow = [{"frequent": 5, "regular": 3, "one_time": 1.5, "losing_bidder": 2.5}[b["buyer_profile"]] for b in ob]
    ao_all = [L for L in listings if L["allow_offers"]]
    ao_active = [L for L in ao_all if L["status"] == "active"]
    def pick_buyer(L):
        while True:
            b = random.choices(ob, ow)[0]
            if b is not L["seller"]:
                return b
    for outcome, lengths in (("pending", PENDING_LENGTHS), ("declined", DECLINED_LENGTHS)):
        for n in lengths:
            L = random.choice(ao_active if outcome == "pending" else ao_all)
            earliest = L["start_dt"] + minutes(10)
            if outcome == "pending":             # still waiting: all rows within the last few days
                earliest = max(earliest, NOW - days(4))
                t_final = rand_dt(earliest + minutes(30), NOW - hours(1))
            elif L.get("first_sale_dt"):         # declined before the item sold
                t_final = rand_dt(earliest + minutes(30), L["first_sale_dt"] - hours(1))
            else:
                t_final = rand_dt(earliest + minutes(30), min(L["start_dt"] + days(25), NOW - hours(2)))
            rows += make_conversation(L, pick_buyer(L), outcome, n, t_final, earliest)
    rows.sort(key=lambda r: r["offer_time"])     # chronological offer ids
    for i, r in enumerate(rows, 1):
        r["offer_id"] = i
    return rows

# =============================================================================
# 8. ORDERS, PAYMENTS, SHIPPING, FEEDBACK
# =============================================================================
def zone_factor(seller_country, buyer_country):
    """shipping_price = listing.shipping_rate x factor: 1.0 same country, 1.8 UK/EU, 2.5 if US involved."""
    if seller_country == buyer_country:
        return 1.0
    if "United States" in (seller_country, buyer_country):
        return 2.5
    return 1.8

def build_orders(slots):
    gift_idx = set(random.sample(range(len(slots)), round(GIFT_SHARE * len(slots))))
    orders = []
    for i, s in enumerate(slots):
        L, B, S = s["listing"], s["buyer"], s["listing"]["seller"]
        addr = {k: B[k] for k in ("street", "city", "postcode", "country")}
        gift = i in gift_idx
        if gift:                                  # gift: a different address in the buyer's country
            for _ in range(10):
                addr = make_address(B["locale"])
                if addr["street"] != B["street"]:
                    break
        price = s["price"] if s["source"] in ("auction", "offer") else L["price"]
        orders.append({"slot": s, "listing": L, "buyer": B, "seller": S, "quantity": s["qty"],
                       "item_price": r2(price), "date_placed": s["placed"], "gift": gift, "addr": addr,
                       "shipping_price": r2(L["shipping_rate"] * zone_factor(S["country"], B["country"])),
                       "fee_rate": Raw("0.125"), "payments": []})
    orders.sort(key=lambda o: o["date_placed"])   # chronological order ids
    for i, o in enumerate(orders, 1):
        o["order_id"] = i
    return orders

def reasons_for(method):
    return ["Insufficient funds", "Card expired", "Incorrect CVV", "Suspected fraud", "Bank authorisation failed"] \
        if method == "card" else ["Insufficient funds", "Suspected fraud", "Bank authorisation failed"]

METHOD_COUNT = Counter()     # running tally of methods used, so the overall mix lands on 50/30/12/8

def pick_method(exclude=None):
    """Weighted random method; weights are nudged toward the target mix as the tally grows."""
    n = sum(METHOD_COUNT.values())
    ws = []
    for m, w in zip(PAYMENT_METHODS, PAYMENT_WEIGHTS):
        adj = 1.0
        if n >= 40:
            adj = min(2.5, max(0.4, (w / 100.0) / max(METHOD_COUNT[m] / n, 0.02)))
        ws.append(0 if m == exclude else w * adj)
    return random.choices(PAYMENT_METHODS, ws)[0]

def first_method(B):
    """A buyer with a saved method uses it ~75% of the time."""
    saved = B["buyer"]["saved_payment"]
    if saved and random.random() < 0.75:
        return saved
    return pick_method()

def next_attempt(method, card, reason, B):
    """After a decline: re-type the same card (CVV), or switch card/method (60%, always if expired)."""
    if reason == "Incorrect CVV" or not (reason == "Card expired" or random.random() < 0.6):
        return method, card
    if method == "card" and random.random() < 0.4:
        return "card", B["card_alt"] if card == B["card_last4"] else B["card_last4"]
    m = pick_method(exclude=method)
    return m, (B["card_last4"] if m == "card" else None)

def build_payments(orders):
    """Outcome mix: 82% accepted first time, 12% 1-2 declines then accepted, 3% declined only,
    2% pending (orders under 2 days old), 1% refunded (delivered and returned)."""
    METHOD_COUNT.clear()
    idx = list(range(len(orders)))
    pend = [i for i in idx if orders[i]["slot"]["recent"]]
    assert len(pend) == N_PENDING_PAY
    refundable = [i for i in idx if i not in pend and orders[i]["date_placed"] <= NOW - days(30)
                  and orders[i]["seller"]["seller_profile"] != "problem"]
    refunds = random.sample(refundable, N_REFUNDED)
    rest = [i for i in idx if i not in pend and i not in refunds]
    dec_only = random.sample(rest, N_DECLINED_ONLY)
    rest = [i for i in rest if i not in dec_only]
    retry = random.sample(rest, N_RETRY)
    n_decl = {i: (1 if k < 36 else 2) for k, i in enumerate(retry)}      # 36 orders: 1 decline, 24: 2 declines
    plant11 = next(i for i in retry if n_decl[i] == 2)                    # EDGE 11
    for i in idx:
        o = orders[i]
        B = o["buyer"]
        t = o["date_placed"] + minutes(random.uniform(1, 15))
        method = first_method(B)
        card = B["card_last4"] if method == "card" else None
        attempts = []
        declines = 0
        if i in dec_only:
            declines, final = random.choice([1, 2, 3]), "declined"
        elif i in n_decl:
            declines, final = n_decl[i], "accepted"
        else:
            final = "pending" if i in pend else ("refunded" if i in refunds else "accepted")
        if i == plant11:                          # two card declines, then accepted on a new method
            method, card = "card", B["card_last4"]
        for d in range(declines):
            reason = random.choice(["Insufficient funds", "Bank authorisation failed"]) if i == plant11 else random.choice(reasons_for(method))
            attempts.append((method, card, t, "declined", reason))
            t = t + minutes(random.uniform(10, 360))
            if i == plant11:
                method, card = ("card", B["card_last4"]) if d == 0 else (random.choice(["paypal", "apple_pay", "google_pay"]), None)
            else:
                method, card = next_attempt(method, card, reason, B)
        if final != "declined":                   # declined-only orders never get a closing attempt
            attempts.append((method, card, t, final, None))
        amount = r2(o["item_price"] * o["quantity"] + o["shipping_price"])     # = price_paid in v_order_totals
        for m, c, tt, st, rs in attempts:
            METHOD_COUNT[m] += 1
            o["payments"].append({"amount": amount, "payment_method": m, "card_last_4": c,
                                  "payment_date": tt.replace(microsecond=0), "status": st,
                                  "decline_reason": rs, "order": o})
        o["pay_final"] = "declined" if final == "declined" else final
        o["pay_outcome"] = ("declined_only" if final == "declined" else final if final in ("pending", "refunded")
                            else ("retry" if declines else "first"))
    payments = [p for o in orders for p in o["payments"]]
    payments.sort(key=lambda p: (p["payment_date"], p["order"]["order_id"]))
    for i, p in enumerate(payments, 1):
        p["payment_id"] = i
    return payments, plant11

DISPATCH_LAG = {"power": ([0, 1, 2], [45, 35, 20]), "regular": ([1, 2, 3, 4], [30, 35, 25, 10]),
                "occasional": ([2, 3, 4, 5], [25, 35, 25, 15]), "problem": (list(range(7, 15)), None),
                "new": ([2, 3, 4], None)}

def apply_shipping(orders):
    """pending -> dispatched -> delivered, from the accepted payment date plus the seller's dispatch lag."""
    for o in orders:
        o["dispatch_date"] = o["delivery_date"] = None
        o["shipping_status"] = "pending"
        paid = [p for p in o["payments"] if p["status"] in ("accepted", "refunded")]
        if not paid:                              # pending / declined-only payments: nothing ships
            continue
        base = paid[0]["payment_date"].date()
        lags, w = DISPATCH_LAG[o["seller"]["seller_profile"]]
        lag = random.choices(lags, w)[0] if w else random.choice(lags)
        if o.get("same_day"):                     # EDGE 17: same-day dispatch (fast Power seller)
            lag, base = 0, o["date_placed"].date()
        disp = max(base + days(lag), o["date_placed"].date())
        same, usa = o["seller"]["country"] == o["buyer"]["country"], "United States" in (o["seller"]["country"], o["buyer"]["country"])
        dl = random.choices([1, 2, 3, 4], [20, 40, 30, 10])[0] if same else (random.randint(5, 12) if usa else random.randint(3, 8))
        if disp > TODAY:
            continue
        o["dispatch_date"], o["shipping_status"] = disp, "dispatched"
        if disp + days(dl) <= TODAY:
            o["delivery_date"], o["shipping_status"] = disp + days(dl), "delivered"

RATING_WEIGHTS = {"power": [1, 1, 3, 15, 80], "regular": [3, 4, 10, 28, 55], "occasional": [3, 4, 10, 28, 55],
                  "problem": [45, 35, 15, 5, 0], "new": [3, 4, 10, 28, 55]}

def build_feedback(orders):
    """~50% of delivered, paid orders (refunds allowed; 80% for Problem sellers)."""
    fb = []
    for o in orders:
        if o["pay_final"] not in ("accepted", "refunded") or o["shipping_status"] != "delivered":
            continue
        prof = o["seller"]["seller_profile"]
        if o["pay_final"] == "refunded":
            want = random.random() < 0.8
        else:
            want = random.random() < (0.8 if prof == "problem" else 0.5)
        if want:
            fb.append({"order": o, "rating": 0, "comment": None})
    have = {id(f["order"]) for f in fb}
    for sel in [s for s in {id(o["seller"]): o["seller"] for o in orders}.values() if s["seller_profile"] == "problem"]:
        mine = [f for f in fb if f["order"]["seller"] is sel]          # every Problem seller gets >=2 ratings
        spare = [o for o in orders if o["seller"] is sel and o["pay_final"] == "accepted"
                 and o["shipping_status"] == "delivered" and id(o) not in have]
        while len(mine) < 2 and spare:
            o = spare.pop()
            f = {"order": o, "rating": 0, "comment": None}
            fb.append(f); mine.append(f); have.add(id(o))
    for f in fb:
        o = f["order"]
        if o["pay_final"] == "refunded":
            f["rating"] = random.choices([1, 2, 3], [60, 30, 10])[0]
        else:
            f["rating"] = random.choices([1, 2, 3, 4, 5], RATING_WEIGHTS[o["seller"]["seller_profile"]])[0]
    for sel in {id(f["order"]["seller"]): f["order"]["seller"] for f in fb}.values():   # Problem sellers: avg <= 2.5
        if sel["seller_profile"] != "problem":
            continue
        mine = [f for f in fb if f["order"]["seller"] is sel]
        while sum(f["rating"] for f in mine) / len(mine) > 2.5:
            max(mine, key=lambda f: f["rating"])["rating"] = random.choice([1, 2])
    # EDGE 20: a refunded order's feedback is 1 star with no comment
    refunded = [f for f in fb if f["order"]["pay_final"] == "refunded"]
    star1 = refunded[0]
    star1["rating"], star1["_no_comment"] = 1, True
    for f in fb:
        o = f["order"]
        f["feedback_date"] = min(o["delivery_date"] + days(random.randint(0, 14)), TODAY)
        if not f.get("_no_comment") and random.random() < 0.70:
            f["comment"] = random.choice(COMMENTS[f["rating"]])
        if f.get("_no_comment"):
            f["comment"] = None
    fb.sort(key=lambda f: (f["feedback_date"], f["order"]["order_id"]))
    for i, f in enumerate(fb, 1):
        f["feedback_id"] = i
    return fb

# =============================================================================
# 9. WATCHES, PHOTOS, JOIN DATES
# =============================================================================
WATCH_RANGE = {"frequent": (10, 15), "regular": (4, 10), "one_time": (2, 8),
               "losing_bidder": (3, 10), "watcher_only": (3, 15), "inactive": (0, 0)}

def build_watches(buyers, listings):
    status_w = {"active": 2.0, "sold": 1.0, "ended": 0.8, "withdrawn": 0.3}
    rows = []
    for b in buyers:
        k = random.randint(*WATCH_RANGE[b["buyer_profile"]])
        if not k:
            continue
        cands = [L for L in listings if L["seller"] is not b]
        for L in wsample(cands, [status_w[L["status"]] for L in cands], k):
            if L["status"] == "active":
                upper = TODAY
            elif L["type"] == "auction":
                upper = min(L["end_dt"].date(), TODAY)
            elif L.get("first_sale_dt"):
                upper = min(L["first_sale_dt"].date(), TODAY)
            else:
                upper = min(L["start_date"] + days(30), TODAY)
            rows.append({"buyer": b, "listing": L, "date_added": rand_date(L["start_date"], max(upper, L["start_date"]))})
    return rows

def backfill_join_dates(users, listings, bids, offers, orders, watches):
    """join_date strictly before each user's first activity; then number users by join_date."""
    first = {}
    def note(u, d):
        if u["uid"] not in first or d < first[u["uid"]]:
            first[u["uid"]] = d
    for L in listings:  note(L["seller"], L["start_date"])
    for b in bids:      note(b["buyer"], b["bid_time"].date())
    for o in offers:    note(o["buyer"], o["offer_time"].date())
    for o in orders:    note(o["buyer"], o["date_placed"].date())
    for w in watches:   note(w["buyer"], w["date_added"])
    for u in users:
        if u["uid"] in first:
            f = first[u["uid"]]
            jd = f - days(random.randint(1, 40))
            if jd < WINDOW_START:                # avoid a pile-up on the first day of the window
                jd = rand_date(WINDOW_START, f - days(1))
            u["join_date"] = jd
            assert u["join_date"] < f
        elif u.get("seller_profile") == "new":   # new seller with no listings: joined recently
            u["join_date"] = rand_date(TODAY - days(120), TODAY - days(1))
        else:                                    # registered-only users: leaning towards early months
            u["join_date"] = skewed_date(WINDOW_START, TODAY - days(1), 0.8)
    for i, u in enumerate(sorted(users, key=lambda u: (u["join_date"], u["uid"])), 1):
        u["user_id"] = i
    return first

# =============================================================================
# 10. EDGE-CASE ANNOTATION (finds and tags the planted rows; fails loudly if one is missing)
# =============================================================================
def annotate_edge_cases(users, listings, offers, orders, payments, feedback, slots):
    auctions = [L for L in listings if L["type"] == "auction"]
    def first(case, items, table, pred, n=1):
        hits = [x for x in items if pred(x)][:n]
        if not hits:
            raise RuntimeError(f"edge case {case} ({EDGE_NAMES[case]}) is missing - try a different SEED")
        for h in hits:
            mark(case, table, h)
        return hits
    first(1, auctions, "auction", lambda L: L["status"] == "ended" and L["bids"] and L["reserve"] and L["bids"][-1]["amount"] < L["reserve"])
    first(2, auctions, "auction", lambda L: L["status"] == "ended" and not L["bids"])
    first(3, auctions, "auction", lambda L: L["status"] == "sold" and L["reserve"] == L["final_price"])
    for L in first(4, auctions, "auction", lambda L: L["status"] == "sold" and len(L["bids"]) >= 25
                   and len({b["buyer"]["uid"] for b in L["bids"]}) >= 6
                   and (L["end_dt"] - L["bids"][-1]["bid_time"]) <= seconds(180)):
        mark(4, "bid", L["bids"][-1])
    first(5, auctions, "auction", lambda L: L["status"] == "withdrawn" and L["bids"])
    first(6, listings, "buy_now", lambda L: L["type"] == "buy_now" and L["status"] == "sold" and L["remaining"] == 0
          and sum(1 for s in slots if s["listing"] is L) >= 3)
    first(7, listings, "buy_now", lambda L: L["type"] == "buy_now" and L["status"] == "active" and L["remaining"] == 1
          and any(s["listing"] is L for s in slots))
    countered_to = {id(r["counter"]) for r in offers if r["counter"]}
    heads = [r for r in offers if id(r) not in countered_to]    # first row of every conversation
    def chain(r):
        out = [r]
        while out[-1]["counter"]:
            out.append(out[-1]["counter"])
        return out
    for h in heads:
        c = chain(h)
        if len(c) == 3 and c[-1]["status"] == "accepted":
            for r in c:
                mark(8, "offer", r)
            break
    else:
        raise RuntimeError("edge case 8 missing")
    first(9, heads, "offer", lambda r: r["status"] == "declined" and not r["counter"] and r["listing"]["allow_offers"]["minimum_offer"]
          and r["amount"] < r["listing"]["allow_offers"]["minimum_offer"])
    first(10, heads, "offer", lambda r: r["status"] == "accepted" and not r["counter"] and r["listing"]["allow_offers"]["auto_accept"]
          and r["amount"] >= r["listing"]["allow_offers"]["auto_accept"])
    for o in first(11, orders, "orders", lambda o: len(o["payments"]) == 3 and [p["status"] for p in o["payments"]] == ["declined", "declined", "accepted"]
                   and o["payments"][0]["payment_method"] == o["payments"][1]["payment_method"] != o["payments"][2]["payment_method"]):
        for p in o["payments"]:
            mark(11, "payment", p)
    for o in first(12, orders, "orders", lambda o: o["payments"] and all(p["status"] == "declined" for p in o["payments"])):
        for p in o["payments"]:
            mark(12, "payment", p)
    for o in first(13, orders, "orders", lambda o: o["pay_final"] == "refunded"):
        mark(13, "payment", o["payments"][-1])
    first(14, orders, "orders", lambda o: o["listing"]["shipping_rate"] == 0 and o["shipping_price"] == 0 and o["seller"]["country"] != o["buyer"]["country"])
    first(15, orders, "orders", lambda o: "United States" in (o["seller"]["country"], o["buyer"]["country"])
          and o["seller"]["country"] != o["buyer"]["country"] and o["shipping_price"] > 0)
    first(15, orders, "orders", lambda o: o["seller"]["country"] == o["buyer"]["country"] == "United States" and o["shipping_price"] > 0)
    first(16, orders, "orders", lambda o: o["gift"])
    first(17, orders, "orders", lambda o: o["dispatch_date"] and o["dispatch_date"] == o["date_placed"].date() and o["seller"]["seller_profile"] == "power")
    first(19, users, "users", lambda u: u["type"] == "both" and any(o["buyer"] is u for o in orders))
    first(20, feedback, "feedback", lambda f: f["rating"] == 1 and f["comment"] is None)
    for o in first(21, orders, "orders", lambda o: o["listing"]["category"] == "Collectibles" and o["listing"]["type"] == "buy_now"
                   and o["item_price"] > 2000):
        mark(21, "buy_now", o["listing"])

# =============================================================================
# 11. ROWS, VALIDATION, SQL WRITER
# =============================================================================
COLUMNS = {
 "users": ["user_id", "username", "email", "first_name", "last_name", "street", "city", "postcode", "country", "join_date"],
 "buyer": ["saved_payment", "user_id"],
 "seller": ["store_name", "return_policy", "payout_account", "user_id"],
 "listing": ["listing_id", "title", "description", "item_condition", "category", "status", "shipping_rate", "start_date", "seller_id"],
 "listing_photos": ["photo_url", "listing_id"],
 "auction": ["start_price", "reserve_price", "end_time", "listing_id"],
 "buy_now": ["price", "quantity_available", "listing_id"],
 "allow_offers": ["minimum_offer", "auto_accept", "listing_id"],
 "watches": ["date_added", "buyer_id", "listing_id"],
 "bid": ["bid_number", "amount", "bid_time", "listing_id", "buyer_id"],
 "offer": ["offer_id", "amount", "made_by", "offer_time", "status", "counter_offer_id", "buyer_id", "listing_id"],
 "orders": ["order_id", "quantity", "street", "city", "postcode", "country", "date_placed", "shipping_status",
            "dispatch_date", "delivery_date", "item_price", "shipping_price", "fee_rate", "listing_id", "buyer_id"],
 "payment": ["payment_id", "amount", "payment_method", "card_last_4", "payment_date", "status", "decline_reason", "order_id"],
 "feedback": ["feedback_id", "rating", "comment", "feedback_date", "order_id"],
}
INSERT_ORDER = ["users", "buyer", "seller", "listing", "listing_photos", "auction", "buy_now", "allow_offers",
                "watches", "bid", "offer", "orders", "payment", "feedback"]

def make_rows(users, listings, bids, offers, orders, payments, feedback, watches):
    """Turn the working objects into plain table rows (now that all ids are final)."""
    E = lambda obj, table: (obj.get("_edge") or {}).get(table)
    R = {t: [] for t in COLUMNS}
    for u in sorted(users, key=lambda u: u["user_id"]):
        R["users"].append({**{c: u[c] for c in COLUMNS["users"] if c not in ("user_id", "join_date")},
                           "user_id": u["user_id"], "join_date": u["join_date"], "_edge": E(u, "users")})
        if u["buyer"]:
            R["buyer"].append({"saved_payment": u["buyer"]["saved_payment"], "user_id": u["user_id"]})
        if u["seller"]:
            R["seller"].append({**u["seller"], "user_id": u["user_id"], "_edge": E(u, "seller")})
    for L in listings:
        R["listing"].append({"listing_id": L["listing_id"], "title": L["title"], "description": L["description"],
                             "item_condition": L["item_condition"], "category": L["category"], "status": L["status"],
                             "shipping_rate": r2(L["shipping_rate"]), "start_date": L["start_date"],
                             "seller_id": L["seller"]["user_id"], "_edge": E(L, "listing")})
        for n in range(1, L["_photos"] + 1):
            R["listing_photos"].append({"photo_url": f"https://img.example.com/listing/{L['listing_id']}/{n}.jpg",
                                        "listing_id": L["listing_id"]})
        if L["type"] == "auction":
            R["auction"].append({"start_price": L["price"], "reserve_price": L["reserve"], "end_time": L["end_dt"],
                                 "listing_id": L["listing_id"], "_edge": E(L, "auction")})
        else:
            R["buy_now"].append({"price": L["price"], "quantity_available": int(L["remaining"]),
                                 "listing_id": L["listing_id"], "_edge": E(L, "buy_now")})
            if L["allow_offers"]:
                R["allow_offers"].append({**L["allow_offers"], "listing_id": L["listing_id"]})
    for w in sorted(watches, key=lambda w: (w["buyer"]["user_id"], w["listing"]["listing_id"])):
        R["watches"].append({"date_added": w["date_added"], "buyer_id": w["buyer"]["user_id"], "listing_id": w["listing"]["listing_id"]})
    for b in sorted(bids, key=lambda b: (b["listing"]["listing_id"], b["bid_number"])):
        R["bid"].append({"bid_number": b["bid_number"], "amount": b["amount"], "bid_time": b["bid_time"],
                         "listing_id": b["listing"]["listing_id"], "buyer_id": b["buyer"]["user_id"], "_edge": E(b, "bid")})
    for r in offers:
        R["offer"].append({"offer_id": r["offer_id"], "amount": r["amount"], "made_by": r["made_by"],
                           "offer_time": r["offer_time"], "status": r["status"],
                           "counter_offer_id": r["counter"]["offer_id"] if r["counter"] else None,
                           "buyer_id": r["buyer"]["user_id"], "listing_id": r["listing"]["listing_id"], "_edge": E(r, "offer")})
    for o in orders:
        R["orders"].append({"order_id": o["order_id"], "quantity": int(o["quantity"]), **o["addr"],
                            "date_placed": o["date_placed"], "shipping_status": o["shipping_status"],
                            "dispatch_date": o["dispatch_date"], "delivery_date": o["delivery_date"],
                            "item_price": o["item_price"], "shipping_price": o["shipping_price"],
                            "fee_rate": o["fee_rate"], "listing_id": o["listing"]["listing_id"],
                            "buyer_id": o["buyer"]["user_id"], "_edge": E(o, "orders")})
    for p in payments:
        R["payment"].append({"payment_id": p["payment_id"], "amount": p["amount"], "payment_method": p["payment_method"],
                             "card_last_4": p["card_last_4"], "payment_date": p["payment_date"], "status": p["status"],
                             "decline_reason": p["decline_reason"], "order_id": p["order"]["order_id"], "_edge": E(p, "payment")})
    for f in feedback:
        R["feedback"].append({"feedback_id": f["feedback_id"], "rating": int(f["rating"]), "comment": f["comment"],
                              "feedback_date": f["feedback_date"], "order_id": f["order"]["order_id"], "_edge": E(f, "feedback")})
    return R

def validate(R, users, listings, orders, offers, slots):
    """Re-check every DDL rule AND the profile/business rules in Python (there is no database to do it).
    Raises with a list of problems if anything is wrong, so a bad data.sql is never written."""
    bad = []
    chk = lambda cond, msg: None if cond else bad.append(msg)
    U = {u["user_id"]: u for u in R["users"]}
    B = {b["user_id"] for b in R["buyer"]}
    S = {s["user_id"] for s in R["seller"]}
    LST = {l["listing_id"]: l for l in R["listing"]}
    AUC = {a["listing_id"]: a for a in R["auction"]}
    BN = {b["listing_id"]: b for b in R["buy_now"]}
    AO = {a["listing_id"]: a for a in R["allow_offers"]}
    OFF = {o["offer_id"]: o for o in R["offer"]}
    ORD = {o["order_id"]: o for o in R["orders"]}
    day0 = lambda d: dt.datetime.combine(d, dt.time(0))

    # ---- users / buyer / seller
    chk(len(U) == sum(USER_TYPE_COUNTS.values()), "user count")
    chk(len({u["username"] for u in R["users"]}) == len(U) and len({u["email"] for u in R["users"]}) == len(U), "dup username/email")
    chk(all(EMAIL_RE.match(u["email"]) and len(u["email"]) <= 50 for u in R["users"]), "email check")
    chk(all(WINDOW_START <= u["join_date"] <= TODAY for u in R["users"]), "join_date window")
    chk(all(b["saved_payment"] in (None, *PAYMENT_METHODS) for b in R["buyer"]), "saved_payment enum")
    stores = [s["store_name"] for s in R["seller"] if s["store_name"]]
    chk(len(stores) == len(set(stores)), "dup store_name")
    chk(all(s["return_policy"] in RETURN_POLICIES for s in R["seller"]), "return_policy enum")

    # ---- listings and their subtype rows
    for l in R["listing"]:
        i = l["listing_id"]
        chk(l["seller_id"] in S, f"listing {i} seller")
        chk(l["item_condition"] in ("new", "used") and l["category"] in CATEGORIES, "listing enums")
        chk(l["status"] in ("active", "sold", "ended", "withdrawn") and l["shipping_rate"] >= 0, "listing status/shipping")
        chk(0 < len(l["title"]) <= 50 and 0 < len(l["description"]) <= 500, "listing text length")
        chk((i in AUC) != (i in BN), f"listing {i} must be exactly one of auction / buy_now")
        chk(WINDOW_START <= l["start_date"] <= TODAY, "listing start window")
        chk(U[l["seller_id"]]["join_date"] < l["start_date"], f"listing {i} starts before its seller joined")
        if l["status"] == "active":
            chk(l["start_date"] >= TODAY - days(30), f"active listing {i} started more than 30 days ago")
    chk(len({(p["listing_id"], p["photo_url"]) for p in R["listing_photos"]}) == len(R["listing_photos"]), "dup photo")
    chk(all(1 <= n <= 6 for n in Counter(p["listing_id"] for p in R["listing_photos"]).values()) and
        len({p["listing_id"] for p in R["listing_photos"]}) == len(LST), "photos per listing")
    for a in R["auction"]:
        chk(a["start_price"] > 0 and (a["reserve_price"] is None or a["reserve_price"] >= a["start_price"]), f"auction {a['listing_id']} price")
    for b in R["buy_now"]:
        chk(b["price"] > 0 and b["quantity_available"] >= 0 and isinstance(b["quantity_available"], int), "buy_now")
    for a in R["allow_offers"]:
        mn, au = a["minimum_offer"], a["auto_accept"]
        chk(a["listing_id"] in BN and (mn is None or mn > 0) and (au is None or au > 0) and (mn is None or au is None or au >= mn), "allow_offers")

    # ---- watches and bids
    chk(len({(w["buyer_id"], w["listing_id"]) for w in R["watches"]}) == len(R["watches"]), "dup watch")
    for w in R["watches"]:
        chk(w["buyer_id"] in B and w["buyer_id"] != LST[w["listing_id"]]["seller_id"], "watch buyer")
        chk(LST[w["listing_id"]]["start_date"] <= w["date_added"] <= TODAY, "watch date")
    seen_amt, last, top, bidders = set(), {}, {}, defaultdict(set)
    for b in R["bid"]:
        i = b["listing_id"]
        a = AUC.get(i)
        chk(a is not None and b["buyer_id"] in B and b["buyer_id"] != LST[i]["seller_id"], "bid fk/self")
        chk((i, b["amount"]) not in seen_amt, f"dup bid amount on auction {i}")
        seen_amt.add((i, b["amount"]))
        chk(b["amount"] >= a["start_price"], "bid below start price")
        pv = last.get(i)
        if pv:
            chk(b["bid_number"] == pv["bid_number"] + 1 and b["amount"] > pv["amount"] and b["bid_time"] > pv["bid_time"], "bid order")
            chk(b["buyer_id"] != pv["buyer_id"], f"auction {i}: bidder outbids themselves")
        else:
            chk(b["bid_number"] == 1, "bid_number must start at 1")
        last[i] = top[i] = b
        bidders[i].add(b["buyer_id"])
        chk(day0(LST[i]["start_date"]) < b["bid_time"] <= NOW and b["bid_time"] < a["end_time"], "bid time window")
    for i, a in AUC.items():
        st, t = LST[i]["status"], top.get(i)
        if t:
            chk(t["amount"] <= 4.0 * a["start_price"] + 1e-6, f"auction {i}: final bid above 4x start price")
            chk(t["bid_number"] == 1 or len(bidders[i]) >= 2, f"auction {i}: several bids but a single bidder")
        if st == "active":
            chk(a["end_time"] > NOW, f"active auction {i} already ended")
        else:
            chk(a["end_time"] <= NOW, f"auction {i} ends in the future")
        if st == "ended" and t:
            chk(a["reserve_price"] is not None and a["reserve_price"] > t["amount"], f"ended auction {i}: reserve should NOT be met")

    # ---- offers
    counters = [o["counter_offer_id"] for o in R["offer"] if o["counter_offer_id"]]
    chk(len(counters) == len(set(counters)), "dup counter_offer_id")
    for o in R["offer"]:
        c, ao = o["counter_offer_id"], AO.get(o["listing_id"])
        chk((o["status"] == "countered") == (c is not None), "countered iff counter")
        chk(c is None or (c in OFF and c != o["offer_id"]), "counter fk")
        chk(o["made_by"] in ("buyer", "seller") and o["status"] in ("pending", "accepted", "declined", "countered") and o["amount"] > 0, "offer enums")
        chk(ao is not None and o["buyer_id"] in B and o["buyer_id"] != LST[o["listing_id"]]["seller_id"], "offer fk/self")
        chk(day0(LST[o["listing_id"]]["start_date"]) < o["offer_time"] <= NOW, "offer time")
        if c:
            n = OFF[c]
            chk(n["buyer_id"] == o["buyer_id"] and n["listing_id"] == o["listing_id"] and n["made_by"] != o["made_by"] and n["offer_time"] > o["offer_time"], "chain consistency")
        if o["status"] == "pending":
            chk(o["offer_time"] >= NOW - days(4) and LST[o["listing_id"]]["status"] == "active", "pending offer must be recent and on an active listing")
        if o["made_by"] == "buyer" and ao:                  # the allow_offers thresholds are honoured
            if ao["minimum_offer"] and o["amount"] < ao["minimum_offer"]:
                chk(o["status"] == "declined", f"offer {o['offer_id']} below minimum must be declined")
            if ao["auto_accept"] and o["amount"] >= ao["auto_accept"]:
                chk(o["status"] == "accepted", f"offer {o['offer_id']} at/above auto_accept must be accepted")

    # ---- orders
    units = defaultdict(int)
    for o in R["orders"]:
        l = LST[o["listing_id"]]
        chk(o["buyer_id"] in B and o["buyer_id"] != l["seller_id"], "order buyer")
        chk(o["quantity"] >= 1 and o["item_price"] > 0 and o["shipping_price"] >= 0, "order qty/price")
        chk(l["status"] == "sold" or (l["status"] == "active" and o["listing_id"] in BN), f"order on listing {o['listing_id']} that cannot have orders")
        chk(day0(l["start_date"]) <= o["date_placed"] <= NOW, "order date")
        if o["listing_id"] in AUC:
            chk(o["date_placed"] >= AUC[o["listing_id"]]["end_time"], "auction order before end")
        st = o["shipping_status"]
        chk((st == "pending" and o["dispatch_date"] is None and o["delivery_date"] is None) or
            (st == "dispatched" and o["dispatch_date"] and o["delivery_date"] is None) or
            (st == "delivered" and o["dispatch_date"] and o["delivery_date"]), "ship status/dates")
        chk(o["dispatch_date"] is None or (o["date_placed"].date() <= o["dispatch_date"] <= TODAY), "dispatch date")
        chk(o["delivery_date"] is None or (o["dispatch_date"] <= o["delivery_date"] <= TODAY), "delivery date")
        units[o["listing_id"]] += o["quantity"]
    for i, bn in BN.items():
        st = LST[i]["status"]
        if st == "sold":
            chk(bn["quantity_available"] == 0 and units[i] > 0, f"sold buy-now {i} not sold out")
        elif st == "active":
            chk(bn["quantity_available"] >= 1, f"active buy-now {i} has no stock left")
        else:
            chk(units[i] == 0, f"{st} buy-now {i} has orders")
    ord_by_listing = defaultdict(list)
    for o in R["orders"]:
        ord_by_listing[o["listing_id"]].append(o)
    for i, a in AUC.items():
        st, t, os_ = LST[i]["status"], top.get(i), ord_by_listing[i]
        chk(len(os_) == (1 if st == "sold" else 0), f"auction {i} order count")
        if st == "sold":                                    # the order is the top bid, and the reserve was met
            chk(t and os_ and os_[0]["buyer_id"] == t["buyer_id"] and abs(os_[0]["item_price"] - t["amount"]) < 0.005, f"auction {i}: order != top bid")
            chk(a["reserve_price"] is None or (t and a["reserve_price"] <= t["amount"]), f"auction {i}: sold below reserve")
    accepted = [o for o in R["offer"] if o["status"] == "accepted"]
    pool = Counter((o["buyer_id"], o["listing_id"], o["item_price"]) for o in R["orders"])
    chk(len(accepted) == sum(1 for s in slots if s["source"] == "offer"), "accepted offers != offer-sourced orders")
    for o in accepted:
        chk(pool[(o["buyer_id"], o["listing_id"], o["amount"])] >= 1, f"accepted offer {o['offer_id']} has no matching order")

    # ---- payments and feedback
    acc, paid = defaultdict(int), {}
    for p in R["payment"]:
        chk(p["order_id"] in ORD and p["amount"] > 0 and p["payment_method"] in PAYMENT_METHODS, "payment fk/enum")
        chk((p["payment_method"] == "card") == (p["card_last_4"] is not None) and (p["card_last_4"] is None or len(p["card_last_4"]) == 4), "card_last_4")
        chk((p["status"] == "declined") == (p["decline_reason"] is not None), "decline_reason")
        chk(p["status"] in ("pending", "accepted", "declined", "refunded") and p["payment_date"] <= NOW, "payment status/date")
        chk(p["payment_date"] >= ORD[p["order_id"]]["date_placed"], "payment before order")
        if p["status"] == "accepted":
            acc[p["order_id"]] += 1
        if p["status"] in ("accepted", "refunded"):
            paid[p["order_id"]] = p["status"]
    chk(all(v == 1 for v in acc.values()), "more than one accepted payment")
    chk(set(ORD) == {p["order_id"] for p in R["payment"]}, "order without payment")
    for o in R["orders"]:
        if o["order_id"] not in paid:
            chk(o["shipping_status"] == "pending", "unpaid order shipped")
    for f in R["feedback"]:
        o = ORD[f["order_id"]]
        chk(paid.get(f["order_id"]) in ("accepted", "refunded") and o["shipping_status"] == "delivered", "feedback on unpaid/undelivered order")
        chk(1 <= f["rating"] <= 5 and o["delivery_date"] <= f["feedback_date"] <= TODAY, "feedback rating/date")
    chk(len({f["order_id"] for f in R["feedback"]}) == len(R["feedback"]), "dup feedback")

    # ---- profile rules (invisible to the database, so checked here)
    n_ord, n_bid, n_off, n_watch = (Counter(r["buyer_id"] for r in R[t]) for t in ("orders", "bid", "offer", "watches"))
    lo_hi = {"frequent": (6, 10), "regular": (2, 3), "one_time": (1, 1)}
    losing = set()
    for u in users:
        p, i = u.get("buyer_profile"), u["user_id"]
        if p in lo_hi:
            chk(lo_hi[p][0] <= n_ord[i] <= lo_hi[p][1], f"{p} buyer {i} has {n_ord[i]} orders")
        elif p:
            chk(n_ord[i] == 0, f"{p} buyer {i} has orders")
        if p in ("watcher_only", "inactive"):
            chk(n_bid[i] == 0 and n_off[i] == 0, f"{p} buyer {i} bids/offers")
        if p == "inactive":
            chk(n_watch[i] == 0, f"inactive buyer {i} watches")
        if p == "losing_bidder":
            losing.add(i)
            chk(n_bid[i] >= 1, f"losing bidder {i} never bid")
    chk(all(not (o["buyer_id"] in losing and o["status"] == "accepted") for o in R["offer"]), "a losing bidder has an accepted offer")
    new_ids = {u["user_id"] for u in users if u.get("seller_profile") == "new"}
    chk(all(LST[o["listing_id"]]["seller_id"] not in new_ids for o in R["orders"]), "order on a New seller's listing")
    chk(all(l["status"] != "sold" for l in R["listing"] if l["seller_id"] in new_ids), "New seller has a sold listing")
    ratings = defaultdict(list)
    for f in R["feedback"]:
        ratings[LST[ORD[f["order_id"]]["listing_id"]]["seller_id"]].append(f["rating"])
    for u in users:
        if u.get("seller_profile") == "problem":
            rs = ratings[u["user_id"]]
            chk(rs and sum(rs) / len(rs) <= 2.5, f"Problem seller {u['user_id']} rating {rs}")
        if u.get("seller_profile") == "new":
            chk(not ratings[u["user_id"]], "New seller has feedback")
    # join_date strictly before each user's first activity
    first = {}
    def note(i, d):
        first[i] = min(d, first.get(i, d))
    for l in R["listing"]:  note(l["seller_id"], l["start_date"])
    for b in R["bid"]:      note(b["buyer_id"], b["bid_time"].date())
    for o in R["offer"]:    note(o["buyer_id"], o["offer_time"].date())
    for o in R["orders"]:   note(o["buyer_id"], o["date_placed"].date())
    for w in R["watches"]:  note(w["buyer_id"], w["date_added"])
    for i, d in first.items():
        chk(U[i]["join_date"] < d, f"user {i} joined on/after first activity")
    if bad:
        raise RuntimeError("VALIDATION FAILED:\n  " + "\n  ".join(sorted(set(bad))[:40]))

def write_sql(path, R, edge_lines):
    """data.sql: PRAGMA, BEGIN, one multi-row INSERT per table, offer UPDATEs, COMMIT."""
    sizes = {}
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("PRAGMA foreign_keys = ON;\nBEGIN TRANSACTION;\n\n")
        f.write(f"-- Synthetic data generated by generate_data.py (seed {SEED}); reference date {TODAY}.\n")
        f.write("-- EDGE CASE INDEX (each row below also carries a trailing '-- EDGE CASE' comment):\n")
        for line in edge_lines:
            f.write(f"--   {line}\n")
        f.write("\n")
        for table in INSERT_ORDER:
            cols, rows = COLUMNS[table], R[table]
            f.write(f"-- {table}: {len(rows)} rows\n")
            parts = [f"INSERT INTO {table} ({', '.join(cols)}) VALUES"]
            for i, row in enumerate(rows):
                vals = dict(row)
                if table == "offer" and row["status"] == "countered":   # inserted as pending, UPDATEd below
                    vals["status"], vals["counter_offer_id"] = "pending", None
                end = ";" if i == len(rows) - 1 else ","
                line = "  (" + ", ".join(sql_val(vals[c]) for c in cols) + ")" + end
                if row.get("_edge"):
                    line += "  -- EDGE CASE: " + "; ".join(row["_edge"])
                parts.append(line)
            text = "\n".join(parts) + "\n\n"
            sizes[table] = len(text.encode("utf-8"))
            f.write(text)
            if table == "offer":
                ups = [r for r in rows if r["status"] == "countered"]
                f.write(f"-- offer chains: {len(ups)} originals updated from 'pending' to 'countered'\n")
                for r in ups:
                    f.write(f"UPDATE offer SET status = 'countered', counter_offer_id = {r['counter_offer_id']} WHERE offer_id = {r['offer_id']};\n")
                f.write("\n")
        f.write("COMMIT;\n")
    return sizes

def ident(table, o):
    if table in ("users", "seller", "buyer"):                         return f"user_id {o['user_id']}"
    if table in ("listing", "auction", "buy_now", "allow_offers"):    return f"listing_id {o['listing_id']}"
    if table == "offer":    return f"offer_id {o['offer_id']}"
    if table == "orders":   return f"order_id {o['order_id']}"
    if table == "payment":  return f"payment_id {o['payment_id']}"
    if table == "feedback": return f"feedback_id {o['feedback_id']}"
    if table == "bid":      return f"listing_id {o['listing']['listing_id']} bid_number {o['bid_number']}"
    return "?"

# =============================================================================
# 12. SUMMARY PRINT-OUT
# =============================================================================
def summary(R, users, buyers, sellers, listings, bids, offers, orders, payments, feedback, slots, sizes):
    pct = lambda a, b: f"{100.0 * a / b:5.1f}%" if b else "  n/a"
    print("\n=== ROW COUNTS ===")
    for t in INSERT_ORDER:
        print(f"  {t:15s}{len(R[t]):6d}   ({sizes[t] / 1024:7.1f} KB statement)")
    print(f"  {'offer UPDATEs':15s}{sum(1 for r in offers if r['counter']):6d}")
    print("\n=== USERS ===")
    print("  types:", dict(Counter(u["type"] for u in users)), "| buyers:", len(buyers), "| sellers:", len(sellers))
    print("  country:", {c: pct(n, len(users)) for c, n in Counter(u["country"] for u in users).most_common()})
    print("  buyer profiles:", dict(Counter(b["buyer_profile"] for b in buyers)))
    print("  seller profiles:", dict(Counter(s["seller_profile"] for s in sellers)))
    print("  saved_payment NULL:", pct(sum(1 for b in buyers if b["buyer"]["saved_payment"] is None), len(buyers)),
          "| saved mix:", dict(Counter(b["buyer"]["saved_payment"] for b in buyers if b["buyer"]["saved_payment"])))
    oc = defaultdict(list)
    for o in orders:
        oc[o["buyer"]["uid"]].append(o)
    for p in ("frequent", "regular", "one_time", "losing_bidder", "watcher_only", "inactive"):
        ns = [len(oc.get(b["uid"], [])) for b in buyers if b["buyer_profile"] == p]
        print(f"  orders/buyer [{p:13s}] min {min(ns)} max {max(ns)} total {sum(ns)}")
    jm = lambda grp: sorted(u["join_date"] for u in grp)[len(grp) // 2]
    print("  median join_date: frequent buyers", jm([b for b in buyers if b["buyer_profile"] == "frequent"]),
          "| power sellers", jm([s for s in sellers if s["seller_profile"] == "power"]),
          "| new sellers", jm([s for s in sellers if s["seller_profile"] == "new"]), "| all", jm(users))
    print("\n=== LISTINGS ===")
    print("  category:", dict(Counter(L["category"] for L in listings)))
    print("  type x status:", dict(Counter((L["type"], L["status"]) for L in listings)))
    print("  new share by category:", {c: pct(sum(1 for L in listings if L["category"] == c and L["item_condition"] == "new"),
                                              sum(1 for L in listings if L["category"] == c)) for c in CATEGORIES})
    print("  free shipping:", pct(sum(1 for L in listings if L["shipping_rate"] == 0), len(listings)))
    print("  allow_offers:", sum(1 for L in listings if L["allow_offers"]), "| Fashion share:",
          pct(sum(1 for L in listings if L["allow_offers"] and L["category"] == "Fashion"), sum(1 for L in listings if L["allow_offers"])))
    print("  listings per seller profile:", {p: sum(1 for L in listings if L["seller"]["seller_profile"] == p) for p in SELLER_PROFILE_COUNTS})
    auctions = [L for L in listings if L["type"] == "auction"]
    nb = Counter(("0" if L["n_bids"] == 0 else "1-8" if L["n_bids"] <= 8 else "9-19" if L["n_bids"] < 20 else "20-30") for L in auctions)
    print("\n=== AUCTIONS ===")
    print("  bids per auction:", {k: f"{nb[k]} ({pct(nb[k], len(auctions)).strip()})" for k in ("0", "1-8", "9-19", "20-30")},
          "| total bids", len(bids), "| mean", round(len(bids) / len(auctions), 1))
    mult = [L["final_price"] / L["price"] for L in auctions if L["final_price"]]
    print("  sold final/start multiple: min %.2f median %.2f max %.2f | share within 1.2-2.5x: %s" %
          (min(mult), sorted(mult)[len(mult) // 2], max(mult), pct(sum(1 for m in mult if 1.2 <= m <= 2.5), len(mult)).strip()))
    print("  reserve NULL:", pct(sum(1 for L in auctions if L["reserve"] is None), len(auctions)),
          "| reserve not met (ended w/ bids):", sum(1 for L in auctions if L["status"] == "ended" and L["bids"]),
          "| withdrawn with bids:", sum(1 for L in auctions if L["status"] == "withdrawn" and L["bids"]))
    print("\n=== OFFERS ===")
    cts = {id(r["counter"]) for r in offers if r["counter"]}
    hs = [r for r in offers if id(r) not in cts]
    def clen(r):
        n = 1
        while r["counter"]:
            r, n = r["counter"], n + 1
        return n
    print("  rows:", len(offers), "| chains/conversations:", len(hs), "| chain lengths:", dict(sorted(Counter(clen(h) for h in hs).items())))
    fin = Counter()
    for h in hs:
        while h["counter"]:
            h = h["counter"]
        fin[h["status"]] += 1
    print("  final outcomes:", dict(fin), "| countered rows:", sum(1 for r in offers if r["counter"]),
          "| offers/allow_offers listing (avg):", round(len(offers) / sum(1 for L in listings if L["allow_offers"]), 2))
    print("\n=== ORDERS / SHIPPING / PAYMENTS ===")
    print("  orders:", len(orders), "| source:", dict(Counter(s["source"] for s in slots)),
          "| listings sold by status:", dict(Counter(o["listing"]["status"] for o in orders)))
    same = sum(1 for o in orders if o["buyer"]["country"] == o["seller"]["country"])
    print("  same-country:", pct(same, len(orders)), "| gift addresses:", pct(sum(1 for o in orders if o["gift"]), len(orders)),
          "| with US:", sum(1 for o in orders if "United States" in (o["buyer"]["country"], o["seller"]["country"])))
    print("  shipping_status:", dict(Counter(o["shipping_status"] for o in orders)))
    by_prof = defaultdict(int)
    for o in orders:
        by_prof[o["seller"]["seller_profile"]] += 1
    print("  orders by seller profile:", {k: pct(v, len(orders)).strip() for k, v in sorted(by_prof.items(), key=lambda kv: -kv[1])})
    for p in ("power", "regular", "occasional", "problem"):
        lag = [(o["dispatch_date"] - o["date_placed"].date()).days for o in orders if o["seller"]["seller_profile"] == p and o["dispatch_date"]]
        if lag:
            print(f"  dispatch lag days [{p:10s}] mean {sum(lag) / len(lag):4.1f}  min {min(lag)}  max {max(lag)}")
    print("  payment outcomes (per order):", dict(Counter(o["pay_outcome"] for o in orders)))
    print("  payment rows:", len(payments), "| methods:", {m: pct(n, len(payments)).strip() for m, n in Counter(p["payment_method"] for p in payments).most_common()})
    print("  decline reasons:", dict(Counter(p["decline_reason"] for p in payments if p["decline_reason"])))
    print("\n=== FEEDBACK ===")
    elig = [o for o in orders if o["pay_final"] in ("accepted", "refunded") and o["shipping_status"] == "delivered"]
    print("  feedback:", len(feedback), "of", len(elig), "delivered+paid orders (", pct(len(feedback), len(elig)).strip(), ") | with comment:",
          pct(sum(1 for f in feedback if f["comment"]), len(feedback)).strip())
    for p in ("power", "regular", "occasional", "problem", "new"):
        rs = [f["rating"] for f in feedback if f["order"]["seller"]["seller_profile"] == p]
        print(f"  rating [{p:10s}] n={len(rs):3d} mean {sum(rs) / len(rs):.2f}" if rs else f"  rating [{p:10s}] n=  0 (stars NULL)")
    print("  sellers with no feedback (stars NULL):", len(sellers) - len({f["order"]["seller"]["uid"] for f in feedback}))

# =============================================================================
# 13. MAIN
# =============================================================================
def main():
    random.seed(SEED)
    Faker.seed(SEED)
    for loc in LOCALE_COUNTRY:
        fakers[loc] = Faker(loc)

    users = build_users()
    buyers = assign_buyer_profiles(users)
    sellers = assign_seller_profiles(users)
    listings = build_listings(sellers)
    slots = plan_order_slots(listings)
    assign_buyers(slots, buyers)
    bids = build_auctions_and_bids(listings, slots, buyers)
    offers = build_offers(listings, slots, buyers)     # (also timestamps the order slots)
    orders = build_orders(slots)
    payments, plant11 = build_payments(orders)
    # EDGE 17: force one Power-seller order (accepted first time, old) to dispatch on the day it was placed
    cand = [o for o in orders if o["seller"]["seller_profile"] == "power" and o["pay_outcome"] == "first"
            and o["date_placed"] <= NOW - days(20)]
    random.choice(cand)["same_day"] = True
    apply_shipping(orders)
    feedback = build_feedback(orders)
    watches = build_watches(buyers, listings)
    backfill_join_dates(users, listings, bids, offers, orders, watches)
    annotate_edge_cases(users, listings, offers, orders, payments, feedback, slots)

    R = make_rows(users, listings, bids, offers, orders, payments, feedback, watches)
    validate(R, users, listings, orders, offers, slots)

    edge_lines = []
    for case in sorted(EDGE_NAMES):
        found = [(t, o) for c, t, o in EDGE_LOG if c == case]
        ids = ", ".join(f"{t} {ident(t, o)}" for t, o in found[:6]) + (" ..." if len(found) > 6 else "")
        edge_lines.append(f"#{case:<2d} {EDGE_NAMES[case]}: {ids}")
    sizes = write_sql(OUTPUT_FILE, R, edge_lines)

    summary(R, users, buyers, sellers, listings, bids, offers, orders, payments, feedback, slots, sizes)
    print("\n=== EDGE CASES (all 21 present; also tagged inside data.sql) ===")
    for line in edge_lines:
        print("  " + line)
    print(f"\nWrote {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
