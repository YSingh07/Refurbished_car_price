from flask import Flask, render_template, request, redirect, url_for, flash,abort
from flask_sqlalchemy import SQLAlchemy
import pandas as pd
import joblib
import os
from werkzeug.utils import secure_filename
from flask_login import (
    UserMixin, LoginManager, login_user,
    login_required, logout_user, current_user
)
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime  # <-- ADD THIS
from sqlalchemy.exc import IntegrityError
from dotenv import load_dotenv

from sqlalchemy.engine import URL




# ----------------- Flask App -----------------
app = Flask(__name__)

load_dotenv()


app.config['SECRET_KEY'] = os.getenv("SECRET_KEY")  # Needed for sessions

# ----------------- Database Config -----------------

connection_string = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=DESKTOP-H2BHSDD\\MSSQLSERVER_2;"
    "DATABASE=car_sale;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)
database_url = URL.create(
    "mssql+pyodbc",
    query={"odbc_connect": connection_string}
)

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# ----------------- File Upload Config -----------------
UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# ----------------- ML Model -----------------
model = joblib.load("model/car_price_model.pkl")
label_encoders = joblib.load("model/label_encoders.pkl")

# Dataset for dropdowns
df = pd.read_csv("car_resale_prices_.csv")
df["engine_capacity"] = pd.to_numeric(
    df["engine_capacity"].astype(str).str.replace("cc", "").str.strip(),
    errors="coerce"
).fillna(0)
df["kms_driven"] = pd.to_numeric(df["kms_driven"], errors="coerce").fillna(0)
df["seats"] = pd.to_numeric(df["seats"], errors="coerce").fillna(0)

model_columns = [
    "full_name", "engine_capacity", "kms_driven",
    "owner_type", "city", "fuel_type", "seats"
]

# ------------------ User DB ------------------
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(15), nullable=True)  # 📞 New column
    role = db.Column(db.String(20), nullable=False, default="user")  # 👤 New column
    password = db.Column(db.String(200), nullable=False)

    # One-to-many relationship: User -> Cars
    cars = db.relationship('Car', backref='owner', lazy=True)


# ----------------- Car DB Model -----------------
class Car(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100))
    engine_capacity= db.Column(db.Integer)
    city = db.Column(db.String(100))
    owner_type = db.Column(db.String(50))
    fuel_type = db.Column(db.String(50))
    seats = db.Column(db.Integer)
    kms_driven = db.Column(db.Integer)
    predicted_price = db.Column(db.Float)
    is_sold = db.Column(db.Boolean, default=False)   # ✅ default False
    image_url = db.Column(db.String(255))
    image1 = db.Column(db.String(200), nullable=True)
    image2 = db.Column(db.String(200), nullable=True)
    image3 = db.Column(db.String(200), nullable=True)
    image4 = db.Column(db.String(200), nullable=True)

    # Foreign Key → User.id
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    
    
 #--------message DB model------------------

# ----------------- Message DB Model -----------------
class UserMessage(db.Model):   # <-- Renamed
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    car_id = db.Column(db.Integer, db.ForeignKey('car.id'))
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sender = db.relationship("User", foreign_keys=[sender_id])
    receiver = db.relationship("User", foreign_keys=[receiver_id])
    car = db.relationship("Car", backref="messages")



# ----------------- Create DB -----------------
with app.app_context():
    db.create_all()

# ----------------- Authentication -----------------
login_manager = LoginManager(app)
login_manager.login_view = "login"  # redirect to login if not authenticated

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Flask-Mail setup
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = "brandnewrefurbishedcars@gmail.com"      # <-- change
app.config['MAIL_PASSWORD'] = "yise eqsq ujww tlir"         # <-- change
mail = Mail(app)

def send_email(subject, recipients, body):
    msg = Message(subject, sender=app.config['MAIL_USERNAME'], recipients=recipients)
    msg.body = body
    mail.send(msg)






# ----------------- Routes -----------------
@app.route("/")
def home():
    cars = Car.query.filter_by(is_sold=False).all()   # ✅ Only unsold cars
    return render_template("home_new.html", cars=cars)


# -------- Register --------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form["password"]

        hashed_pw = generate_password_hash(password, method="pbkdf2:sha256")

        role = "user"
        if current_user.is_authenticated and current_user.role == "admin":
            role = request.form.get("role", "user")

        new_user = User(username=username, email=email, phone=phone,
                        password=hashed_pw, role=role)
        try:
            db.session.add(new_user)
            db.session.commit()
            flash("Registration successful!", "success")
            return redirect(url_for("login"))
        except IntegrityError:
            db.session.rollback()
            flash("An account with this email already exists.", "danger")
            return redirect(url_for("register"))

    return render_template("register.html")





# -------- Login --------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for("home"))
        return "Invalid credentials", 401

    return render_template("login.html")

# -------- Logout --------
@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))

# -------- Sell --------
@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    try:
        engine_cap_options = sorted(df["engine_capacity"].unique())
        full_name_options = list(label_encoders["full_name"].classes_)
        owner_options = list(label_encoders["owner_type"].classes_)
        city_options = list(label_encoders["city"].classes_)
        fuel_options = list(label_encoders["fuel_type"].classes_)

        if request.method == "POST":
            form_data = {col: request.form.get(col, "") for col in model_columns}
            action = request.form.get("action")

            # Handle image upload
            image_file = request.files.get("image_file")
            image_url = ""
            if image_file and image_file.filename != "":
                filename = secure_filename(image_file.filename)
                filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                image_file.save(filepath)
                image_url = f"static/uploads/{filename}"

            df_input = pd.DataFrame([form_data])

            # Numeric conversion
            numeric_cols = ["kms_driven", "engine_capacity", "seats"]
            for col in numeric_cols:
                df_input[col] = pd.to_numeric(df_input[col], errors="coerce").fillna(0)

            # Label encoding
            for col in label_encoders:
                if col in df_input:
                    df_input[col] = label_encoders[col].transform(df_input[col])

            # Predict price
            prediction = float(model.predict(df_input)[0])

            if action == "predict":
                return render_template(
                    "sell.html",
                    prediction_text=f"✅ Estimated Price: ₹{prediction:,.2f}",
                    engine_cap_options=engine_cap_options,
                    full_name_options=full_name_options,
                    owner_options=owner_options,
                    city_options=city_options,
                    fuel_options=fuel_options
                )

            elif action == "save":
                # Handle multiple image uploads
                image_urls = []
                for i in range(1, 5):  # image1 to image4
                    image_file = request.files.get(f"image{i}")
                    if image_file and image_file.filename != "":
                        filename = secure_filename(image_file.filename)
                        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                        image_file.save(filepath)
                        image_urls.append(filename)
                    else:
                        image_urls.append("")  # if not uploaded, leave blank

                car = Car(
                    full_name=form_data["full_name"],
                    kms_driven=float(form_data["kms_driven"]),
                    engine_capacity=float(form_data["engine_capacity"]),
                    owner_type=form_data["owner_type"],
                    city=form_data["city"],
                    fuel_type=form_data["fuel_type"],
                    seats=float(form_data["seats"]),
                    predicted_price=prediction,
                    image_url=image_url,
                    image1=image_urls[0],
                    image2=image_urls[1],
                    image3=image_urls[2],
                    image4=image_urls[3],
                    user_id=current_user.id
                )
                db.session.add(car)
                db.session.commit()
                return redirect(url_for("success", car_id=car.id))


        return render_template(
            "sell.html",
            engine_cap_options=engine_cap_options,
            full_name_options=full_name_options,
            owner_options=owner_options,
            city_options=city_options,
            fuel_options=fuel_options
        )

    except Exception as e:
        return f"Error: {e}", 500

# -------- Success --------
@app.route("/success/<int:car_id>")
@login_required
def success(car_id):
    car = Car.query.get_or_404(car_id)
    return render_template("success.html", car=car)

# -------- Buy --------
@app.route("/buy")
@app.route("/buy")
def buy():
    search = request.args.get("search", "").lower()
    min_price = request.args.get("min_price", type=float)
    max_price = request.args.get("max_price", type=float)
    
    query = Car.query.filter_by(is_sold=False)   # ✅ keep query object, no .all() here

    # Search filter
    if search:
        query = query.filter(
            (Car.full_name.ilike(f"%{search}%")) |
            (Car.city.ilike(f"%{search}%")) |
            (Car.fuel_type.ilike(f"%{search}%"))
        )

    # Price filter
    if min_price is not None:
        query = query.filter(Car.predicted_price >= min_price)
    if max_price is not None:
        query = query.filter(Car.predicted_price <= max_price)

    cars = query.all()   # ✅ now safe
    return render_template("buy.html", cars=cars)



#-----------car info--------------------
@app.route('/car/<int:car_id>', methods=['GET', 'POST'])
@login_required
def car_info(car_id):
    car = Car.query.get_or_404(car_id)

    if request.method == 'POST':
        message_text = f"{current_user.username} is interested in your car: {car.full_name}"

        # Find admin (optional)
        admin = User.query.filter_by(role="admin").first()

        # Message for Admin
        if admin:
            msg_admin = UserMessage(
                sender_id=current_user.id,
                receiver_id=admin.id,
                car_id=car.id,
                message=message_text
            )
            db.session.add(msg_admin)

        # Message for Seller
        msg_seller = UserMessage(
            sender_id=current_user.id,
            receiver_id=car.user_id,
            car_id=car.id,
            message=message_text
        )
        db.session.add(msg_seller)

        db.session.commit()

        # Send Email Notifications (if emails exist)
        recipients = []
        if admin and admin.email:
            recipients.append(admin.email)
        if car.owner and car.owner.email:
            recipients.append(car.owner.email)

        if recipients:
            try:
                send_email(
                    subject="Car Purchase Interest",
                    recipients=recipients,
                    body=f"{message_text}\n\nBuyer contact: {current_user.email}"
                )
            except Exception as e:
                # Avoid breaking the flow if email fails
                app.logger.warning(f"Email send failed: {e}")

        flash("Your interest has been sent to Admin and Seller!", "success")
        return redirect(url_for('home'))

    return render_template("car_info.html", car=car)

#------------test email------------------------------------

@app.route("/test_email")
def test_email():
    try:
        send_email(
            subject="Test Email from Flask",
            recipients=["yourpersonalemail@gmail.com"],  # put your own email here
            body="Hello! This is a test email from Flask-Mail setup."
        )
        return "✅ Test email sent successfully!"
    except Exception as e:
        return f"❌ Failed to send email: {e}"
    
# test is shown here   http://127.0.0.1:5000/test_email


#--------------admin toggle sold-----------------
@app.route("/toggle_sold/<int:car_id>", methods=["POST"])
@login_required
def toggle_sold(car_id):
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    car = Car.query.get_or_404(car_id)
    car.is_sold = not car.is_sold   # ✅ toggle True/False
    db.session.commit()

    if car.is_sold:
        flash(f"{car.full_name} marked as SOLD", "success")
    else:
        flash(f"{car.full_name} marked as AVAILABLE", "info")

    return redirect(url_for("admin_report"))

# -------- Admin Report --------
@app.route("/admin/reports")
@login_required
def admin_report():
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    # Get all cars with seller info
    cars = Car.query.join(User, Car.user_id == User.id).add_columns(
        Car.id, Car.full_name, Car.city, Car.fuel_type, Car.predicted_price,
        Car.is_sold, Car.image_url,
        User.username.label("seller_name"), User.email.label("seller_email")
    ).all()

    report_data = []
    for car in cars:
        # Fetch unique buyers for this car
        buyer_rows = (
            db.session.query(User.username, User.email)
            .join(UserMessage, User.id == UserMessage.sender_id)
            .filter(UserMessage.car_id == car.id)
            .distinct()
            .all()
        )

        buyers = [{"name": b[0], "email": b[1]} for b in buyer_rows]

        report_data.append({
            "car": car,
            "buyers": buyers
        })

    return render_template("admin_reports.html", report_data=report_data)





# ----------------- Run -----------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
