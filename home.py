from flask import Flask, render_template, request
import joblib
import pandas as pd

app = Flask(__name__)

# Load model & metadata
model = joblib.load("model/car_price_model.pkl")
model_columns = joblib.load("model/model_columns.pkl")
label_encoders = joblib.load("model/label_encoders.pkl")

# Load dataset to fetch numeric dropdowns
df = pd.read_csv("car_resale_prices_.csv")

# Clean engine_capacity (to match training preprocessing)
df['engine_capacity'] = df['engine_capacity'].astype(str).str.replace("cc", "").str.strip()
df['engine_capacity'] = pd.to_numeric(df['engine_capacity'], errors='coerce').fillna(0)

@app.route("/", methods=["GET"])
def index():
    # Dropdown options
    engine_cap_options = sorted(df['engine_capacity'].unique())  # numeric dropdown
    full_name_options = list(label_encoders['full_name'].classes_)
    owner_options = list(label_encoders['owner_type'].classes_)
    city_options = list(label_encoders['city'].classes_)
    fuel_options = list(label_encoders['fuel_type'].classes_)

    return render_template("home.html",
                           engine_cap_options=engine_cap_options,
                           full_name_options=full_name_options,
                           owner_options=owner_options,
                           city_options=city_options,
                           fuel_options=fuel_options)

@app.route("/predict", methods=["POST"])
def predict():
    try:
        form_data = {col: request.form[col] for col in model_columns}
        df = pd.DataFrame([form_data])
        numeric_cols = ['kms_driven', 'engine_capacity', 'seats']
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        for col in label_encoders:
            df[col] = label_encoders[col].transform(df[col])
        prediction = model.predict(df)[0]
        return f"Predicted Resale Price: ₹{prediction:,.2f}"
    except Exception as e:
        return f"Error: {e}", 500



if __name__ == "__main__":
    app.run(debug=True)
