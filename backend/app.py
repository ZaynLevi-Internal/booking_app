from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from models import db, User, Property, Booking
from functools import wraps
from dotenv import load_dotenv
import os


load_dotenv()

app = Flask(__name__,template_folder="../frontend/templates",static_folder="../frontend/static")
app.config['SECRET_KEY']=os.getenv("SECRET_KEY")
app.config['SQLALCHEMY_DATABASE_URI']=os.getenv("DATABASE_URI")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS']=False


#Init extensions
print("DATABASE_URI =", os.getenv("DATABASE_URI"))

db.init_app(app)
bcrypt = Bcrypt(app)

login_manager = LoginManager()
login_manager.login_view="login"
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

#signup

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("Email already registered")
            return redirect(url_for('signup'))

        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')

        user = User(
            name=name,
            email=email,
            password=hashed_pw,
            role="user"
        )
        db.session.add(user)
        db.session.commit()

        login_user(user)
        return redirect(url_for('index'))

    return render_template('auth/signup.html')

#login_route
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)

            # 👑 ADMIN REDIRECT
            if user.role == "admin":
                return redirect(url_for('admin_dashboard'))

            # 👤 NORMAL USER REDIRECT
            return redirect(url_for('index'))

        else:
            flash("Invalid email or password", "danger")

    return render_template('auth/login.html')

#logout_route
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

#lands
@app.route('/lands')
def lands():
    properties = Property.query.filter_by(type="land").all()
    return render_template('properties.html', properties=properties, page_title="Lands")

#flats
@app.route('/flats')
def flats():
    properties = Property.query.filter_by(type="flat").all()
    return render_template('properties.html', properties=properties, page_title="Flats")

# independent houses
@app.route('/independent-houses')
def independent_houses():
    properties = Property.query.filter_by(type="independent_house").all()

    bookings = Booking.query.filter_by(status="paid").all()
    booked_property_ids = {b.property_id for b in bookings}

    return render_template(
        'properties.html',
        properties=properties,
        page_title="Independent Houses",
        selected_type="independent_house",
        booked_property_ids=booked_property_ids
    )



#properties
@app.route('/property/<int:property_id>')
def property_details(property_id):
    property = Property.query.get_or_404(property_id)
    return render_template('property_details.html', property=property)

#subscription
@app.route("/subscription")
@login_required
def subscription():
    return render_template("subscription.html")

@app.route("/subscription/payment")
@login_required
def subscription_payment():
    return render_template("subscription_payment.html")


@app.route("/subscription/activate", methods=["POST"])
@login_required
def activate_subscription():
    current_user.is_subscribed = True
    db.session.commit()
    return redirect(url_for("index"))

#book
@app.route('/book/<int:property_id>')
@login_required
def book_property(property_id):
    property = Property.query.get_or_404(property_id)

    booking = Booking(
        user_id=current_user.id,
        property_id=property.id,
        status="pending"
    )
    db.session.add(booking)
    db.session.commit()

    return redirect(url_for('payment', booking_id=booking.id))

#payment 
@app.route('/payment/<int:booking_id>', methods=['GET', 'POST'])
@login_required
def payment(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    property = Property.query.get(booking.property_id)

    if request.method == 'POST':
        booking.status = "paid"
        booking.payment_id = "DUMMY_PAY_12345"
        db.session.commit()

        return redirect(url_for('booking_success'))

    return render_template('payment.html', booking=booking, property=property)

#payments_success
@app.route('/booking/success')
@login_required
def booking_success():
    return render_template('booking_success.html')

#my_bookings
@app.route('/my-bookings')
@login_required
def user_bookings():
    bookings = Booking.query.filter_by(user_id=current_user.id).all()
    return render_template('my_bookings.html', bookings=bookings)

#admin

def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            abort(403)
        return func(*args, **kwargs)
    return wrapper

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    properties = Property.query.all()
    bookings = Booking.query.filter_by(status="paid").all()

    booked_property_ids = {b.property_id for b in bookings}

    return render_template(
        'admin/dashboard.html',
        properties=properties,
        bookings=bookings,
        booked_property_ids=booked_property_ids
    )

#admin/property_add

@app.route('/admin/property/add', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_add_property():
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        location = request.form['location']
        price = request.form['price']
        type_ = request.form['type']
        image = request.form['image']

        property = Property(
            title=title,
            description=description,
            location=location,
            price=price,
            type=type_,
            image=image
        )

        db.session.add(property)
        db.session.commit()

        return redirect(url_for('admin_dashboard'))

    return render_template('admin/add_property.html')

@app.route('/admin/property/edit/<int:property_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_edit_property(property_id):
    property = Property.query.get_or_404(property_id)

    if request.method == 'POST':
        property.title = request.form['title']
        property.description = request.form['description']
        property.location = request.form['location']
        property.price = request.form['price']
        property.type = request.form['type']
        property.image = request.form['image']

        db.session.commit()
        return redirect(url_for('admin_dashboard'))

    return render_template('admin/edit_property.html', property=property)

@app.route('/admin/property/delete/<int:property_id>', methods=['POST'])
@login_required
@admin_required
def admin_delete_property(property_id):
    property = Property.query.get_or_404(property_id)

    db.session.delete(property)
    db.session.commit()

    return redirect(url_for('admin_dashboard'))



# Create DB
with app.app_context():
    db.create_all()
# Home route
@app.route('/')
def index():
    return render_template('index.html')

if __name__ == "__main__":
    app.run(debug=True)
