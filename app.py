import os, csv, io, uuid
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo
from functools import wraps
from flask import Flask, render_template, redirect, url_for, request, flash, Response, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm, CSRFProtect
from wtforms import StringField, PasswordField, SubmitField, DecimalField, IntegerField, SelectField, DateField
from wtforms.validators import DataRequired, Email, Length, EqualTo, NumberRange, Optional
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__, template_folder=".")
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "CHANGE-THIS-SECRET-KEY-BEFORE-DEPLOYMENT")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///zedstacks.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads", "products")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "0") == "1"
db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to continue."

PLANS = {
    "starter": {"name": "Starter", "price": 60, "product_limit": 20, "picture_limit": 3,
                "features": ["Up to 20 products", "Up to 3 pictures per product", "Sales and expense recording", "Basic inventory management", "Basic sales reports"]},
    "business": {"name": "Business", "price": 90, "product_limit": 100, "picture_limit": 5,
                 "features": ["Everything in Starter", "Up to 100 products", "Up to 5 pictures per product", "Business assistant", "Daily, weekly and monthly reports", "Priority marketplace visibility"]},
    "enterprise": {"name": "Enterprise", "price": 150, "product_limit": None, "picture_limit": 10,
                   "features": ["Everything in Business", "Unlimited products", "Up to 10 pictures per product", "Advanced financial reporting", "Premium marketplace visibility", "Multiple staff accounts (coming soon)"]},
}

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    business_name = db.Column(db.String(120), nullable=False)
    owner_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    public_phone = db.Column(db.String(40), default="")
    whatsapp_number = db.Column(db.String(40), default="")
    business_location = db.Column(db.String(180), default="")
    contact_hours = db.Column(db.String(120), default="")
    password_hash = db.Column(db.String(255), nullable=False)
    plan = db.Column(db.String(20), default="starter", nullable=False)
    subscription_active = db.Column(db.Boolean, default=False, nullable=False)
    subscription_expires_at = db.Column(db.DateTime, nullable=True)
    customer_addon_requested = db.Column(db.Boolean, default=False, nullable=False)
    customer_addon_active = db.Column(db.Boolean, default=False, nullable=False)
    customer_addon_expires_at = db.Column(db.DateTime, nullable=True)
    role = db.Column(db.String(20), default="business", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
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
    product_name = db.Column(db.String(180), default="")
    quantity = db.Column(db.Integer, default=1)
    buyer_name = db.Column(db.String(140), default="")
    buyer_phone = db.Column(db.String(40), default="")
    buyer_email = db.Column(db.String(180), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class BuyerPurchase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    seller_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False, index=True)
    product_name = db.Column(db.String(180), nullable=False)
    unit_price = db.Column(db.Numeric(12,2), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    buyer_name = db.Column(db.String(140), nullable=False)
    buyer_phone = db.Column(db.String(40), nullable=False)
    buyer_location = db.Column(db.String(180), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Enquiry sent")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class ProductInterest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    seller_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False, index=True)
    buyer_name = db.Column(db.String(140), nullable=False)
    buyer_phone = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Waiting for restock")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    buyer = db.relationship("User", foreign_keys=[buyer_id])
    seller = db.relationship("User", foreign_keys=[seller_id])
    product = db.relationship("Product")

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(180), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    spent_on = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class MarketplaceCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    subcategories = db.Column(db.Text, default="")
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, default="")
    category = db.Column(db.String(80), default="General")
    subcategory = db.Column(db.String(80), default="")
    selling_price = db.Column(db.Numeric(12,2), nullable=False)
    quantity = db.Column(db.Integer, default=0)
    low_stock_at = db.Column(db.Integer, default=5)
    seller = db.relationship("User")
    pictures = db.relationship("ProductPicture", backref="product", cascade="all, delete-orphan", order_by="ProductPicture.id")

class ProductPicture(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    name = db.Column(db.String(140), nullable=False)
    phone = db.Column(db.String(40), default="")
    email = db.Column(db.String(180), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class BusinessAd(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    business_name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=False)
    phone = db.Column(db.String(40), default="")
    whatsapp = db.Column(db.String(40), default="")
    location = db.Column(db.String(180), default="")
    website = db.Column(db.String(240), default="")
    image_filename = db.Column(db.String(255), default="")
    package = db.Column(db.String(30), default="basic")
    active = db.Column(db.Boolean, default=False, nullable=False)
    expires_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    owner = db.relationship("User", backref=db.backref("business_ads", lazy=True))

class PlatformSetting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(60), unique=True, nullable=False)
    value = db.Column(db.String(180), nullable=False)

class SubscriptionPayment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    payment_type = db.Column(db.String(30), nullable=False)  # seller_plan, advertising, customer_addon
    item_key = db.Column(db.String(30), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    method = db.Column(db.String(20), nullable=False)
    payer_phone = db.Column(db.String(40), nullable=False)
    transaction_ref = db.Column(db.String(100), nullable=False, index=True)
    status = db.Column(db.String(20), default="pending", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)
    user = db.relationship("User")

AD_PACKAGES = {
    "basic": {"name": "Basic", "price": 30},
    "professional": {"name": "Professional", "price": 60},
    "premium": {"name": "Premium", "price": 100},
}

def get_plan_prices():
    """Return current seller plan prices, including administrator overrides."""
    prices = {key: int(plan["price"]) for key, plan in PLANS.items()}
    for setting in PlatformSetting.query.filter(PlatformSetting.key.in_([f"plan_{key}" for key in PLANS])).all():
        key = setting.key.removeprefix("plan_")
        if key in prices:
            try:
                prices[key] = max(0, int(setting.value))
            except (TypeError, ValueError):
                pass
    return prices

class RegisterForm(FlaskForm):
    owner_name = StringField("Your name", validators=[DataRequired(), Length(max=120)])
    business_name = StringField("Business name (for sellers)", validators=[Optional(), Length(max=120)])
    public_phone = StringField("Business phone number", validators=[Optional(), Length(max=40)])
    whatsapp_number = StringField("WhatsApp number (optional)", validators=[Optional(), Length(max=40)])
    business_location = StringField("Business location (town/area)", validators=[Optional(), Length(max=180)])
    role = SelectField("I want to", choices=[("seller", "Sell products"), ("advertiser", "Advertise my business"), ("buyer", "Buy products")], validators=[DataRequired()])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=180)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=10)])
    confirm = PasswordField("Confirm password", validators=[DataRequired(), EqualTo("password")])
    submit = SubmitField("Create account")

class SellerContactForm(FlaskForm):
    business_name = StringField("Business name", validators=[DataRequired(), Length(max=120)])
    owner_name = StringField("Contact person", validators=[DataRequired(), Length(max=120)])
    public_phone = StringField("Public business phone", validators=[DataRequired(), Length(max=40)])
    whatsapp_number = StringField("WhatsApp number (optional)", validators=[Optional(), Length(max=40)])
    business_location = StringField("Business location (town/area)", validators=[Optional(), Length(max=180)])
    contact_hours = StringField("Preferred contact hours (optional)", validators=[Optional(), Length(max=120)])
    submit = SubmitField("Save contact details")

class LoginForm(FlaskForm):
    role = SelectField("I want to", choices=[("seller", "Sell products"), ("advertiser", "Advertise my business"), ("buyer", "Buy products")], validators=[DataRequired()])
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Continue")

class SaleForm(FlaskForm):
    product_name = StringField("Product purchased", validators=[DataRequired(), Length(max=180)])
    quantity = IntegerField("Quantity sold", default=1, validators=[DataRequired(), NumberRange(min=1)])
    description = StringField("Additional notes (optional)", validators=[Optional(), Length(max=180)])
    amount = DecimalField("Total paid (ZMW)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    payment_method = SelectField("Payment method", choices=[("Cash","Cash"),("Mobile Money","Mobile Money"),("Bank transfer","Bank transfer"),("Other","Other")])
    sold_on = DateField("Sale date", default=date.today, validators=[DataRequired()])
    buyer_name = StringField("Buyer name (K30 customer add-on)", validators=[Optional(), Length(max=140)])
    buyer_phone = StringField("Buyer phone (K30 customer add-on)", validators=[Optional(), Length(max=40)])
    buyer_email = StringField("Buyer email (K30 customer add-on)", validators=[Optional(), Length(max=180)])
    submit = SubmitField("Save sale")

class ExpenseForm(FlaskForm):
    category = SelectField("Category", choices=[("Stock purchase","Stock purchase"),("Transport","Transport"),("Rent","Rent"),("Utilities","Utilities"),("Salaries","Salaries"),("Marketing","Marketing"),("Other","Other")])
    description = StringField("Description", validators=[DataRequired(), Length(max=180)])
    amount = DecimalField("Amount (ZMW)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    spent_on = DateField("Date", default=date.today, validators=[DataRequired()])
    submit = SubmitField("Save expense")

class ProductForm(FlaskForm):
    name = StringField("Product name", validators=[DataRequired(), Length(max=140)])
    description = StringField("Description", validators=[Optional(), Length(max=500)])
    category = SelectField("Category", choices=[], validators=[DataRequired()])
    subcategory = StringField("Subcategory (optional)", validators=[Optional(), Length(max=80)])
    selling_price = DecimalField("Selling price (ZMW)", validators=[DataRequired(), NumberRange(min=0)], places=2)
    quantity = IntegerField("Quantity in stock", validators=[DataRequired(), NumberRange(min=0)])
    low_stock_at = IntegerField("Low-stock alert threshold", default=5, validators=[DataRequired(), NumberRange(min=0)])
    submit = SubmitField("Save product")

class CustomerForm(FlaskForm):
    name = StringField("Customer name", validators=[DataRequired(), Length(max=140)])
    phone = StringField("Phone", validators=[Optional(), Length(max=40)])
    email = StringField("Email", validators=[Optional(), Length(max=180)])
    submit = SubmitField("Save customer")

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def seller_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if current_user.role == "buyer":
            flash("Seller tools are only available to seller accounts. You can browse the marketplace as a buyer.", "warning")
            return redirect(url_for("marketplace"))
        return fn(*args, **kwargs)
    return wrapped

def subscription_is_current(user):
    if not user.subscription_active:
        return False
    if user.subscription_expires_at and user.subscription_expires_at <= datetime.utcnow():
        user.subscription_active = False
        db.session.commit()
        return False
    return True

def customer_access_is_current(user):
    if not subscription_is_current(user) or not user.customer_addon_active:
        return False
    if user.customer_addon_expires_at and user.customer_addon_expires_at <= datetime.utcnow():
        user.customer_addon_active = False
        user.customer_addon_expires_at = None
        db.session.commit()
        return False
    return True

def customer_access_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not customer_access_is_current(current_user):
            flash("Customer information is a separate K30 per 30-day add-on. Request it and wait for administrator payment verification and activation.", "warning")
            return redirect(url_for("plans"))
        return fn(*args, **kwargs)
    return wrapped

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

def zambia_datetime(value):
    if not value:
        return "—"
    # Database timestamps are stored as naive UTC values; display them in Zambia time.
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(ZoneInfo("Africa/Lusaka")).strftime("%Y-%m-%d %H:%M")

@app.context_processor
def inject_globals():
    prices = get_plan_prices()
    display_plans = {key: {**plan, "price": prices[key]} for key, plan in PLANS.items()}
    return {"PLANS": display_plans, "current_year": datetime.now().year, "now_utc": datetime.utcnow(), "zambia_datetime": zambia_datetime}

@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("landing.html", premium_ads=BusinessAd.query.filter_by(active=True, package="premium").filter(db.or_(BusinessAd.expires_at.is_(None), BusinessAd.expires_at > datetime.utcnow())).order_by(BusinessAd.created_at.desc()).limit(3).all())

@app.route("/seller-profile", methods=["GET", "POST"])
@login_required
@seller_required
def seller_profile():
    form = SellerContactForm(obj=current_user)
    if form.validate_on_submit():
        current_user.business_name = form.business_name.data.strip()
        current_user.owner_name = form.owner_name.data.strip()
        current_user.public_phone = form.public_phone.data.strip()
        current_user.whatsapp_number = (form.whatsapp_number.data or "").strip()
        current_user.business_location = (form.business_location.data or "").strip()
        current_user.contact_hours = (form.contact_hours.data or "").strip()
        db.session.commit()
        flash("Your public seller contact details have been updated.", "success")
        return redirect(url_for("seller_profile"))
    return render_template("seller_profile.html", form=form)

@app.route("/market")
def marketplace():
    term = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    query = Product.query.join(User)
    if term:
        like = f"%{term}%"
        query = query.filter(db.or_(Product.name.ilike(like), Product.description.ilike(like), User.business_name.ilike(like)))
    if category:
        query = query.filter(Product.category == category)
    # Paid Business and Enterprise sellers receive higher marketplace placement.
    priority = db.case((User.plan == "enterprise", 3), (User.plan == "business", 2), else_=1)
    query = query.filter(User.subscription_active.is_(True), db.or_(User.subscription_expires_at.is_(None), User.subscription_expires_at > datetime.utcnow()))
    products = query.order_by(priority.desc(), Product.id.desc()).all()
    categories = MarketplaceCategory.query.filter_by(active=True).order_by(MarketplaceCategory.name).all()
    category_names = [c.name for c in categories]
    for row in db.session.query(Product.category).join(User).distinct().order_by(Product.category).all():
        if row[0] and row[0] not in category_names:
            category_names.append(row[0])
    return render_template("marketplace.html", products=products, categories=category_names, term=term, selected_category=category)

@app.route("/market/product/<int:product_id>")
def public_product(product_id):
    product = Product.query.join(User).filter(Product.id == product_id).first_or_404()
    seller = db.session.get(User, product.user_id)
    return render_template("product_detail.html", product=product, seller=seller)

@app.route("/interest/<int:product_id>", methods=["POST"])
@login_required
def register_product_interest(product_id):
    if current_user.role != "buyer":
        abort(403)
    product = Product.query.join(User).filter(Product.id == product_id).first_or_404()
    if product.quantity > 0:
        flash("This product is currently in stock. You can send a purchase enquiry instead.", "info")
        return redirect(url_for("public_product", product_id=product.id))
    existing = ProductInterest.query.filter_by(buyer_id=current_user.id, product_id=product.id, status="Waiting for restock").first()
    if existing:
        flash("You have already registered interest in this product.", "info")
    else:
        buyer_name = request.form.get("buyer_name", "").strip() or current_user.owner_name
        buyer_phone = request.form.get("buyer_phone", "").strip() or current_user.public_phone
        if not buyer_phone:
            flash("Please add your WhatsApp or phone number so the seller can contact you.", "warning")
            return redirect(url_for("public_product", product_id=product.id))
        db.session.add(ProductInterest(buyer_id=current_user.id, seller_id=product.user_id, product_id=product.id,
            buyer_name=buyer_name[:140], buyer_phone=buyer_phone[:40]))
        db.session.commit()
        flash("Your interest has been sent. The seller can see your request when the product is restocked.", "success")
    return redirect(url_for("public_product", product_id=product.id))

@app.route("/seller/interests")
@login_required
@seller_required
def seller_interests():
    interests = ProductInterest.query.filter_by(seller_id=current_user.id).order_by(ProductInterest.created_at.desc()).all()
    return render_template("seller_interests.html", interests=interests, customer_access=customer_access_is_current(current_user))

@app.route("/buy/<int:product_id>", methods=["POST"])
@login_required
def start_purchase(product_id):
    if current_user.role != "buyer":
        abort(403)
    product = Product.query.join(User).filter(
        Product.id == product_id, Product.quantity > 0,
        User.subscription_active.is_(True),
        db.or_(User.subscription_expires_at.is_(None), User.subscription_expires_at > datetime.utcnow())
    ).first_or_404()
    quantity = request.form.get("quantity", type=int)
    buyer_name = request.form.get("buyer_name", "").strip()
    buyer_phone = request.form.get("buyer_phone", "").strip()
    buyer_location = request.form.get("buyer_location", "").strip()
    if not quantity or quantity < 1 or quantity > product.quantity or not buyer_name or not buyer_phone or not buyer_location:
        flash("Please enter valid purchase details and a quantity available in stock.", "danger")
        return redirect(url_for("public_product", product_id=product.id))
    purchase = BuyerPurchase(
        buyer_id=current_user.id, seller_id=product.user_id, product_id=product.id,
        product_name=product.name, unit_price=product.selling_price, quantity=quantity,
        buyer_name=buyer_name, buyer_phone=buyer_phone, buyer_location=buyer_location
    )
    db.session.add(purchase)
    db.session.commit()
    flash("Your purchase enquiry has been recorded. Contact the seller to confirm availability, delivery and payment.", "success")
    return redirect(url_for("buyer_purchases"))

@app.route("/my-purchases")
@login_required
def buyer_purchases():
    if current_user.role != "buyer":
        abort(403)
    purchases = BuyerPurchase.query.filter_by(buyer_id=current_user.id).order_by(BuyerPurchase.created_at.desc()).all()
    return render_template("buyer_purchases.html", purchases=purchases, zambia_datetime=zambia_datetime)

@app.route("/register", methods=["GET","POST"])
def register():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        if form.role.data in ("seller", "advertiser") and not (form.business_name.data or "").strip():
            flash("Please enter your business name to create a seller account.", "danger")
            return render_template("auth.html", form=form, mode="register")
        if form.role.data in ("seller", "advertiser") and not (form.public_phone.data or "").strip():
            flash("Please provide a business phone number so customers can contact you.", "danger")
            return render_template("auth.html", form=form, mode="register")
        email = form.email.data.lower().strip()
        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "danger")
        else:
            role = form.role.data
            business_name = (form.business_name.data or "").strip() if role in ("seller", "advertiser") else "Buyer account"
            user = User(owner_name=form.owner_name.data.strip(), business_name=business_name, email=email, role=role, public_phone=(form.public_phone.data or "").strip() if role in ("seller", "advertiser") else "", whatsapp_number=(form.whatsapp_number.data or "").strip() if role in ("seller", "advertiser") else "", business_location=(form.business_location.data or "").strip() if role in ("seller", "advertiser") else "")
            user.set_password(form.password.data)
            db.session.add(user); db.session.commit()
            login_user(user)
            flash("Welcome to ZedStacks. Your account is ready.", "success")
            return redirect(url_for("dashboard" if role == "seller" else ("business_ad_manage" if role == "advertiser" else "marketplace")))
    return render_template("auth.html", form=form, mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower().strip()).first()
        if user and user.check_password(form.password.data):
            expected_role = "seller" if user.role in ("seller", "business") else ("advertiser" if user.role == "advertiser" else "buyer")
            if expected_role != form.role.data:
                flash("This account is registered as a " + expected_role + ". Choose the matching option to continue.", "danger")
                return render_template("auth.html", form=form, mode="login")
            login_user(user)
            return redirect(url_for("dashboard" if expected_role == "seller" else ("business_ad_manage" if expected_role == "advertiser" else "marketplace")))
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
@seller_required
def dashboard():
    sales, expenses, net = totals(current_user.id)
    products = Product.query.filter_by(user_id=current_user.id).order_by(Product.name).all()
    low_stock = [p for p in products if p.quantity <= p.low_stock_at]
    recent_sales = Sale.query.filter_by(user_id=current_user.id).order_by(Sale.created_at.desc()).limit(5).all()
    recent_expenses = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.created_at.desc()).limit(5).all()
    return render_template("dashboard.html", sales=sales, expenses=expenses, net=net, products=products, low_stock=low_stock, recent_sales=recent_sales, recent_expenses=recent_expenses)

@app.route("/sales", methods=["GET","POST"])
@login_required
@seller_required
def sales_page():
    form = SaleForm()
    if form.validate_on_submit():
        has_customer_access = customer_access_is_current(current_user)
        sale = Sale(user_id=current_user.id, description=(form.description.data or "").strip(),
            product_name=form.product_name.data.strip(), quantity=form.quantity.data,
            amount=form.amount.data, payment_method=form.payment_method.data, sold_on=form.sold_on.data)
        if has_customer_access:
            sale.buyer_name = (form.buyer_name.data or "").strip()
            sale.buyer_phone = (form.buyer_phone.data or "").strip()
            sale.buyer_email = (form.buyer_email.data or "").strip()
        db.session.add(sale)
        db.session.commit(); flash("Sale recorded with product, quantity, date and time.", "success"); return redirect(url_for("sales_page"))
    rows = Sale.query.filter_by(user_id=current_user.id).order_by(Sale.created_at.desc(), Sale.id.desc()).all()
    return render_template("records.html", title="Sales", subtitle="Record each purchase, quantity, amount and transaction time. Buyer identity is available with the K30 customer-information add-on.", form=form, rows=rows, kind="sales", customer_access=customer_access_is_current(current_user))

@app.route("/expenses", methods=["GET","POST"])
@login_required
@seller_required
def expenses_page():
    form = ExpenseForm()
    if form.validate_on_submit():
        db.session.add(Expense(user_id=current_user.id, category=form.category.data, description=form.description.data, amount=form.amount.data, spent_on=form.spent_on.data))
        db.session.commit(); flash("Expense recorded.", "success"); return redirect(url_for("expenses_page"))
    rows = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.spent_on.desc(), Expense.id.desc()).all()
    return render_template("records.html", title="Expenses", subtitle="Track the money your business spends.", form=form, rows=rows, kind="expenses")

@app.route("/inventory", methods=["GET","POST"])
@login_required
@seller_required
def inventory_page():
    form = ProductForm()
    active_categories = MarketplaceCategory.query.filter_by(active=True).order_by(MarketplaceCategory.name).all()
    if not active_categories:
        active_categories = [MarketplaceCategory(name=n) for n in ["Fashion & Clothing", "Gaming", "Electronics", "Home & Furniture", "Food & Groceries", "Automotive", "Beauty & Personal Care", "Hardware & Building", "Sports & Outdoors", "Services", "Other"]]
    form.category.choices = [(c.name, c.name) for c in active_categories]
    if form.validate_on_submit():
        if not subscription_is_current(current_user):
            flash("An active paid subscription is required before you can add products. Choose a plan and complete payment first.", "warning")
            return redirect(url_for("plans"))
        plan_details = PLANS.get(current_user.plan, PLANS["starter"])
        product_count = Product.query.filter_by(user_id=current_user.id).count()
        product_limit = plan_details["product_limit"]
        if product_limit is not None and product_count >= product_limit:
            flash(f"Your {plan_details['name']} plan allows up to {product_limit} products. Upgrade your plan to add more.", "warning")
            return redirect(url_for("plans"))
        uploads = request.files.getlist("pictures")
        valid_uploads = []
        for file in uploads:
            if not file or not file.filename:
                continue
            safe_name = secure_filename(file.filename)
            ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                flash("One or more pictures were skipped. Use JPG, PNG, WEBP or GIF images.", "warning")
                continue
            if len(valid_uploads) >= plan_details["picture_limit"]:
                flash(f"Your {plan_details['name']} plan allows up to {plan_details['picture_limit']} pictures per product. Upgrade for more.", "warning")
                break
            valid_uploads.append((file, ext))
        product = Product(user_id=current_user.id, name=form.name.data, description=form.description.data or "", category=form.category.data, subcategory=(form.subcategory.data or "").strip(), selling_price=form.selling_price.data, quantity=form.quantity.data, low_stock_at=form.low_stock_at.data)
        db.session.add(product)
        db.session.flush()
        for file, ext in valid_uploads:
            filename = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(UPLOAD_FOLDER, filename))
            db.session.add(ProductPicture(product_id=product.id, filename=filename))
        db.session.commit(); flash("Product added.", "success"); return redirect(url_for("inventory_page"))
    rows = Product.query.filter_by(user_id=current_user.id).order_by(Product.name).all()
    return render_template("inventory.html", form=form, rows=rows)

@app.route("/inventory/picture/<int:picture_id>/delete", methods=["POST"])
@login_required
@seller_required
def delete_product_picture(picture_id):
    picture = ProductPicture.query.join(Product).filter(ProductPicture.id == picture_id, Product.user_id == current_user.id).first_or_404()
    path = os.path.join(UPLOAD_FOLDER, picture.filename)
    db.session.delete(picture)
    db.session.commit()
    try:
        if os.path.isfile(path): os.remove(path)
    except OSError:
        pass
    flash("Product picture deleted.", "success")
    return redirect(url_for("inventory_page"))

@app.route("/inventory/<int:item_id>/adjust", methods=["POST"])
@login_required
@seller_required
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
@seller_required
@customer_access_required
def customers_page():
    form = CustomerForm()
    if form.validate_on_submit():
        db.session.add(Customer(user_id=current_user.id, name=form.name.data, phone=form.phone.data or "", email=form.email.data or ""))
        db.session.commit(); flash("Customer saved.", "success"); return redirect(url_for("customers_page"))
    rows = Customer.query.filter_by(user_id=current_user.id).order_by(Customer.name).all()
    return render_template("customers.html", form=form, rows=rows)

@app.route("/reports")
@login_required
@seller_required
def reports():
    sales, expenses, net = totals(current_user.id)
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    def period_totals(model, field, start):
        amount = db.session.query(db.func.coalesce(db.func.sum(model.amount), 0)).filter(
            model.user_id == current_user.id, field >= start, field <= today).scalar()
        return float(amount)
    daily_sales = period_totals(Sale, Sale.sold_on, today)
    weekly_sales = period_totals(Sale, Sale.sold_on, week_start)
    monthly_sales = period_totals(Sale, Sale.sold_on, month_start)
    daily_expenses = period_totals(Expense, Expense.spent_on, today)
    weekly_expenses = period_totals(Expense, Expense.spent_on, week_start)
    monthly_expenses = period_totals(Expense, Expense.spent_on, month_start)
    return render_template("reports.html", sales=sales, expenses=expenses, net=net,
        sale_count=Sale.query.filter_by(user_id=current_user.id).count(),
        expense_count=Expense.query.filter_by(user_id=current_user.id).count(),
        daily_sales=daily_sales, weekly_sales=weekly_sales, monthly_sales=monthly_sales,
        daily_expenses=daily_expenses, weekly_expenses=weekly_expenses, monthly_expenses=monthly_expenses)

@app.route("/reports/export")
@login_required
@seller_required
@plan_required("enterprise")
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
@seller_required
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
@seller_required
def choose_plan(plan):
    if plan not in PLANS: abort(404)
    current_user.plan = plan
    current_user.subscription_active = False
    current_user.subscription_expires_at = None
    current_user.customer_addon_requested = False
    current_user.customer_addon_active = False
    current_user.customer_addon_expires_at = None
    db.session.commit()
    flash(f"{PLANS[plan]['name']} selected. Submit your mobile-money payment reference to request activation.", "success")
    return redirect(url_for("submit_payment", payment_type="seller_plan", item=plan))

@app.route("/customer-access/request", methods=["POST"])
@login_required
@seller_required
def request_customer_access():
    if not subscription_is_current(current_user):
        flash("Activate your seller subscription before requesting customer access.", "warning")
        return redirect(url_for("plans"))
    if customer_access_is_current(current_user):
        flash("Your customer information add-on is already active.", "success")
    else:
        current_user.customer_addon_requested = True
        current_user.customer_addon_active = False
        current_user.customer_addon_expires_at = None
        db.session.commit()
        flash("Submit your K30 mobile-money payment reference for verification.", "success")
        return redirect(url_for("submit_payment", payment_type="customer_addon", item="customer_addon"))
    return redirect(url_for("plans"))


@app.route("/payments/submit/<payment_type>/<item>", methods=["GET", "POST"])
@login_required
def submit_payment(payment_type, item):
    if payment_type == "seller_plan":
        if item not in PLANS or current_user.role == "buyer": abort(404)
        amount = get_plan_prices()[item]
        title = PLANS[item]["name"] + " seller subscription"
    elif payment_type == "advertising":
        if item not in AD_PACKAGES: abort(404)
        ad = BusinessAd.query.filter_by(user_id=current_user.id).first()
        if not ad or ad.package != item: abort(403)
        amount = AD_PACKAGES[item]["price"]
        for setting in PlatformSetting.query.filter_by(key=item).all():
            try: amount = int(setting.value)
            except ValueError: pass
        title = AD_PACKAGES[item]["name"] + " business advertising"
    elif payment_type == "customer_addon":
        if item != "customer_addon" or not subscription_is_current(current_user): abort(403)
        amount, title = 30, "Customer Information Access add-on"
    else: abort(404)
    settings = {x.key: x.value for x in PlatformSetting.query.filter(PlatformSetting.key.in_(["mtn_number","mtn_name","airtel_number","airtel_name"])).all()}
    if request.method == "POST":
        method = request.form.get("method", "")
        phone = request.form.get("payer_phone", "").strip()
        ref = request.form.get("transaction_ref", "").strip()
        if method not in ("MTN MoMo", "Airtel Money") or not phone or not ref:
            flash("Choose a payment method and enter your payer number and transaction reference.", "danger")
        elif SubscriptionPayment.query.filter_by(transaction_ref=ref).first():
            flash("That transaction reference has already been submitted.", "danger")
        else:
            payment = SubscriptionPayment(user_id=current_user.id, payment_type=payment_type, item_key=item, amount=amount, method=method, payer_phone=phone, transaction_ref=ref)
            db.session.add(payment); db.session.commit()
            flash("Payment submitted for administrator verification. Your service activates after approval.", "success")
            return redirect(url_for("dashboard"))
    return render_template("payment_submit.html", payment_type=payment_type, item=item, amount=amount, title=title, settings=settings)

@app.route("/admin/payment-settings", methods=["POST"])
@login_required
def admin_payment_settings():
    if not os.getenv("ADMIN_EMAIL") or current_user.email.lower() != os.getenv("ADMIN_EMAIL").lower(): abort(403)
    for key in ("mtn_number","mtn_name","airtel_number","airtel_name"):
        value = request.form.get(key, "").strip()
        setting = PlatformSetting.query.filter_by(key=key).first()
        if setting is None: db.session.add(PlatformSetting(key=key, value=value))
        else: setting.value = value
    db.session.commit(); flash("Mobile-money payment details updated.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/payment/<int:payment_id>/<action>", methods=["POST"])
@login_required
def admin_payment(payment_id, action):
    if not os.getenv("ADMIN_EMAIL") or current_user.email.lower() != os.getenv("ADMIN_EMAIL").lower(): abort(403)
    if action not in ("approve", "reject"): abort(404)
    payment = db.session.get(SubscriptionPayment, payment_id) or abort(404)
    if payment.status != "pending":
        flash("This payment has already been reviewed.", "warning"); return redirect(url_for("admin"))
    payment.status = "approved" if action == "approve" else "rejected"
    payment.reviewed_at = datetime.utcnow()
    if action == "approve":
        user = payment.user
        if payment.payment_type == "seller_plan":
            user.plan = payment.item_key; user.subscription_active = True; user.subscription_expires_at = datetime.utcnow() + timedelta(days=30)
        elif payment.payment_type == "customer_addon":
            if not subscription_is_current(user):
                payment.status = "rejected"; flash("Seller's main plan is no longer active; add-on payment was not approved.", "warning")
            else:
                user.customer_addon_active = True; user.customer_addon_requested = False; user.customer_addon_expires_at = datetime.utcnow() + timedelta(days=30)
        elif payment.payment_type == "advertising":
            ad = BusinessAd.query.filter_by(user_id=user.id).first()
            if ad:
                ad.package = payment.item_key; ad.active = True; ad.expires_at = datetime.utcnow() + timedelta(days=30)
            else: payment.status = "rejected"
    db.session.commit(); flash("Payment " + ("approved and service activated." if payment.status == "approved" else "rejected."), "success")
    return redirect(url_for("admin"))

@app.route("/businesses")
def business_directory():
    ads = BusinessAd.query.filter_by(active=True).filter(
        db.or_(BusinessAd.expires_at.is_(None), BusinessAd.expires_at > datetime.utcnow())
    ).order_by(db.case((BusinessAd.package == "premium", 3), (BusinessAd.package == "professional", 2), else_=1).desc(), BusinessAd.created_at.desc()).all()
    return render_template("business_directory.html", ads=ads)

@app.route("/business-ad/manage", methods=["GET", "POST"])
@login_required
def business_ad_manage():
    if current_user.role not in ("advertiser", "seller", "business"):
        abort(403)
    ad = BusinessAd.query.filter_by(user_id=current_user.id).first()
    if request.method == "POST":
        package = request.form.get("package", "basic")
        if package not in AD_PACKAGES: abort(400)
        name = request.form.get("business_name", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        phone = request.form.get("phone", "").strip()
        if not all([name, category, description, phone]):
            flash("Business name, category, description and phone are required.", "danger")
            return redirect(url_for("business_ad_manage"))
        if ad is None:
            ad = BusinessAd(user_id=current_user.id)
            db.session.add(ad)
        ad.business_name, ad.category, ad.description = name, category, description
        ad.phone = phone
        ad.whatsapp = request.form.get("whatsapp", "").strip()
        ad.location = request.form.get("location", "").strip()
        ad.website = request.form.get("website", "").strip()
        ad.package = package
        image_file = request.files.get("business_image")
        if image_file and image_file.filename:
            safe = secure_filename(image_file.filename)
            ext = safe.rsplit(".", 1)[-1].lower() if "." in safe else ""
            if ext in ALLOWED_IMAGE_EXTENSIONS:
                folder = os.path.join(app.root_path, "static", "uploads", "businesses")
                os.makedirs(folder, exist_ok=True)
                filename = f"{uuid.uuid4().hex}.{ext}"
                image_file.save(os.path.join(folder, filename))
                ad.image_filename = filename
            else:
                flash("Use JPG, PNG, WEBP or GIF for the business image.", "warning")
        ad.active = False
        ad.expires_at = None
        db.session.commit()
        flash("Business listing saved. Now submit your mobile-money payment reference.", "success")
        return redirect(url_for("submit_payment", payment_type="advertising", item=package))
    prices = {k: v["price"] for k, v in AD_PACKAGES.items()}
    for setting in PlatformSetting.query.all():
        if setting.key in prices:
            try: prices[setting.key] = int(setting.value)
            except ValueError: pass
    return render_template("business_ad_manage.html", ad=ad, packages=AD_PACKAGES, prices=prices)

@app.route("/admin/business-ad/<int:ad_id>/<action>", methods=["POST"])
@login_required
def admin_business_ad(ad_id, action):
    admin_email = os.getenv("ADMIN_EMAIL", "")
    if not admin_email or current_user.email.lower() != admin_email.lower(): abort(403)
    if action not in ("activate", "deactivate"): abort(404)
    ad = db.session.get(BusinessAd, ad_id) or abort(404)
    ad.active = action == "activate"
    ad.expires_at = datetime.utcnow() + timedelta(days=30) if ad.active else None
    db.session.commit()
    flash(f"Business advertisement {action}d.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/ad-prices", methods=["POST"])
@login_required
def admin_ad_prices():
    admin_email = os.getenv("ADMIN_EMAIL", "")
    if not admin_email or current_user.email.lower() != admin_email.lower(): abort(403)
    for key in AD_PACKAGES:
        value = request.form.get(key, type=int)
        if value is None or value < 0: continue
        setting = PlatformSetting.query.filter_by(key=key).first()
        if setting is None:
            setting = PlatformSetting(key=key, value=str(value)); db.session.add(setting)
        else: setting.value = str(value)
    db.session.commit()
    flash("Advertising package prices updated.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/plan-prices", methods=["POST"])
@login_required
def admin_plan_prices():
    admin_email = os.getenv("ADMIN_EMAIL", "")
    if not admin_email or current_user.email.lower() != admin_email.lower():
        abort(403)
    for key in PLANS:
        value = request.form.get(key, type=int)
        if value is None or value < 0 or value > 1000000:
            flash("Enter valid non-negative prices for all seller plans.", "danger")
            return redirect(url_for("admin"))
        setting_key = f"plan_{key}"
        setting = PlatformSetting.query.filter_by(key=setting_key).first()
        if setting is None:
            db.session.add(PlatformSetting(key=setting_key, value=str(value)))
        else:
            setting.value = str(value)
    db.session.commit()
    flash("Seller subscription prices updated. New payment requests will use these prices.", "success")
    return redirect(url_for("admin"))

@app.route("/admin")
@login_required
def admin():
    admin_email = os.getenv("ADMIN_EMAIL","")
    if not admin_email or current_user.email.lower() != admin_email.lower():
        abort(403)
    users = User.query.order_by(User.created_at.desc()).all()
    ads = BusinessAd.query.order_by(BusinessAd.created_at.desc()).all()
    ad_prices = {k: v["price"] for k, v in AD_PACKAGES.items()}
    for setting in PlatformSetting.query.all():
        if setting.key in ad_prices:
            try: ad_prices[setting.key] = int(setting.value)
            except ValueError: pass
    settings = {x.key: x.value for x in PlatformSetting.query.filter(PlatformSetting.key.in_(["mtn_number","mtn_name","airtel_number","airtel_name"])).all()}
    payments = SubscriptionPayment.query.order_by(SubscriptionPayment.created_at.desc()).all()
    return render_template("admin.html", users=users, total_sales=Sale.query.count(), total_expenses=Expense.query.count(), ads=ads, ad_prices=ad_prices, plan_prices=get_plan_prices(), settings=settings, payments=payments, marketplace_categories=MarketplaceCategory.query.order_by(MarketplaceCategory.name).all(), category_counts={c.name: Product.query.filter_by(category=c.name).count() for c in MarketplaceCategory.query.all()})

@app.route("/admin/categories", methods=["POST"])
@login_required
def admin_categories():
    admin_email = os.getenv("ADMIN_EMAIL", "")
    if not admin_email or current_user.email.lower() != admin_email.lower():
        abort(403)
    action = request.form.get("action", "save")
    if action == "delete":
        category = db.session.get(MarketplaceCategory, int(request.form.get("category_id", "0"))) or abort(404)
        if Product.query.filter_by(category=category.name).first():
            flash("This category is used by products. Rename it or keep it active so existing listings remain organised.", "warning")
        else:
            db.session.delete(category)
            db.session.commit()
            flash("Category removed.", "success")
        return redirect(url_for("admin"))
    name = (request.form.get("name") or "").strip()
    subcategories = (request.form.get("subcategories") or "").strip()
    category_id = request.form.get("category_id", "").strip()
    if not name or len(name) > 80:
        flash("Enter a category name of 1–80 characters.", "danger")
        return redirect(url_for("admin"))
    existing = MarketplaceCategory.query.filter(db.func.lower(MarketplaceCategory.name) == name.lower()).first()
    if existing and (not category_id or existing.id != int(category_id)):
        flash("That category already exists.", "warning")
        return redirect(url_for("admin"))
    category = db.session.get(MarketplaceCategory, int(category_id)) if category_id else None
    if category_id and not category:
        abort(404)
    if category is None:
        category = MarketplaceCategory(name=name, subcategories=subcategories)
        db.session.add(category)
    else:
        old_name = category.name
        category.name = name
        category.subcategories = subcategories
        if old_name != name:
            Product.query.filter_by(category=old_name).update({Product.category: name})
    category.active = True
    db.session.commit()
    flash("Marketplace category saved.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/subscription/<int:user_id>/<action>", methods=["POST"])
@login_required
def admin_subscription(user_id, action):
    admin_email = os.getenv("ADMIN_EMAIL", "")
    if not admin_email or current_user.email.lower() != admin_email.lower():
        abort(403)
    if action not in ("activate", "deactivate"):
        abort(404)
    user = db.session.get(User, user_id) or abort(404)
    if user.role == "buyer":
        abort(400)
    user.subscription_active = (action == "activate")
    user.subscription_expires_at = (datetime.utcnow() + timedelta(days=30)) if user.subscription_active else None
    if not user.subscription_active:
        user.customer_addon_active = False
        user.customer_addon_requested = False
        user.customer_addon_expires_at = None
    db.session.commit()
    flash(f"Subscription for {user.business_name} {'activated' if user.subscription_active else 'deactivated'}.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/customer-addon/<int:user_id>/<action>", methods=["POST"])
@login_required
def admin_customer_addon(user_id, action):
    admin_email = os.getenv("ADMIN_EMAIL", "")
    if not admin_email or current_user.email.lower() != admin_email.lower():
        abort(403)
    if action not in ("activate", "deactivate"):
        abort(404)
    user = db.session.get(User, user_id) or abort(404)
    if user.role == "buyer":
        abort(400)
    if action == "activate":
        if not subscription_is_current(user):
            flash("Activate the seller's main subscription first.", "warning")
            return redirect(url_for("admin"))
        user.customer_addon_active = True
        user.customer_addon_requested = False
        user.customer_addon_expires_at = datetime.utcnow() + timedelta(days=30)
    else:
        user.customer_addon_active = False
        user.customer_addon_requested = False
        user.customer_addon_expires_at = None
    db.session.commit()
    flash(f"Customer information add-on for {user.business_name} {'activated' if action == 'activate' else 'deactivated'}.", "success")
    return redirect(url_for("admin"))

@app.errorhandler(403)
def forbidden(_): return render_template("error.html", code=403, message="You do not have permission to view this page."), 403
@app.errorhandler(404)
def not_found(_): return render_template("error.html", code=404, message="We couldn't find that page."), 404

with app.app_context():
    db.create_all()
    if MarketplaceCategory.query.count() == 0:
        for category_name, subs in [
            ("Fashion & Clothing", "Clothing, Shoes, Bags, Accessories"),
            ("Gaming", "Consoles, Games, Controllers, Gaming Accessories"),
            ("Electronics", "Phones, Computers, TVs, Accessories"),
            ("Home & Furniture", "Furniture, Appliances, Home Décor"),
            ("Food & Groceries", "Groceries, Fresh Produce, Packaged Food"),
            ("Automotive", "Spare Parts, Tyres, Accessories"),
            ("Beauty & Personal Care", "Cosmetics, Skincare, Hair Care"),
            ("Hardware & Building", "Tools, Building Materials, Equipment"),
            ("Sports & Outdoors", "Sportswear, Equipment, Outdoor Gear"),
            ("Services", "Repairs, Professional Services, Events"),
            ("Other", "Other products and services"),
        ]:
            db.session.add(MarketplaceCategory(name=category_name, subcategories=subs))
        db.session.commit()
    # Lightweight SQLite migration for existing ZedStacks installations.
    inspector = db.inspect(db.engine)
    if "product" in inspector.get_table_names():
        columns = {col["name"] for col in inspector.get_columns("product")}
        with db.engine.begin() as connection:
            if "description" not in columns:
                connection.exec_driver_sql("ALTER TABLE product ADD COLUMN description TEXT DEFAULT ''")
            if "category" not in columns:
                connection.exec_driver_sql("ALTER TABLE product ADD COLUMN category VARCHAR(80) DEFAULT 'General'")
            if "subcategory" not in columns:
                connection.exec_driver_sql("ALTER TABLE product ADD COLUMN subcategory VARCHAR(80) DEFAULT ''")
    if "sale" in inspector.get_table_names():
        sale_columns = {col["name"] for col in inspector.get_columns("sale")}
        with db.engine.begin() as connection:
            for column, definition in [("product_name", "VARCHAR(180) DEFAULT ''"), ("quantity", "INTEGER DEFAULT 1"), ("buyer_name", "VARCHAR(140) DEFAULT ''"), ("buyer_phone", "VARCHAR(40) DEFAULT ''"), ("buyer_email", "VARCHAR(180) DEFAULT ''")]:
                if column not in sale_columns:
                    connection.exec_driver_sql(f"ALTER TABLE sale ADD COLUMN {column} {definition}")
    if "user" in inspector.get_table_names():
        user_columns = {col["name"] for col in inspector.get_columns("user")}
        with db.engine.begin() as connection:
            for column, definition in [("public_phone", "VARCHAR(40) DEFAULT ''"), ("whatsapp_number", "VARCHAR(40) DEFAULT ''"), ("business_location", "VARCHAR(180) DEFAULT ''"), ("contact_hours", "VARCHAR(120) DEFAULT ''")]:
                if column not in user_columns:
                    connection.exec_driver_sql(f"ALTER TABLE user ADD COLUMN {column} {definition}")
            if "subscription_active" not in user_columns:
                connection.exec_driver_sql("ALTER TABLE user ADD COLUMN subscription_active BOOLEAN NOT NULL DEFAULT 0")
            if "subscription_expires_at" not in user_columns:
                connection.exec_driver_sql("ALTER TABLE user ADD COLUMN subscription_expires_at DATETIME")
            if "customer_addon_requested" not in user_columns:
                connection.exec_driver_sql("ALTER TABLE user ADD COLUMN customer_addon_requested BOOLEAN NOT NULL DEFAULT 0")
            if "customer_addon_active" not in user_columns:
                connection.exec_driver_sql("ALTER TABLE user ADD COLUMN customer_addon_active BOOLEAN NOT NULL DEFAULT 0")
            if "customer_addon_expires_at" not in user_columns:
                connection.exec_driver_sql("ALTER TABLE user ADD COLUMN customer_addon_expires_at DATETIME")

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG","0")=="1", host="127.0.0.1", port=int(os.getenv("PORT","5000")))
