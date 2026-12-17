import os, csv, io
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, redirect, url_for, request, flash, Response, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm, CSRFProtect
from wtforms import StringField, PasswordField, SubmitField, DecimalField, IntegerField, SelectField, DateField
from wtforms.validators import DataRequired, Email, Length, EqualTo, NumberRange, Optional
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "CHANGE-THIS-SECRET-KEY-BEFORE-DEPLOYMENT")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///zedstacks.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "0") == "1"
db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to continue."

PLANS = {
    "starter": {"name": "Starter", "price": 30, "features": ["Sales recording", "Expense tracking", "Basic inventory", "Marketplace storefront and orders"]},
    "business": {"name": "Business", "price": 60, "features": ["Everything in Starter", "AI business assistant", "Customer management", "Monthly reports", "View buyer contact and delivery details"]},
    "enterprise": {"name": "Enterprise", "price": 100, "features": ["Everything in Business", "Advanced analytics", "Priority support (planned)", "View buyer contact and delivery details"]},
}

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    business_name = db.Column(db.String(120), nullable=False)
    owner_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    plan = db.Column(db.String(20), default="starter", nullable=False)
    role = db.Column(db.String(20), default="business", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    subscription_active = db.Column(db.Boolean, default=True, nullable=False)
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    description = db.Column(db.String(180), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    payment_method = db.Column(db.String(40), default="Cash")
    sold_on = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(180), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    spent_on = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(140), nullable=False)
    selling_price = db.Column(db.Numeric(12,2), nullable=False)
    quantity = db.Column(db.Integer, default=0)
    low_stock_at = db.Column(db.Integer, default=5)
    description = db.Column(db.Text, default="")
    image_url = db.Column(db.String(500), default="")
    marketplace_active = db.Column(db.Boolean, default=False, nullable=False)
    user = db.relationship("User", foreign_keys=[user_id], viewonly=True)

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(140), nullable=False)
    phone = db.Column(db.String(40), default="")
    email = db.Column(db.String(180), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class MarketplaceOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    seller_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product_name = db.Column(db.String(140), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(12,2), nullable=False)
    total = db.Column(db.Numeric(12,2), nullable=False)
    buyer_name = db.Column(db.String(140), nullable=False)
    buyer_phone = db.Column(db.String(40), nullable=False)
    buyer_email = db.Column(db.String(180), default="")
    delivery_address = db.Column(db.Text, nullable=False)
    delivery_instructions = db.Column(db.Text, default="")
    consent_given = db.Column(db.Boolean, default=False, nullable=False)
    status = db.Column(db.String(30), default="New", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class OrderAccessLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("marketplace_order.id"), nullable=False)
    seller_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    accessed_at = db.Column(db.DateTime, default=datetime.utcnow)

class OrderChangeRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("marketplace_order.id"), nullable=False)
    seller_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    request_type = db.Column(db.String(30), nullable=False)
    message = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class PlanSetting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    plan_key = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(40), nullable=False)
    price = db.Column(db.Numeric(10,2), nullable=False)
    features_text = db.Column(db.Text, nullable=False)

class RegisterForm(FlaskForm):
    owner_name = StringField("Your name", validators=[DataRequired(), Length(max=120)])
    business_name = StringField("Business name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=180)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=10)])
    confirm = PasswordField("Confirm password", validators=[DataRequired(), EqualTo("password")])
    submit = SubmitField("Create account")

class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign in")

class SaleForm(FlaskForm):
    description = StringField("Description", validators=[DataRequired(), Length(max=180)])
    amount = DecimalField("Amount (ZMW)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    payment_method = SelectField("Payment method", choices=[("Cash","Cash"),("Mobile Money","Mobile Money"),("Bank transfer","Bank transfer"),("Other","Other")])
    sold_on = DateField("Date", default=date.today, validators=[DataRequired()])
    submit = SubmitField("Save sale")

class ExpenseForm(FlaskForm):
    category = SelectField("Category", choices=[("Stock purchase","Stock purchase"),("Transport","Transport"),("Rent","Rent"),("Utilities","Utilities"),("Salaries","Salaries"),("Marketing","Marketing"),("Other","Other")])
    description = StringField("Description", validators=[DataRequired(), Length(max=180)])
    amount = DecimalField("Amount (ZMW)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    spent_on = DateField("Date", default=date.today, validators=[DataRequired()])
    submit = SubmitField("Save expense")

class ProductForm(FlaskForm):
    name = StringField("Product name", validators=[DataRequired(), Length(max=140)])
    selling_price = DecimalField("Selling price (ZMW)", validators=[DataRequired(), NumberRange(min=0)], places=2)
    quantity = IntegerField("Quantity in stock", validators=[DataRequired(), NumberRange(min=0)])
    low_stock_at = IntegerField("Low-stock alert threshold", default=5, validators=[DataRequired(), NumberRange(min=0)])
    submit = SubmitField("Save product")

class MarketplaceProductForm(FlaskForm):
    name = StringField("Product name", validators=[DataRequired(), Length(max=140)])
    description = StringField("Description", validators=[Optional(), Length(max=1000)])
    selling_price = DecimalField("Price (ZMW)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    quantity = IntegerField("Stock quantity", validators=[DataRequired(), NumberRange(min=0)])
    image_url = StringField("Product image URL (optional)", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Publish product")

class CustomerForm(FlaskForm):
    name = StringField("Customer name", validators=[DataRequired(), Length(max=140)])
    phone = StringField("Phone", validators=[Optional(), Length(max=40)])
    email = StringField("Email", validators=[Optional(), Length(max=180)])
    submit = SubmitField("Save customer")

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def plan_required(minimum):
    order = {"starter": 1, "business": 2, "enterprise": 3}
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if order.get(current_user.plan, 1) < order[minimum]:
                flash(f"This feature requires the {PLANS[minimum]['name']} plan or higher.", "warning")
                return redirect(url_for("plans"))
            return fn(*args, **kwargs)
        return wrapped
    return decorator

def totals(user_id):
    sales = db.session.query(db.func.coalesce(db.func.sum(Sale.amount), 0)).filter_by(user_id=user_id).scalar()
    expenses = db.session.query(db.func.coalesce(db.func.sum(Expense.amount), 0)).filter_by(user_id=user_id).scalar()
    return float(sales), float(expenses), float(sales-expenses)

def get_plans():
    result = {k: dict(v) for k, v in PLANS.items()}
    for setting in PlanSetting.query.all():
        if setting.plan_key in result:
            result[setting.plan_key] = {
                "name": setting.name,
                "price": float(setting.price),
                "features": [line.strip() for line in setting.features_text.splitlines() if line.strip()]
            }
    return result

def active_subscription_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user.subscription_active:
            flash("An active subscription is required to manage marketplace products and stock.", "warning")
            return redirect(url_for("plans"))
        return fn(*args, **kwargs)
    return wrapped

@app.context_processor
def inject_globals():
    return {"PLANS": get_plans(), "current_year": datetime.now().year}

@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("landing.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.lower().strip()
        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "danger")
        else:
            user = User(owner_name=form.owner_name.data.strip(), business_name=form.business_name.data.strip(), email=email)
            user.set_password(form.password.data)
            db.session.add(user); db.session.commit()
            login_user(user)
            flash("Welcome to ZedStacks. Your business workspace is ready.", "success")
            return redirect(url_for("dashboard"))
    return render_template("auth.html", form=form, mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower().strip()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("auth.html", form=form, mode="login")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have signed out.", "success")
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    sales, expenses, net = totals(current_user.id)
    products = Product.query.filter_by(user_id=current_user.id).order_by(Product.name).all()
    low_stock = [p for p in products if p.quantity <= p.low_stock_at]
    recent_sales = Sale.query.filter_by(user_id=current_user.id).order_by(Sale.created_at.desc()).limit(5).all()
    recent_expenses = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.created_at.desc()).limit(5).all()
    return render_template("dashboard.html", sales=sales, expenses=expenses, net=net, products=products, low_stock=low_stock, recent_sales=recent_sales, recent_expenses=recent_expenses)

@app.route("/sales", methods=["GET","POST"])
@login_required
def sales_page():
    form = SaleForm()
    if form.validate_on_submit():
        db.session.add(Sale(user_id=current_user.id, description=form.description.data, amount=form.amount.data, payment_method=form.payment_method.data, sold_on=form.sold_on.data))
        db.session.commit(); flash("Sale recorded.", "success"); return redirect(url_for("sales_page"))
    rows = Sale.query.filter_by(user_id=current_user.id).order_by(Sale.sold_on.desc(), Sale.id.desc()).all()
    return render_template("records.html", title="Sales", subtitle="Record and review incoming money.", form=form, rows=rows, kind="sales")

@app.route("/expenses", methods=["GET","POST"])
@login_required
def expenses_page():
    form = ExpenseForm()
    if form.validate_on_submit():
        db.session.add(Expense(user_id=current_user.id, category=form.category.data, description=form.description.data, amount=form.amount.data, spent_on=form.spent_on.data))
        db.session.commit(); flash("Expense recorded.", "success"); return redirect(url_for("expenses_page"))
    rows = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.spent_on.desc(), Expense.id.desc()).all()
    return render_template("records.html", title="Expenses", subtitle="Track the money your business spends.", form=form, rows=rows, kind="expenses")

@app.route("/inventory", methods=["GET","POST"])
@login_required
@active_subscription_required
def inventory_page():
    form = ProductForm()
    if form.validate_on_submit():
        db.session.add(Product(user_id=current_user.id, name=form.name.data, selling_price=form.selling_price.data, quantity=form.quantity.data, low_stock_at=form.low_stock_at.data))
        db.session.commit(); flash("Product added.", "success"); return redirect(url_for("inventory_page"))
    rows = Product.query.filter_by(user_id=current_user.id).order_by(Product.name).all()
    return render_template("inventory.html", form=form, rows=rows)

@app.route("/inventory/<int:item_id>/adjust", methods=["POST"])
@login_required
@active_subscription_required
def adjust_stock(item_id):
    item = Product.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    qty = request.form.get("quantity", type=int)
    if qty is None or qty < 0:
        flash("Enter a valid non-negative quantity.", "danger")
    else:
        item.quantity = qty; db.session.commit(); flash("Stock updated.", "success")
    return redirect(url_for("inventory_page"))

@app.route("/customers", methods=["GET","POST"])
@login_required
@plan_required("business")
def customers_page():
    form = CustomerForm()
    if form.validate_on_submit():
        db.session.add(Customer(user_id=current_user.id, name=form.name.data, phone=form.phone.data or "", email=form.email.data or ""))
        db.session.commit(); flash("Customer saved.", "success"); return redirect(url_for("customers_page"))
    rows = Customer.query.filter_by(user_id=current_user.id).order_by(Customer.name).all()
    return render_template("customers.html", form=form, rows=rows)

@app.route("/reports")
@login_required
def reports():
    sales, expenses, net = totals(current_user.id)
    return render_template("reports.html", sales=sales, expenses=expenses, net=net,
        sale_count=Sale.query.filter_by(user_id=current_user.id).count(),
        expense_count=Expense.query.filter_by(user_id=current_user.id).count())

@app.route("/reports/export")
@login_required
def export_csv():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Type","Date","Description","Category/payment","Amount ZMW"])
    for s in Sale.query.filter_by(user_id=current_user.id).order_by(Sale.sold_on).all():
        writer.writerow(["Sale", s.sold_on, s.description, s.payment_method, s.amount])
    for e in Expense.query.filter_by(user_id=current_user.id).order_by(Expense.spent_on).all():
        writer.writerow(["Expense", e.spent_on, e.description, e.category, e.amount])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition":"attachment; filename=zedstacks-report.csv"})

@app.route("/assistant", methods=["GET","POST"])
@login_required
@plan_required("business")
def assistant():
    answer = None
    if request.method == "POST":
        question = request.form.get("question","").strip()
        s,e,n = totals(current_user.id)
        low = Product.query.filter(Product.user_id==current_user.id, Product.quantity <= Product.low_stock_at).all()
        # Safe built-in business summary. A live generative AI provider is optional and must be configured separately.
        api_key = os.getenv("OPENAI_API_KEY")
        if api_key:
            try:
                from openai import OpenAI
                client = OpenAI(api_key=api_key)
                prompt = f"Business records (ZMW): sales {s:.2f}, expenses {e:.2f}, net {n:.2f}. Low stock items: {', '.join(p.name for p in low) or 'none'}. User question: {question}. Give concise practical business guidance. Do not claim to be an accountant."
                response = client.responses.create(model=os.getenv("OPENAI_MODEL","gpt-4.1-mini"), input=prompt)
                answer = response.output_text
            except Exception:
                answer = None
        if not answer:
            answer = f"Your recorded totals are sales K{s:,.2f}, expenses K{e:,.2f}, and net balance K{n:,.2f}. "
            answer += (f"Low-stock items: {', '.join(p.name for p in low)}. " if low else "No products are currently below their stock alert threshold. ")
            answer += "Keep entering transactions regularly. This built-in summary is not a live AI model response or professional accounting advice."
    return render_template("assistant.html", answer=answer)

@app.route("/plans")
def plans():
    return render_template("plans.html")

@app.route("/choose-plan/<plan>")
@login_required
def choose_plan(plan):
    if plan not in PLANS: abort(404)
    if plan == "starter":
        current_user.plan = "starter"; db.session.commit()
        flash("Starter plan selected.", "success")
    else:
        flash("Payment integration is not connected yet. No money has been charged and your plan has not changed.", "warning")
    return redirect(url_for("plans"))

@app.route("/marketplace")
def marketplace():
    products = Product.query.join(User, Product.user_id == User.id).filter(
        Product.marketplace_active.is_(True), Product.quantity > 0, User.subscription_active.is_(True)
    ).order_by(Product.id.desc()).all()
    return render_template("marketplace.html", products=products)

@app.route("/marketplace/product/<int:product_id>/order", methods=["GET","POST"])
def marketplace_order(product_id):
    product = Product.query.join(User, Product.user_id == User.id).filter(
        Product.id == product_id, Product.marketplace_active.is_(True),
        Product.quantity > 0, User.subscription_active.is_(True)
    ).first_or_404()
    if request.method == "POST":
        name = request.form.get("buyer_name","").strip()
        phone = request.form.get("buyer_phone","").strip()
        email = request.form.get("buyer_email","").strip()
        address = request.form.get("delivery_address","").strip()
        instructions = request.form.get("delivery_instructions","").strip()
        qty = request.form.get("quantity", type=int)
        consent = request.form.get("consent") == "yes"
        if not name or not phone or not address or not consent or qty is None or qty < 1:
            flash("Complete the required fields and give consent to share details with this seller for fulfilment.", "danger")
        elif qty > product.quantity:
            flash("The requested quantity is not available.", "danger")
        else:
            total = product.selling_price * qty
            order = MarketplaceOrder(
                seller_id=product.user_id, product_id=product.id, product_name=product.name,
                quantity=qty, unit_price=product.selling_price, total=total,
                buyer_name=name, buyer_phone=phone, buyer_email=email,
                delivery_address=address, delivery_instructions=instructions,
                consent_given=True
            )
            product.quantity -= qty
            db.session.add(order); db.session.commit()
            flash(f"Order #{order.id} submitted. The seller will contact you to arrange fulfilment and payment.", "success")
            return redirect(url_for("marketplace"))
    return render_template("marketplace_order.html", product=product)

@app.route("/marketplace/order-support", methods=["GET","POST"])
def marketplace_order_support():
    if request.method == "POST":
        order_id = request.form.get("order_id", type=int)
        phone = request.form.get("buyer_phone","").strip()
        request_type = request.form.get("request_type","")
        message = request.form.get("message","").strip()
        order = MarketplaceOrder.query.filter_by(id=order_id, buyer_phone=phone).first() if order_id else None
        if not order or request_type not in ("Correction", "Cancellation"):
            flash("We could not verify that order. Check the order number and phone number used at checkout.", "danger")
        else:
            db.session.add(OrderChangeRequest(order_id=order.id, seller_id=order.seller_id,
                request_type=request_type, message=message))
            db.session.commit()
            flash("Your request has been sent to the seller. Keep your order number for reference.", "success")
            return redirect(url_for("marketplace"))
    return render_template("marketplace_order_support.html")

@app.route("/marketplace/manage")
@login_required
@active_subscription_required
def marketplace_manage():
    products = Product.query.filter_by(user_id=current_user.id).order_by(Product.id.desc()).all()
    return render_template("marketplace_manage.html", products=products)

@app.route("/marketplace/manage/add", methods=["GET","POST"])
@login_required
@active_subscription_required
def marketplace_add_product():
    form = MarketplaceProductForm()
    if form.validate_on_submit():
        item = Product(
            user_id=current_user.id, name=form.name.data.strip(),
            description=form.description.data or "", selling_price=form.selling_price.data,
            quantity=form.quantity.data, image_url=form.image_url.data or "",
            marketplace_active=True, low_stock_at=5
        )
        db.session.add(item); db.session.commit()
        flash("Product published to the marketplace.", "success")
        return redirect(url_for("marketplace_manage"))
    return render_template("marketplace_product_form.html", form=form)

@app.route("/marketplace/manage/<int:product_id>/toggle", methods=["POST"])
@login_required
@active_subscription_required
def marketplace_toggle(product_id):
    item = Product.query.filter_by(id=product_id, user_id=current_user.id).first_or_404()
    item.marketplace_active = not item.marketplace_active
    db.session.commit()
    flash("Marketplace listing updated.", "success")
    return redirect(url_for("marketplace_manage"))

@app.route("/marketplace/orders")
@login_required
def marketplace_orders():
    orders = MarketplaceOrder.query.filter_by(seller_id=current_user.id).order_by(MarketplaceOrder.created_at.desc()).all()
    can_view_details = current_user.plan in ("business", "enterprise") and current_user.subscription_active
    if can_view_details:
        for order in orders:
            db.session.add(OrderAccessLog(order_id=order.id, seller_id=current_user.id))
        db.session.commit()
    requests = OrderChangeRequest.query.filter_by(seller_id=current_user.id).order_by(OrderChangeRequest.created_at.desc()).all()
    return render_template("marketplace_orders.html", orders=orders, requests=requests, can_view_details=can_view_details)

@app.route("/admin", methods=["GET","POST"])
@login_required
def admin():
    admin_email = os.getenv("ADMIN_EMAIL","")
    if not admin_email or current_user.email.lower() != admin_email.lower():
        abort(403)
    if request.method == "POST":
        action = request.form.get("action")
        if action == "pricing":
            key = request.form.get("plan_key")
            if key not in PLANS: abort(400)
            try:
                price = float(request.form.get("price",""))
                name = request.form.get("name","").strip()
                features = request.form.get("features","").strip()
                if price < 0 or not name or not features: raise ValueError()
                setting = PlanSetting.query.filter_by(plan_key=key).first()
                if not setting:
                    setting = PlanSetting(plan_key=key, name=name, price=price, features_text=features)
                    db.session.add(setting)
                else:
                    setting.name, setting.price, setting.features_text = name, price, features
                db.session.commit()
                flash("Plan pricing and features updated. Changes affect displayed prices; payment collection is not connected.", "success")
            except (ValueError, TypeError):
                flash("Enter a valid price, plan name and feature list.", "danger")
        elif action == "subscription":
            uid = request.form.get("user_id", type=int)
            user = db.session.get(User, uid) if uid else None
            if user:
                user.subscription_active = request.form.get("active") == "yes"
                db.session.commit()
                flash("Subscription status updated.", "success")
        return redirect(url_for("admin"))
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin.html", users=users, total_sales=Sale.query.count(),
        total_expenses=Expense.query.count(), plans=get_plans())

@app.errorhandler(403)
def forbidden(_): return render_template("error.html", code=403, message="You do not have permission to view this page."), 403
@app.errorhandler(404)
def not_found(_): return render_template("error.html", code=404, message="We couldn't find that page."), 404

with app.app_context():
    db.create_all()
    # Additive SQLite-compatible migration for databases created by the earlier MVP.
    from sqlalchemy import inspect, text
    inspector = inspect(db.engine)
    for table, columns in {
        "user": {"subscription_active": "BOOLEAN NOT NULL DEFAULT 1"},
        "product": {
            "description": "TEXT DEFAULT ''",
            "image_url": "VARCHAR(500) DEFAULT ''",
            "marketplace_active": "BOOLEAN NOT NULL DEFAULT 0"
        }
    }.items():
        existing = {column["name"] for column in inspect(db.engine).get_columns(table)}
        for column, sql_type in columns.items():
            if column not in existing:
                db.session.execute(text(f'ALTER TABLE {table} ADD COLUMN {column} {sql_type}'))
    db.session.commit()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG","0")=="1", host="127.0.0.1", port=int(os.getenv("PORT","5000")))
