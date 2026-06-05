from app import app, db, User
from werkzeug.security import generate_password_hash

with app.app_context():
    # Проверяем, нет ли уже админа
    existing = User.query.filter_by(email='admin@example.com').first()
    if not existing:
        admin = User(
            email='admin@example.com',
            password_hash=generate_password_hash('123456'),
            role='admin',
            name='Админ'
        )
        db.session.add(admin)
        db.session.commit()
        print('Админ создан!')
    else:
        print('Админ уже существует')