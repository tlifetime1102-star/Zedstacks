# ZedStacks — Full MVP starter

A multi-account business management MVP for Zambian small businesses, built with Flask and SQLite by default.

## Included
- Business registration and sign-in with hashed passwords
- Separate business data by account
- Sales and expense records in ZMW
- Inventory with low-stock thresholds
- Customer directory (Business plan gate)
- Reports and CSV export
- Business assistant with a local summary mode and optional OpenAI API integration
- Seller plans initially set to Starter K60, Business K90, Enterprise K150; administrator can update prices in the admin dashboard
- Owner/admin overview gated by `ADMIN_EMAIL`

## Run locally
Requires Python 3.10+.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set a long random `SECRET_KEY`, then run:

```bash
python app.py
```

Open http://127.0.0.1:5000

## Important before public launch
This is an MVP codebase, not a fully audited production service.
1. Set a strong `SECRET_KEY`; never deploy with the example/default value.
2. Use PostgreSQL (set `DATABASE_URL`) for hosted multi-user production.
3. Set `COOKIE_SECURE=1` behind HTTPS.
4. Add email verification, password reset, backups, monitoring, rate limiting and a privacy policy.
5. Payment processing is NOT integrated. The plan buttons do not charge users or activate paid plans. Connect a supported payment provider and verify signed payment webhooks server-side before enabling paid access.
6. The optional AI integration requires your own `OPENAI_API_KEY`; without it, the assistant provides a local business summary, not generative AI.
7. Multiple staff accounts, automated workflows, accounting/tax filing, invoicing, mobile money collection and offline sync are not implemented yet.
8. Have a qualified developer/security reviewer test the app before handling real customer or financial data.

## Subscription configuration
Prices are configured in `app.py`:
- Starter: K60/month
- Business: K90/month
- Enterprise: K150/month

## Admin access
Set `ADMIN_EMAIL` to the exact email address of your account in `.env`. Sign in with that account and visit `/admin`.

## Database
SQLite is created automatically for local testing. Keep backups of `zedstacks.db`. For production, use managed PostgreSQL and a proper migration workflow.


Product pictures: sellers can upload up to five JPG, PNG, WEBP or GIF images when adding a product, and remove pictures from the inventory list. Uploaded images are stored in `static/uploads/products`. Ensure this directory is writable and persistent on your hosting provider.

## Public marketplace
- Public `/market` page for browsing in-stock seller products without signing in.
- Search products, descriptions and business names; filter by product category.
- Product detail pages show available photos, price, stock, description and seller business details.
- Customers can contact sellers using an email enquiry link. ZedStacks does not process customer payments or orders yet.
- Sellers can add a product description and category alongside up to five product photos.
- Existing SQLite databases are given the new product description/category columns automatically at startup.


## Seller subscription plan limits

- Starter: K60 per 30 days; maximum 20 products and 3 pictures per product. Includes sales/expense recording, basic inventory and basic reports.
- Business: K90 per 30 days; maximum 100 products and 5 pictures per product. Adds customer management, business assistant, daily/weekly/monthly report summaries and higher marketplace placement.
- Enterprise: K150 per 30 days; unlimited products and 10 pictures per product. Adds detailed CSV export and highest marketplace placement. Multiple staff accounts are marked coming soon and are not enabled.
- Buyers can register and browse without a subscription.
- Seller subscriptions are activated manually by an administrator after payment verification. Activation lasts 30 days. The app does not yet process online payments.
- Product count and picture limits are enforced by the application. Expired/inactive sellers cannot add products and their listings are hidden from the public marketplace.


## Customer Information Access add-on
Sellers must have an active base subscription and pay an additional K30 per 30 days for access to the Customers directory. Requesting the add-on does not activate it. The platform administrator must verify the separate K30 payment and activate it in the Admin dashboard. The Customers route checks both the main subscription and add-on status on every request. Deactivating or expiring the main subscription also locks the customer add-on. Online payment processing is not connected; activation is manual.


## Seller public contact details
- Seller registration collects a public business phone number (required), with optional WhatsApp number and business location.
- Sellers can update these details from the Seller contact details page after signing in.
- Product pages show seller email, phone, WhatsApp link, business location and preferred contact hours when supplied.
- These are public business contact details, separate from the paid customer-information add-on. Sellers should only publish business contact details they consent to share.
- Existing databases receive the new seller profile columns automatically at startup.


## Sale records and buyer identity
- Every seller can record the product purchased, quantity, total paid, payment method, and automatically captured transaction date/time.
- Buyer name, phone and email fields are collected and saved only when the seller's separate K30 customer-information add-on is active.
- Buyer identity columns are shown in the seller's sales records only while that add-on is active; otherwise only purchase details and transaction time are shown.
- This MVP records sales entered by the seller. It does not yet automatically create sale records from an online checkout or verify buyer payments.


## Administrator price controls
The administrator dashboard includes editable seller subscription prices for Starter, Business and Enterprise. Updated prices are saved in the database and used for new payment submissions. Existing approved subscriptions keep their original activation dates. Advertising package prices remain separately configurable.

## Web server
For a hosted deployment, use the included `Procfile` command (`gunicorn app:app --bind 0.0.0.0:$PORT`) and configure `SECRET_KEY`, `ADMIN_EMAIL`, `DATABASE_URL`, and `COOKIE_SECURE=1` in the hosting environment. Use managed PostgreSQL and persistent object storage for uploaded images before a public production launch.
