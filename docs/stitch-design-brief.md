# BidCa: Stitch design brief (for agy)

**Stitch project:** `4326042114410675597` ("BidCa — Full Page Designs")
**Design system:** `assets/798698394493244143` ("BidCa Swiss"). Pass it as `designSystem` on **every** `generate_screen_from_text` call so all screens match.

## Your job

Using the Stitch MCP tools, generate **every screen listed below** in that project. Desktop (`DESKTOP`) for all of them, plus the three `MOBILE` screens at the end.

- One `generate_screen_from_text` call per screen, with a detailed prompt built from the page description below. Include realistic content (BC cities, CAD prices, real-looking items such as "Trek Marlin 7 Mountain Bike – Size L", "2018 Toyota RAV4 XLE", "Rolex Submariner 116610LN").
- Every desktop screen shares the same **navbar** (logo "BidCa": red "Bid", black "Ca"; search bar; links Browse / Watchlist / Dashboard; red "Sell an Item" button; notifications bell; avatar menu) and the same **footer** (columns Marketplace / Help: How It Works, Safety Tips, Contact Us / Legal: Terms, Privacy; "BC residents only"; © BidCa.ca; "Built by CLS Idea").
- Do NOT retry a generation that times out. Poll with `get_screen` / `list_screens` instead (generation takes minutes).
- After all screens exist, call `list_screens` and confirm every page below is present. Generate any that are missing.
- Do not delete or edit anything outside this project. Do not touch any other Stitch project.
- When done, print a final list: `<page name> -> <screen id>` for every screen, and flag any that failed.

## Style (already in the design system, repeat briefly in prompts)

Swiss, high-contrast. Black #1A1A1A on white/#FAFAFA, urgent red #E31B23 for primary actions, countdowns and live states. Near-square corners, no shadows, 1px grey borders and grid lines, cardless where possible. Bold tight headings (H1 uppercase). Tiny uppercase wide-tracked grey labels. Prices, bids and timers in monospace tabular numerals. Large imagery, generous spacing.

## Domain facts

- Auction marketplace **for British Columbia residents only** (BC postal code required at sign-up).
- Listing types: Auction, Auction + Buy It Now, Buy It Now only. Optional reserve price ("Reserve not met" / "Reserve met" badge). Optional Best Offer. Proxy bidding (user enters a max bid; system bids for them). Bid increments step with price.
- Categories: Electronics, Vehicles, Collectibles & Art, Fashion, Home & Garden, Sports & Outdoors, Toys & Games, Books & Media, Jewelry & Watches, Musical Instruments, Tools & Equipment, Other.
- Condition: New, Like New, Good, Fair, For Parts. Durations 1/3/5/7/10 days. Shipping cost + "ships from" city, or local pickup.
- Sellers have a rating (positive %, count of ratings) and a "Verified" badge after ID verification.
- Real-time: live bid updates, "You've been outbid" alerts, countdown timers.

## Screens to generate (desktop)

### Existing pages (redesign)
1. **Home**: hero (huge uppercase headline "BC'S AUCTION HOUSE", search, Browse + Sell CTAs), category grid (12 categories), "Ending Soon" row with red countdowns, "Featured / Most Bid" grid, how-it-works strip (List → Bid → Win), trust strip (BC only, verified sellers, secure).
2. **Login**: email, password, show/hide, "Forgot password?" link, Sign in, link to Register. Split layout with brand panel.
3. **Register**: full name, email, password + strength, city (BC city select), BC postal code (validated, e.g. V6B 1A1), accept Terms & Privacy, Create account.
4. **Browse Auctions**: left filter rail (category + subcategory, price range, condition, listing type, city, "ending within"), sort (Ending soonest, Newly listed, Price low/high, Most bids), result count, grid of listing cards (image, title, current bid in mono, bid count, countdown, BIN price if any, city, watch heart), pagination, "Save this search" button.
5. **Auction Detail**: image gallery (main + thumbnails), title, condition, category breadcrumb; bid panel (current bid, reserve status, bid count, large red countdown, "Enter max bid" with min next bid hint, Place Bid; Buy It Now button; Make an Offer; Watch); shipping/pickup; seller card (name, verified badge, rating %, member since, View profile); description; bid history table (masked bidder, amount, time); similar items row; Report listing link.
6. **User Profile (public)**: avatar, name, city, verified badge, member since, rating breakdown (positive/neutral/negative), active listings grid, feedback list.
7. **Buyer Dashboard**: tabs Active Bids (winning/outbid status), Won, Purchases, Offers I've made; stat tiles (active bids, won, watching); notifications panel.
8. **Seller Dashboard**: stat tiles (active listings, sold, total sales CAD, avg sale price, rating); tabs Active / Sold / Unsold (with Relist) / Pending approval / Offers received; per-listing row with bids, watchers, views, time left, Edit button.
9. **Watchlist**: grid/list of watched items with countdown, current bid, quick bid, remove.
10. **Create Listing**: multi-step (1 Photos with drag-drop upload up to 10, 2 Details: title, category/subcategory, condition, description, 3 Pricing: listing type, starting bid, reserve, BIN, accept offers, duration, 4 Shipping & location, 5 Review & publish) with progress bar and live preview card.
11. **Verification**: explain why to verify (Verified badge), upload government ID front/back + selfie, status states (Not started / Pending review / Verified / Rejected with reason).
12. **Admin Panel**: sidebar (Overview, Listings, Users, Verifications, Reports); overview stat tiles (GMV, platform revenue, users, active listings, pending reports, pending verifications); listings moderation table with approve/reject; users table with suspend/ban; verification review with document preview and approve/reject; reports queue.

### New pages (do not exist yet)
13. **Forgot Password**: email field, send reset link, confirmation state.
14. **Reset Password**: new password + confirm, strength meter, success state.
15. **Edit Listing**: same form as Create Listing pre-filled, with notes that price/type can't change once bids exist; Save / Cancel / End listing early.
16. **Offers (seller)**: list of offers received per listing (buyer, amount vs. BIN, expires in), Accept / Counter / Decline; offers made (buyer view) with status.
17. **Saved Searches**: list of saved searches (query + filters summary, new-match count, email alerts toggle), run / delete.
18. **Notifications**: full list (outbid, won, sold, offer received/accepted, listing approved, verification result), unread styling, mark all read.
19. **Leave Feedback**: page/modal after a completed transaction: item summary, Positive/Neutral/Negative choice, comment, submit.
20. **Checkout / Payment Summary**: after winning or Buy It Now: item, winning price, shipping, fees, total CAD, pickup vs shipping choice, contact seller, "Pay" CTA (payment provider TBD).
21. **How It Works**: buying steps, selling steps, proxy bidding explained with example, fees table, FAQ accordion.
22. **Safety Tips**: meeting in public places, verified sellers, avoid off-platform payment, reporting, scam red flags.
23. **Contact Us**: contact form (name, email, topic, message), support email, response time, FAQ links.
24. **Terms of Service**: long legal text layout with sticky table of contents, last updated date.
25. **Privacy Policy**: same layout as Terms (PIPEDA / BC PIPA mention, ID document handling).
26. **404 Not Found**: big "404", "This lot doesn't exist", search + back home.

### Mobile (`MOBILE`)
27. **Home (mobile)**
28. **Browse Auctions (mobile)**: filters in a bottom sheet
29. **Auction Detail (mobile)**: sticky bottom bid bar
