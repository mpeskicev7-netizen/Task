from flask import Flask, render_template, url_for, request, redirect, flash
from flask_login import UserMixin, LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
import qrcode
import uuid
from flask import jsonify
import os

main = Flask(__name__)
main.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///blog.db'
main.secret_key = "secret-key"
db = SQLAlchemy(main)
BASE_URL = "https://paiot-188-128-68-184.run.pinggy-free.link"

login_manager = LoginManager()
login_manager.init_app(main)
login_manager.login_view = 'login'

QR_DIR = os.path.join(main.root_path, 'static', 'qr')
os.makedirs(QR_DIR, exist_ok=True)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    name_acc = db.Column(db.String(150), nullable=False)
    game_id = db.Column(db.Integer, unique=True, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    uc_amount = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Integer, nullable=False)
    paid = db.Column(db.Boolean, default=False)


@main.route('/')
def index():
    packs = [
        {"uc": 60,   "price": 99},
        {"uc": 325,  "price": 449},
        {"uc": 660,  "price": 899},
        {"uc": 1800, "price": 2199},
        {"uc": 3850, "price": 4499},
        {"uc": 8100, "price": 8999},
    ]
    return render_template("index.html", packs=packs)


@main.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        name_acc = request.form['name_acc']
        game_id = request.form['game_id']

        if User.query.filter_by(email=email).first():
            flash("Такой email уже зарегистрирован")
            return redirect(url_for('register'))
        if User.query.filter_by(game_id=game_id).first():
            flash("Такой game_id уже существует")
            return redirect(url_for('register'))

        user = User(email=email, name_acc=name_acc, game_id=game_id)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)

        next_page = request.args.get('next')
        return redirect(next_page or url_for('index'))
    return render_template("register.html")


@main.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        flash("Неверный email или пароль")
    return render_template("login.html")


@main.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@main.route('/buy/<int:uc>')
@login_required
def buy(uc):
    prices = {60:99, 325:449, 660:899, 1800:2199, 3850:4499, 8100:8999}
    price = prices.get(uc)
    if not price:
        return redirect(url_for('index'))

    token = uuid.uuid4().hex
    order = Order(token=token, user_id=current_user.id, uc_amount=uc, price=price)
    db.session.add(order)
    db.session.commit()

    pay_url = f"{BASE_URL}/pay/{token}"
    img = qrcode.make(pay_url)
    img_path = os.path.join(QR_DIR, f"{token}.png")
    img.save(img_path)

    return render_template("buy.html", order=order, qr_file=f"qr/{token}.png")


@main.route('/pay/<token>')
def pay_confirm(token):
    order = Order.query.filter_by(token=token).first_or_404()
    if not order.paid:
        order.paid = True
        db.session.commit()
    
    order_user = User.query.get(order.user_id)
    
    return render_template("paid.html", order=order, order_user=order_user)


@main.route('/status/<token>')
def status(token):
    order = Order.query.filter_by(token=token).first_or_404()
    return jsonify({"paid": order.paid})


@main.route('/profile')
@login_required
def profile():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.id.desc()).all()
    return render_template("profile.html", orders=orders)


@main.route('/change_password', methods=['POST'])
@login_required
def change_password():
    old_password = request.form.get('old_password')
    new_password = request.form.get('new_password')
    
    if not current_user.check_password(old_password):
        flash("Старый пароль введен неверно")
        return redirect(url_for('profile'))
        
    current_user.set_password(new_password)
    db.session.commit()
    flash("Пароль успешно изменен!")
    return redirect(url_for('profile'))


if __name__ == "__main__":
    main.run(debug=True, host='0.0.0.0', port=5000)