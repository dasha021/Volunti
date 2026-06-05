from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

user_badges = db.Table('user_badges',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('badge_id', db.Integer, db.ForeignKey('badge.id'), primary_key=True)
)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # volunteer, nko, admin

    name = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    city = db.Column(db.String(100))

    org_name = db.Column(db.String(200))
    org_description = db.Column(db.Text)

    interests = db.Column(db.String(300))
    skills = db.Column(db.String(300))   # навыки волонтёра (через запятую)
    xp = db.Column(db.Integer, default=0)
    level = db.Column(db.Integer, default=1)

    tasks = db.relationship('Task', backref='author', lazy=True)
    responses = db.relationship('Response', backref='volunteer', lazy=True)
    badges = db.relationship('Badge', secondary=user_badges, backref='users')
    posts = db.relationship('Post', backref='author', lazy=True)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    date = db.Column(db.Date, nullable=False)
    location = db.Column(db.String(200))
    volunteers_needed = db.Column(db.Integer, default=1)
    hours = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default='open')  # open, closed
    tags = db.Column(db.String(300))
    required_skills = db.Column(db.String(300))   # требуемые навыки (через запятую)
    predicted_volunteers = db.Column(db.Integer, nullable=True)
    risk_level = db.Column(db.String(20), nullable=True)

    responses = db.relationship('Response', backref='task', lazy=True)

class Response(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=False)
    volunteer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, accepted, rejected, completed
    verified_at = db.Column(db.DateTime, nullable=True)

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=False)
    volunteer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    nko_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)

    task = db.relationship('Task', backref='reviews')
    volunteer = db.relationship('User', foreign_keys=[volunteer_id], backref='reviews_given')
    nko = db.relationship('User', foreign_keys=[nko_id], backref='reviews_received')

class Badge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(200))
    icon = db.Column(db.String(50))
    required_xp = db.Column(db.Integer, default=0)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    is_read = db.Column(db.Boolean, default=False)

    sender = db.relationship('User', foreign_keys=[sender_id], backref='messages_sent')
    recipient = db.relationship('User', foreign_keys=[recipient_id], backref='messages_received')
    task = db.relationship('Task', backref='messages')

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=True)
    content = db.Column(db.Text, nullable=False)
    photo = db.Column(db.String(200))  # путь к фото
    created_at = db.Column(db.DateTime, default=datetime.now)

    task = db.relationship('Task', backref='posts')