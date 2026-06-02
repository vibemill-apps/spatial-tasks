import os
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///spatial_todo.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ---------- MODELS ----------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.String(500), default='')
    location = db.Column(db.String(100), default='')
    completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=db.func.now())
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    user = db.relationship('User', backref=db.backref('tasks', lazy=True))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------- SEED DEMO USER ----------
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='demo').first():
        demo = User(username='demo')
        demo.set_password('demo')
        db.session.add(demo)
        db.session.commit()

# ---------- ROUTES ----------
@app.route('/')
@login_required
def index():
    location_filter = request.args.get('location', '')
    query = Task.query.filter_by(user_id=current_user.id)
    if location_filter:
        query = query.filter_by(location=location_filter)
    tasks = query.order_by(Task.created_at.desc()).all()
    # Get distinct locations for filter dropdown
    locations = [loc[0] for loc in db.session.query(Task.location).filter(Task.user_id == current_user.id).distinct().all() if loc[0]]
    return render_template('index.html', tasks=tasks, locations=locations, current_filter=location_filter)

@app.route('/add', methods=['POST'])
@login_required
def add_task():
    title = request.form.get('title', '').strip()
    location = request.form.get('location', '').strip()
    description = request.form.get('description', '').strip()
    if not title:
        flash('Title is required.', 'danger')
        return redirect(url_for('index'))
    task = Task(title=title, location=location, description=description, user_id=current_user.id)
    db.session.add(task)
    db.session.commit()
    flash('Task added!', 'success')
    return redirect(url_for('index'))

@app.route('/delete/<int:task_id>', methods=['POST'])
@login_required
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.user_id != current_user.id:
        flash('Not authorized.', 'danger')
        return redirect(url_for('index'))
    db.session.delete(task)
    db.session.commit()
    flash('Task deleted.', 'info')
    return redirect(url_for('index'))

@app.route('/toggle/<int:task_id>', methods=['POST'])
@login_required
def toggle_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.user_id != current_user.id:
        flash('Not authorized.', 'danger')
        return redirect(url_for('index'))
    task.completed = not task.completed
    db.session.commit()
    flash('Task updated.', 'success')
    return redirect(url_for('index'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)
