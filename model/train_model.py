import pandas as pd
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score, mean_squared_error
import joblib
import re
import matplotlib.pyplot as plt
import numpy as np

# Load dataset
df = pd.read_csv("car_resale_prices_.csv")

# Drop index column if present
if 'Unnamed: 0' in df.columns:
    df = df.drop(columns=['Unnamed: 0'])

# Clean kms_driven
if 'kms_driven' in df.columns:
    df['kms_driven'] = df['kms_driven'].astype(str)
    df['kms_driven'] = df['kms_driven'].apply(lambda x: re.sub(r"[^\d.]", "", x))
    df['kms_driven'] = pd.to_numeric(df['kms_driven'], errors='coerce').fillna(0)

# Clean engine_capacity
if 'engine_capacity' in df.columns:
    df['engine_capacity'] = df['engine_capacity'].astype(str)
    df['engine_capacity'] = df['engine_capacity'].apply(lambda x: re.sub(r"[^\d.]", "", x))
    df['engine_capacity'] = pd.to_numeric(df['engine_capacity'], errors='coerce').fillna(0)

# Clean resale_price
def clean_price(price):
    if pd.isna(price):
        return 0
    price = str(price).replace("₹", "").replace(",", "").strip()
    if "Lakh" in price:
        return float(re.sub(r"[^\d.]", "", price)) * 100000
    elif "Crore" in price:
        return float(re.sub(r"[^\d.]", "", price)) * 10000000
    else:
        return float(re.sub(r"[^\d.]", "", price))

df["resale_price"] = df["resale_price"].apply(clean_price)

# Keep only the required columns
#selected_columns = ['full_name', 'engine_capacity', 'kms_driven','mileage'
#                    ,'fuel_type', 'resale_price']

selected_columns = ['full_name', 'engine_capacity', 'kms_driven','mileage',
                    'owner_type', 'city', 'fuel_type', 'seats', 'resale_price']
df = df[selected_columns]

# Encode categorical columns
categorical_cols = df.select_dtypes(include=['object']).columns
le_dict = {}
for col in categorical_cols:
    le = LabelEncoder()
    df[col] = le.fit_transform(df[col].astype(str))
    le_dict[col] = le

# Handle NaNs
df = df.fillna(0)

# Define features and target
X = df.drop("resale_price", axis=1)
y = df["resale_price"]

# Train-test split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Train model
model = RandomForestRegressor(n_estimators=200, random_state=42)
model.fit(X_train, y_train)

# Evaluate model
y_pred = model.predict(X_test)
r2 = r2_score(y_test, y_pred)
rmse = np.sqrt(mean_squared_error(y_test, y_pred))

fig,ax=plt.subplots(3,2)

ax[0,0].plot(X_test['kms_driven'], y_test, label='Actual', alpha=0.5, color='red')
ax[0,0].scatter(X_train['kms_driven'], y_train, color='blue', label='driven_km', alpha=0.5)
ax[0,0].set_xlabel('Kilometers Driven')
ax[0,0].set_ylabel('Resale Price')
ax[0,0].set_title('Training Data: Kms Driven vs Resale Price')


ax[0,1].plot(X_test['engine_capacity'], y_test, label='Actual', alpha=0.5, color='red')
ax[0,1].scatter(X_train['engine_capacity'], y_train, color='green', label='engine_capacity', alpha=0.5)
ax[0,1].set_xlabel('Engine Capacity')
ax[0,1].set_ylabel('Resale Price')
ax[0,1].set_title('Training Data: Engine Capacity vs Resale Price')

ax[1,0].plot(X_test['mileage'], y_test, label='Actual', alpha=0.5, color='red')
ax[1,0].scatter(X_test['mileage'], y_test, color='blue', label='mileage', alpha=0.5)
ax[1,0].set_xlabel('mileage')
ax[1,0].set_ylabel('Resale Price')
ax[1,0].set_title('Test Data: Mileage vs Resale Price')


plt.tight_layout()
plt.show()

print(f"📊 Model Accuracy (R²): {r2:.4f}")
print(f"📉 RMSE (₹): {rmse:.2f}")

# Save model & encoders
joblib.dump(model, "model/car_price_model.pkl")
joblib.dump(list(X.columns), "model/model_columns.pkl")
joblib.dump(le_dict, "model/label_encoders.pkl")

print("✅ Model training complete and saved!")
