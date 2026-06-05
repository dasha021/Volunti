from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, SelectField, TextAreaField, IntegerField, DateField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo, Optional, NumberRange

class RegistrationForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Подтвердите пароль', validators=[DataRequired(), EqualTo('password')])
    role = SelectField('Роль', choices=[('volunteer', 'Волонтёр'), ('nko', 'НКО')], validators=[DataRequired()])
    name = StringField('Имя', validators=[Optional()])
    phone = StringField('Телефон', validators=[Optional()])
    city = StringField('Город', validators=[Optional()])
    org_name = StringField('Название организации', validators=[Optional()])
    org_description = TextAreaField('Описание организации', validators=[Optional()])
    interests = StringField('Интересы (через запятую)', validators=[Optional()])
    skills = StringField('Навыки (через запятую)', validators=[Optional()])
    submit = SubmitField('Зарегистрироваться')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    submit = SubmitField('Войти')

class EditProfileForm(FlaskForm):
    name = StringField('Имя', validators=[Optional()])
    phone = StringField('Телефон', validators=[Optional()])
    city = StringField('Город', validators=[Optional()])
    org_name = StringField('Название организации', validators=[Optional()])
    org_description = TextAreaField('Описание организации', validators=[Optional()])
    interests = StringField('Интересы (через запятую)', validators=[Optional()])
    skills = StringField('Навыки (через запятую)', validators=[Optional()])
    submit = SubmitField('Сохранить')

class TaskForm(FlaskForm):
    title = StringField('Название', validators=[DataRequired()])
    description = TextAreaField('Описание', validators=[DataRequired()])
    date = DateField('Дата (ГГГГ-ММ-ДД)', format='%Y-%m-%d', validators=[DataRequired()])
    location = StringField('Место проведения', validators=[DataRequired()])
    volunteers_needed = IntegerField('Нужно волонтёров', validators=[DataRequired()])
    hours = IntegerField('Часы работы', validators=[DataRequired(), NumberRange(min=1, message='Минимум 1 час')])
    tags = StringField('Теги (через запятую)', validators=[Optional()])
    required_skills = StringField('Требуемые навыки (через запятую)', validators=[Optional()])
    submit = SubmitField('Создать задачу')

class ReviewForm(FlaskForm):
    rating = SelectField('Оценка', choices=[(5, '⭐⭐⭐⭐⭐'), (4, '⭐⭐⭐⭐'), (3, '⭐⭐⭐'), (2, '⭐⭐'), (1, '⭐')], validators=[DataRequired()])
    comment = TextAreaField('Комментарий', validators=[DataRequired()])
    submit = SubmitField('Оставить отзыв')

class PostForm(FlaskForm):
    content = TextAreaField('Текст отчёта', validators=[DataRequired()])
    photo = FileField('Фото', validators=[FileAllowed(['jpg', 'png', 'jpeg'], 'Только изображения!')])
    task_id = SelectField('Связать с задачей', coerce=int, validators=[Optional()])
    submit = SubmitField('Опубликовать')