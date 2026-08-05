from app import app, db
from app import models

with app.app_context():
    db.create_all()
    print("[DB] Tables vérifiées/créées avec succès.")

if __name__ == "__main__":
    app.run(debug=True)