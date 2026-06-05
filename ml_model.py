import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
import joblib

def generate_synthetic_data(n=300):
    np.random.seed(42)
    tags = ['дети', 'экология', 'животные', 'спорт', 'культура', 'здоровье', 'образование', 'благоустройство']
    data = []
    for _ in range(n):
        tag = np.random.choice(tags)
        dayofweek = np.random.randint(0, 7)
        month = np.random.randint(1, 13)
        volunteers_needed = np.random.randint(1, 25)
        hours = np.random.randint(1, 8)
        # эмулируем зависимость: выходные и летние месяцы привлекают больше
        noise = np.random.normal(0, 2)
        base_ratio = 0.4
        if dayofweek in [5,6]: base_ratio += 0.3
        if month in [6,7,8]: base_ratio += 0.2
        accepted = int(volunteers_needed * base_ratio + noise)
        accepted = max(0, min(accepted, volunteers_needed))
        data.append([tag, dayofweek, month, volunteers_needed, hours, accepted])
    return pd.DataFrame(data, columns=['tag', 'dayofweek', 'month', 'volunteers_needed', 'hours', 'accepted'])

def train_model():
    df = generate_synthetic_data()
    le = LabelEncoder()
    df['tag_encoded'] = le.fit_transform(df['tag'])

    X = df[['tag_encoded', 'dayofweek', 'month', 'volunteers_needed', 'hours']]
    y = df['accepted']

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = RandomForestRegressor(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)

    joblib.dump(model, 'ml_model.pkl')
    joblib.dump(le, 'tag_encoder.pkl')

    score = model.score(X_test, y_test)
    print(f'Модель обучена. R² = {score:.2f}')

if __name__ == '__main__':
    train_model()