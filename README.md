# ZedStacks — Business Management + Marketplace MVP

A Flask application for Zambian small businesses. It includes a business-management workspace and a shared public marketplace with individual seller-owned listings and orders.

## Included features

### Business management
- Business registration and sign-in with hashed passwords
- Separate sales, expenses, inventory and customer records per account
- Low-stock thresholds, reports and CSV export
- Optional AI assistant integration (requires your own API key)

### Marketplace
- Public marketplace for customers to browse seller products
- Seller workspace to publish/hide products
- Shared stock: marketplace orders reduce the same product quantity used by Management inventory
- Customer order form with name, phone, optional email, delivery location and instructions
- Required customer consent before order details are shared with the seller
- Order-number and phone verification for customer correction/cancellation requests, routed to the seller
- Seller order list restricted to that seller's own orders
- Starter sellers see order summaries but not customer contact/delivery details
- Business and Enterprise sellers with active subscription status can view buyer details
- Sensitive-detail access is logged when a qualifying seller opens their orders list

### Admin
- Admin dashboard gated by `ADMIN_EMAIL`
- Change plan names, monthly ZMW prices and feature descriptions
- Suspend/reactivate account subscription access
- Admin changes to prices affect the displayed prices; payment collection is not integrated

## Default plans

- Starter: K30/month
- Business: K60/month
- Enterprise: K100/month

The admin dashboard can change these prices and features. Business and Enterprise are treated as the premium tiers for viewing buyer contact and delivery details.

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Set a long random `SECRET_KEY` and your admin email in `.env`, then run:

```bash
python app.py
```

Open http://127.0.0.1:5000

## Admin access

Set `ADMIN_EMAIL` to the exact email address of the administrator account in `.env`. Sign in using that account and visit `/admin`.

## Important limitations before launch

1. **Payments are not integrated.** Marketplace orders are order requests only. No card or mobile-money payment is taken, and no automatic seller payout occurs. Sellers must arrange payment and fulfilment separately.
2. **Subscription billing is not integrated.** Selecting a paid plan does not charge a customer or automatically activate a paid plan. Admin can manually suspend/reactivate subscription access. Connect a payment provider and verify signed server-side payment webhooks before using paid access commercially.
3. Customer order data is sensitive. This MVP includes consent, seller ownership checks, plan-based masking and an access log, but it has not undergone an independent privacy/security audit. Add a published privacy policy, customer data correction/deletion workflow, retention rules and secure operational procedures before public launch.
4. Product images use optional image URLs. There is no managed image upload/storage service yet.
5. Order placement reduces stock immediately. Customer cancellation requests are sent to the seller for manual handling; automatic cancellation, refunds and stock restoration are not implemented.
6. Set a strong `SECRET_KEY`; never deploy with the example/default value.
7. Use managed PostgreSQL for hosted production and a proper migration workflow. The app includes a small additive migration for the earlier SQLite MVP schema.
8. Set `COOKIE_SECURE=1` behind HTTPS.
9. Add email verification, password reset, backups, monitoring, rate limiting, error reporting and a security review.
10. Optional live AI requires your own `OPENAI_API_KEY`; without it, the assistant provides a local business summary, not generative AI.
11. Multi-staff accounts, automatic fulfilment/shipping, online payments, invoices, mobile-money collection and offline sync are not implemented.

## Environment variables

- `SECRET_KEY`: required strong random Flask secret
- `DATABASE_URL`: database URL (SQLite default for local testing)
- `ADMIN_EMAIL`: email address allowed into `/admin`
- `COOKIE_SECURE`: set to `1` when served over HTTPS
- `OPENAI_API_KEY`: optional key for the live assistant
- `OPENAI_MODEL`: optional model name (defaults in code)

## Deployment

Use a Python-capable host such as Render or another managed hosting provider. Configure environment variables, attach a persistent PostgreSQL database, and use the `gunicorn` start command:

```bash
gunicorn app:app
```

Do not publish the app with the development secret or debug mode enabled.
