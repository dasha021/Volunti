from app import app          # импортируем только app
from models import db, User  # db и User из models
from werkzeug.security import generate_password_hash

with app.app_context():
    # Администратор
    admin = User(
        email='admin@example.com',
        password_hash=generate_password_hash('123456'),
        role='admin',
        name='Админ',
        is_verified=True
    )
    # НКО
    nko = User(
        email='fond-dobra@test.ru',
        password_hash=generate_password_hash('123456'),
        role='nko',
        org_name='Фонд "Добрые руки"',
        org_description='Помогаем детям и пожилым людям.',
        is_verified=True
    )
    # Волонтёр
    volunteer = User(
        email='volunteer@test.ru',
        password_hash=generate_password_hash('123456'),
        role='volunteer',
        name='Анна',
        phone='+79001234567',
        city='Москва',
        is_verified=True
    )

    db.session.add_all([admin, nko, volunteer])
    db.session.commit()
    print('Пользователи созданы!')