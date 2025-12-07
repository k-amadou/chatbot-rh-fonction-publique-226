# app/__init__.py

import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail
from dotenv import load_dotenv

# Charger les variables d'environnement du fichier .env
load_dotenv()

app = Flask(__name__)

# -------------------------
#  Clé secrète
# -------------------------
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key")

# -------------------------
#  Base de données
# -------------------------
db_url = os.getenv("DATABASE_URL", "sqlite:///database.db")

# Compatibilité ancienne notation "postgres://"
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# -------------------------
#  MAIL (Flask-Mail)
# -------------------------
app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER", "smtp.gmail.com")
app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", "587"))
app.config["MAIL_USE_TLS"] = os.getenv("MAIL_USE_TLS", "True") == "True"
app.config["MAIL_USE_SSL"] = os.getenv("MAIL_USE_SSL", "False") == "True"
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_DEFAULT_SENDER", os.getenv("MAIL_USERNAME"))
app.config["MAIL_ADMIN"] = os.getenv("MAIL_ADMIN", os.getenv("MAIL_USERNAME"))

mail = Mail(app)

# Dossier des données (JSON fiches RH)
DATA_DIR = os.path.join(app.root_path, "data")
os.makedirs(DATA_DIR, exist_ok=True)
app.config["DATA_DIR"] = DATA_DIR

# Importer les modèles et routes à la fin
from app import models, routes  # noqa: E402,F401
