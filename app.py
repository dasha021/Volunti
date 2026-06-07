from flask import Flask, render_template, redirect, url_for, flash, request, make_response
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, Task, Response, Review, Message, Badge, Post
from forms import RegistrationForm, LoginForm, EditProfileForm, TaskForm, ReviewForm, PostForm
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
from fpdf import FPDF
import os
from werkzeug.utils import secure_filename
from sqlalchemy import or_, func

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///volunteer.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ---------- Простая эвристика для прогноза ----------
def predict_volunteers(dayofweek, month, volunteers_needed):
    base = volunteers_needed * 0.6
    if dayofweek in (5, 6):
        base *= 1.3
    if month in (6, 7, 8):
        base *= 1.2
    import random
    noise = random.uniform(-0.1, 0.1) * volunteers_needed
    pred = int(round(base + noise))
    pred = max(0, min(pred, volunteers_needed))
    ratio = pred / volunteers_needed if volunteers_needed > 0 else 0
    if ratio >= 0.7:
        risk = 'low'
    elif ratio >= 0.4:
        risk = 'medium'
    else:
        risk = 'high'
    return pred, risk

# ---------- Аутентификация ----------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated or current_user.role != role:
                flash('Доступ запрещён.', 'danger')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def check_badges(user):
    if user.role != 'volunteer':
        return
    all_badges = Badge.query.all()
    for badge in all_badges:
        if badge not in user.badges and user.xp >= badge.required_xp:
            user.badges.append(badge)
    db.session.commit()

# ---------- Главная (с поиском, фильтрами и рекомендациями) ----------
@app.route('/')
def index():
    q = request.args.get('q', '').strip()
    city_filter = request.args.get('city', '').strip()
    tags_filter = request.args.get('tags', '').strip()
    date_from = request.args.get('date_from', '').strip()
    date_to = request.args.get('date_to', '').strip()
    skills_filter = request.args.get('skills', '').strip()
    sort_by = request.args.get('sort_by', 'date_asc')

    query = Task.query.join(User, Task.user_id == User.id).filter(Task.status == 'open')

    if q:
        keywords = q.lower().split()
        for word in keywords:
            word_pattern = f"%{word}%"
            query = query.filter(
                or_(
                    func.lower(Task.title).like(word_pattern),
                    func.lower(Task.tags).like(word_pattern),
                    func.lower(Task.required_skills).like(word_pattern),
                    func.lower(User.org_name).like(word_pattern)
                )
            )

    if city_filter:
        query = query.filter(func.lower(User.city) == city_filter.lower())

    if tags_filter:
        query = query.filter(func.lower(Task.tags).like(f"%{tags_filter.lower()}%"))

    if skills_filter:
        query = query.filter(func.lower(Task.required_skills).like(f"%{skills_filter.lower()}%"))

    if date_from:
        try:
            d_from = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(Task.date >= d_from)
        except ValueError:
            pass

    if date_to:
        try:
            d_to = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(Task.date <= d_to)
        except ValueError:
            pass

    if sort_by == 'date_asc':
        query = query.order_by(Task.date.asc())
    elif sort_by == 'date_desc':
        query = query.order_by(Task.date.desc())
    elif sort_by == 'volunteers_asc':
        query = query.order_by(Task.volunteers_needed.asc())
    elif sort_by == 'volunteers_desc':
        query = query.order_by(Task.volunteers_needed.desc())
    else:
        query = query.order_by(Task.date.asc())

    tasks = query.all()

    if q or city_filter or tags_filter or date_from or date_to or skills_filter:
        show_recommended = False
    else:
        show_recommended = True

    if show_recommended and current_user.is_authenticated and current_user.role == 'volunteer':
        user_tags = set(tag.strip().lower() for tag in (current_user.interests or '').split(',') if tag.strip())
        user_skills = set(skill.strip().lower() for skill in (current_user.skills or '').split(',') if skill.strip())
        all_open_tasks = Task.query.filter_by(status='open').all()
        recommended_interests = []
        recommended_skills = []
        other = []
        for task in all_open_tasks:
            task_tags = set(tag.strip().lower() for tag in (task.tags or '').split(',') if tag.strip())
            task_skills = set(skill.strip().lower() for skill in (task.required_skills or '').split(',') if skill.strip())
            if user_skills & task_skills:
                recommended_skills.append(task)
            elif user_tags & task_tags:
                recommended_interests.append(task)
            else:
                other.append(task)
        return render_template('index.html',
                               recommended_interests=recommended_interests,
                               recommended_skills=recommended_skills,
                               other=other,
                               show_recommended=True,
                               tasks=[])
    else:
        return render_template('index.html',
                               tasks=tasks,
                               show_recommended=False,
                               search_query=q,
                               city_filter=city_filter,
                               tags_filter=tags_filter,
                               date_from=date_from,
                               date_to=date_to,
                               skills_filter=skills_filter,
                               sort_by=sort_by)

# ---------- Регистрация, вход, профиль и т.д. ----------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = RegistrationForm()
    if form.validate_on_submit():
        hashed_password = generate_password_hash(form.password.data)
        user = User(
            email=form.email.data,
            password_hash=hashed_password,
            role=form.role.data,
            name=form.name.data if form.role.data == 'volunteer' else None,
            phone=form.phone.data if form.role.data == 'volunteer' else None,
            city=form.city.data if form.role.data == 'volunteer' else None,
            interests=form.interests.data if form.role.data == 'volunteer' else None,
            skills=form.skills.data if form.role.data == 'volunteer' else None,
            org_name=form.org_name.data if form.role.data == 'nko' else None,
            org_description=form.org_description.data if form.role.data == 'nko' else None
        )
        db.session.add(user)
        db.session.commit()
        flash('Регистрация успешна! Теперь войдите.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            login_user(user)
            flash('Вы вошли в систему.', 'success')
            return redirect(url_for('index'))
        else:
            flash('Неверный email или пароль.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('index'))

@app.route('/profile')
@login_required
def profile():
    total_hours = 0
    verified_hours = 0
    if current_user.role == 'volunteer':
        completed = Response.query.filter_by(volunteer_id=current_user.id, status='completed').all()
        total_hours = sum(r.task.hours for r in completed if r.task)
        verified_hours = sum(r.task.hours for r in completed if r.task and r.verified_at is not None)
    return render_template('profile.html', user=current_user, total_hours=total_hours, verified_hours=verified_hours)

@app.route('/edit_profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    form = EditProfileForm(obj=current_user)
    if form.validate_on_submit():
        if current_user.role == 'volunteer':
            current_user.name = form.name.data
            current_user.phone = form.phone.data
            current_user.city = form.city.data
            current_user.interests = form.interests.data
            current_user.skills = form.skills.data
        elif current_user.role == 'nko':
            current_user.org_name = form.org_name.data
            current_user.org_description = form.org_description.data
        db.session.commit()
        flash('Профиль обновлён.', 'success')
        return redirect(url_for('profile'))
    return render_template('edit_profile.html', form=form, user=current_user)

@app.route('/create_task', methods=['GET', 'POST'])
@login_required
@role_required('nko')
def create_task():
    form = TaskForm()
    if form.validate_on_submit():
        dayofweek = form.date.data.weekday()
        month = form.date.data.month
        pred_vol, risk = predict_volunteers(dayofweek, month, form.volunteers_needed.data)
        task = Task(
            user_id=current_user.id,
            title=form.title.data,
            description=form.description.data,
            date=form.date.data,
            location=form.location.data,
            volunteers_needed=form.volunteers_needed.data,
            hours=form.hours.data,
            tags=form.tags.data,
            required_skills=form.required_skills.data,
            status='open',
            predicted_volunteers=pred_vol,
            risk_level=risk
        )
        db.session.add(task)
        db.session.commit()
        flash('Задача создана!', 'success')
        return redirect(url_for('index'))
    return render_template('create_task.html', form=form)

@app.route('/task/<int:task_id>')
def task_detail(task_id):
    task = Task.query.get_or_404(task_id)
    user_response = None
    if current_user.is_authenticated and current_user.role == 'volunteer':
        user_response = Response.query.filter_by(task_id=task.id, volunteer_id=current_user.id).first()
    accepted_count = Response.query.filter_by(task_id=task.id, status='accepted').count()
    return render_template('task_detail.html', task=task, user_response=user_response, accepted_count=accepted_count)

@app.route('/respond/<int:task_id>', methods=['POST'])
@login_required
@role_required('volunteer')
def respond(task_id):
    task = Task.query.get_or_404(task_id)
    existing = Response.query.filter_by(task_id=task.id, volunteer_id=current_user.id).first()
    if existing:
        return "<span class='text-warning'>Вы уже откликнулись</span>"
    if task.status != 'open':
        return "<span class='text-danger'>Задача недоступна</span>"
    response = Response(task_id=task.id, volunteer_id=current_user.id, status='pending')
    db.session.add(response)
    db.session.commit()
    return render_template('fragments/respond_button.html', task=task, user_response=response)

@app.route('/my_responses')
@login_required
@role_required('nko')
def my_responses():
    responses = Response.query.join(Task).filter(Task.user_id == current_user.id).all()
    return render_template('my_responses.html', responses=responses)

@app.route('/response/<int:response_id>/<action>', methods=['POST'])
@login_required
@role_required('nko')
def handle_response(response_id, action):
    resp = Response.query.get_or_404(response_id)
    if resp.task.user_id != current_user.id:
        return "Нет прав", 403
    if action == 'accept':
        resp.status = 'accepted'
        task = resp.task
        if task.volunteers_needed > 0:
            task.volunteers_needed -= 1
        db.session.commit()
        return "<span class='text-success'>Принято</span>"
    elif action == 'reject':
        resp.status = 'rejected'
        db.session.commit()
        return "<span class='text-danger'>Отклонено</span>"
    return "Неверное действие", 400

@app.route('/task/<int:task_id>/complete', methods=['POST'])
@login_required
@role_required('nko')
def complete_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.user_id != current_user.id:
        flash('Вы не являетесь автором задачи.', 'danger')
        return redirect(url_for('task_detail', task_id=task.id))
    if task.status != 'open':
        flash('Задачу можно завершить только в статусе "открыта".', 'warning')
        return redirect(url_for('task_detail', task_id=task.id))
    task.status = 'closed'
    accepted = Response.query.filter_by(task_id=task.id, status='accepted').all()
    now = datetime.now()
    for r in accepted:
        r.status = 'completed'
        r.verified_at = now
        volunteer = r.volunteer
        volunteer.xp += task.hours * 10
        new_level = volunteer.xp // 100 + 1
        if new_level > volunteer.level:
            volunteer.level = new_level
        check_badges(volunteer)
    db.session.commit()
    flash(f'Задача "{task.title}" завершена. Часы волонтёров верифицированы.', 'success')
    return redirect(url_for('task_detail', task_id=task.id))

@app.route('/response/<int:response_id>/cancel', methods=['POST'])
@login_required
@role_required('volunteer')
def cancel_response(response_id):
    resp = Response.query.get_or_404(response_id)
    if resp.volunteer_id != current_user.id:
        flash('Чужой отклик нельзя отменить.', 'danger')
        return redirect(url_for('volunteer_responses'))
    if resp.status != 'pending':
        flash('Можно отменить только отклик на рассмотрении.', 'warning')
        return redirect(url_for('volunteer_responses'))
    db.session.delete(resp)
    db.session.commit()
    flash('Отклик отменён.', 'info')
    return redirect(url_for('volunteer_responses'))

@app.route('/leave_review/<int:response_id>', methods=['GET', 'POST'])
@login_required
@role_required('volunteer')
def leave_review(response_id):
    resp = Response.query.get_or_404(response_id)
    if resp.volunteer_id != current_user.id:
        flash('Не ваш отклик.', 'danger')
        return redirect(url_for('volunteer_responses'))
    if resp.status != 'completed':
        flash('Отзыв можно оставить только после выполнения задачи.', 'warning')
        return redirect(url_for('volunteer_responses'))
    existing = Review.query.filter_by(task_id=resp.task.id, volunteer_id=current_user.id).first()
    if existing:
        flash('Вы уже оставили отзыв на эту задачу.', 'warning')
        return redirect(url_for('volunteer_responses'))
    form = ReviewForm()
    if form.validate_on_submit():
        review = Review(
            task_id=resp.task.id,
            volunteer_id=current_user.id,
            nko_id=resp.task.user_id,
            rating=form.rating.data,
            comment=form.comment.data
        )
        db.session.add(review)
        current_user.xp += 5
        check_badges(current_user)
        db.session.commit()
        flash('Спасибо за отзыв! Получено 5 XP.', 'success')
        return redirect(url_for('volunteer_responses'))
    return render_template('leave_review.html', form=form, response=resp)

@app.route('/volunteer/responses')
@login_required
@role_required('volunteer')
def volunteer_responses():
    responses = Response.query.filter_by(volunteer_id=current_user.id).order_by(Response.id.desc()).all()
    return render_template('volunteer_responses.html', responses=responses)

@app.route('/volunteer/calendar')
@login_required
@role_required('volunteer')
def volunteer_calendar():
    accepted = Response.query.filter_by(volunteer_id=current_user.id, status='accepted').all()
    tasks = [r.task for r in accepted if r.task.status == 'open']
    months_ru = {
        1: 'Январь', 2: 'Февраль', 3: 'Март', 4: 'Апрель',
        5: 'Май', 6: 'Июнь', 7: 'Июль', 8: 'Август',
        9: 'Сентябрь', 10: 'Октябрь', 11: 'Ноябрь', 12: 'Декабрь'
    }
    grouped = {}
    for task in tasks:
        key = f"{months_ru[task.date.month]} {task.date.year}"
        grouped.setdefault(key, []).append(task)
    for month in grouped:
        grouped[month].sort(key=lambda t: t.date)
    def month_sort_key(month_name):
        parts = month_name.split()
        month_str = parts[0]
        year = int(parts[1])
        month_num = next((num for num, name in months_ru.items() if name == month_str), 0)
        return (year, month_num)
    months_order = sorted(grouped.keys(), key=month_sort_key)
    return render_template('volunteer_calendar.html', grouped_tasks=grouped, months_order=months_order)

# ---------- ПУБЛИЧНЫЙ ПРОФИЛЬ ----------
@app.route('/user/<int:user_id>')
@login_required
def user_profile(user_id):
    user = User.query.get_or_404(user_id)
    total_hours = 0
    if user.role == 'volunteer':
        completed = Response.query.filter_by(volunteer_id=user.id, status='completed').all()
        total_hours = sum(r.task.hours for r in completed if r.task)
    reviews = []
    if user.role == 'nko':
        reviews = Review.query.filter_by(nko_id=user.id).order_by(Review.created_at.desc()).all()
    return render_template('user_profile.html', user=user, total_hours=total_hours, reviews=reviews)

# ---------- PDF ПОРТФОЛИО ----------
@app.route('/portfolio/pdf')
@login_required
@role_required('volunteer')
def portfolio_pdf():
    user = current_user
    pdf = FPDF()
    pdf.add_page()
    font_path = os.path.join(app.root_path, 'static', 'fonts', 'DejaVuSans.ttf')
    if not os.path.exists(font_path):
        flash('Шрифт не найден. Поместите DejaVuSans.ttf в static/fonts/', 'danger')
        return redirect(url_for('profile'))
    pdf.add_font('DejaVu', '', font_path, uni=True)
    pdf.set_font('DejaVu', '', 14)
    pdf.cell(0, 10, 'Цифровое портфолио волонтёра Volunti', ln=True, align='C')
    pdf.ln(10)
    pdf.set_font('DejaVu', '', 12)
    pdf.cell(0, 8, f'Имя: {user.name or user.email}', ln=True)
    pdf.cell(0, 8, f'Город: {user.city or "не указан"}', ln=True)
    pdf.cell(0, 8, f'Телефон: {user.phone or "не указан"}', ln=True)
    pdf.ln(5)
    completed_responses = Response.query.filter_by(volunteer_id=user.id, status='completed').all()
    total_hours = sum(r.task.hours for r in completed_responses if r.task)
    verified_hours = sum(r.task.hours for r in completed_responses if r.task and r.verified_at is not None)
    pdf.cell(0, 8, f'Всего волонтёрских часов: {total_hours}', ln=True)
    pdf.cell(0, 8, f'Из них верифицировано: {verified_hours}', ln=True)
    pdf.cell(0, 8, f'Уровень: {user.level} ({user.xp} XP)', ln=True)
    if user.interests:
        pdf.cell(0, 8, f'Интересы: {user.interests}', ln=True)
    if user.skills:
        pdf.cell(0, 8, f'Навыки: {user.skills}', ln=True)
    pdf.ln(10)
    pdf.set_font('DejaVu', '', 12)
    pdf.cell(0, 10, 'Выполненные задачи:', ln=True)
    pdf.set_font('DejaVu', '', 10)
    for resp in completed_responses:
        task = resp.task
        if task:
            verified = "верифицировано" if resp.verified_at else "не верифицировано"
            pdf.cell(0, 6, f'- {task.title} ({task.date.strftime("%d.%m.%Y")}), {task.hours} ч. ({verified})', ln=True)
    pdf.ln(5)
    pdf.set_font('DejaVu', '', 12)
    pdf.cell(0, 10, 'Отзывы организаций:', ln=True)
    pdf.set_font('DejaVu', '', 10)
    reviews = Review.query.filter_by(volunteer_id=user.id).all()
    for review in reviews:
        pdf.cell(0, 6, f'- {review.task.title}: {review.comment} ({review.rating}/5)', ln=True)

    response = make_response(pdf.output(dest='S').encode('latin1'))
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=portfolio_{user.id}.pdf'
    return response

# ---------- ЖИВАЯ ЛЕНТА ----------
@app.route('/feed')
def feed():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    return render_template('feed.html', posts=posts)

@app.route('/post/create', methods=['GET', 'POST'])
@login_required
def create_post():
    form = PostForm()
    tasks = []
    if current_user.role == 'nko':
        tasks = Task.query.filter_by(user_id=current_user.id).all()
    elif current_user.role == 'volunteer':
        completed_responses = Response.query.filter_by(volunteer_id=current_user.id, status='completed').all()
        tasks = [r.task for r in completed_responses]
    form.task_id.choices = [(0, 'Без задачи')] + [(t.id, t.title) for t in tasks]
    if form.validate_on_submit():
        post = Post(
            author_id=current_user.id,
            content=form.content.data,
            task_id=form.task_id.data if form.task_id.data != 0 else None
        )
        if form.photo.data:
            file = form.photo.data
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(filepath)
            post.photo = filename
        db.session.add(post)
        db.session.commit()
        flash('Отчёт опубликован!', 'success')
        return redirect(url_for('feed'))
    return render_template('create_post.html', form=form)

# ---------- СООБЩЕНИЯ ----------
@app.route('/messages')
@login_required
def messages():
    sent_users = db.session.query(User).join(Message, Message.recipient_id == User.id).filter(Message.sender_id == current_user.id).distinct().all()
    received_users = db.session.query(User).join(Message, Message.sender_id == User.id).filter(Message.recipient_id == current_user.id).distinct().all()
    users = []
    seen = set()
    for u in sent_users + received_users:
        if u.id not in seen and u.id != current_user.id:
            seen.add(u.id)
            users.append(u)
    return render_template('messages.html', users=users)

@app.route('/conversation/<int:user_id>', methods=['GET', 'POST'])
@login_required
def conversation(user_id):
    other = User.query.get_or_404(user_id)
    if request.method == 'POST':
        content = request.form.get('content', '').strip()
        if content:
            msg = Message(sender_id=current_user.id, recipient_id=user_id, content=content)
            db.session.add(msg)
            db.session.commit()
        return redirect(url_for('conversation', user_id=user_id))
    msgs = Message.query.filter(
        ((Message.sender_id == current_user.id) & (Message.recipient_id == user_id)) |
        ((Message.sender_id == user_id) & (Message.recipient_id == current_user.id))
    ).order_by(Message.created_at.asc()).all()
    return render_template('conversation.html', other_user=other, messages=msgs)

# ---------- АДМИНКА (с обновлением прогнозов) ----------
@app.route('/admin/users')
@login_required
@role_required('admin')
def admin_users():
    users = User.query.all()
    return render_template('admin_users.html', users=users)

@app.route('/admin/users/<int:user_id>/block', methods=['POST'])
@login_required
@role_required('admin')
def block_user(user_id):
    user = User.query.get_or_404(user_id)
    flash(f'Пользователь {user.email} заблокирован (заглушка).', 'info')
    return redirect(url_for('admin_users'))

@app.route('/admin/tasks')
@login_required
@role_required('admin')
def admin_tasks():
    tasks = Task.query.all()
    return render_template('admin_tasks.html', tasks=tasks)

@app.route('/admin/tasks/<int:task_id>/delete', methods=['POST'])
@login_required
@role_required('admin')
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)
    db.session.delete(task)
    db.session.commit()
    flash('Задача удалена.', 'success')
    return redirect(url_for('admin_tasks'))

@app.route('/admin/update_predictions', methods=['POST'])
@login_required
@role_required('admin')
def admin_update_predictions():
    tasks = Task.query.filter_by(status='open').all()
    count = 0
    for task in tasks:
        dayofweek = task.date.weekday()
        month = task.date.month
        pred, risk = predict_volunteers(dayofweek, month, task.volunteers_needed)
        task.predicted_volunteers = pred
        task.risk_level = risk
        count += 1
    db.session.commit()
    flash(f'Прогнозы обновлены для {count} задач.', 'success')
    return redirect(url_for('admin_tasks'))

# ---------- Инициализация значков ----------
def seed_badges():
    if Badge.query.count() == 0:
        badges = [
            Badge(name='Новичок', description='Зарегистрировался на платформе', icon='bi-person-check', required_xp=0),
            Badge(name='Активист', description='Накопил 100 XP', icon='bi-lightning-charge', required_xp=100),
            Badge(name='Мастер', description='Накопил 500 XP', icon='bi-star-fill', required_xp=500),
            Badge(name='100 часов', description='Отработал 100 часов', icon='bi-clock-history', required_xp=1000),
            Badge(name='Легенда', description='Накопил 2000 XP', icon='bi-trophy', required_xp=2000),
        ]
        db.session.add_all(badges)
        db.session.commit()

if __name__ == "__main__":
    app.run(debug=True)
else:
    # Используем Gunicorn для запуска на сервере
    gunicorn_app = app