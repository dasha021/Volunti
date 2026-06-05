import sys
import argparse
from app import app, db, Task, predict_volunteers

def update_predictions(skill_filter=None):
    with app.app_context():
        query = Task.query.filter_by(status='open')
        if skill_filter:
            # Ищем задачи, где в required_skills упоминается указанный навык
            query = query.filter(Task.required_skills.ilike(f'%{skill_filter}%'))
        tasks = query.all()
        updated = 0
        for task in tasks:
            # Пересчитываем прогноз на основе текущих параметров задачи
            dayofweek = task.date.weekday()
            month = task.date.month
            pred, risk = predict_volunteers(dayofweek, month, task.volunteers_needed)
            task.predicted_volunteers = pred
            task.risk_level = risk
            updated += 1
        db.session.commit()
        print(f'Обновлено задач: {updated}')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Обновление прогнозов волонтёров')
    parser.add_argument('--skill', type=str, help='Фильтр по навыку (например, "фотограф")')
    args = parser.parse_args()
    update_predictions(args.skill)