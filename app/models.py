# app/models.py
from app import db
from datetime import datetime

class DemandeConge(db.Model):
    __tablename__ = "demandes_conge"

    id = db.Column(db.Integer, primary_key=True)
    employe = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255))  # <-- important pour envoyer le mail à l’employé
    type_conge = db.Column(db.String(80), nullable=False)
    date_debut = db.Column(db.Date, nullable=False)
    date_fin = db.Column(db.Date, nullable=False)
    motif = db.Column(db.Text)
    statut = db.Column(db.String(20), default="en_attente")
    cree_le = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "employe": self.employe,
            "email": self.email,
            "type_conge": self.type_conge,
            "date_debut": self.date_debut.isoformat() if self.date_debut else None,
            "date_fin": self.date_fin.isoformat() if self.date_fin else None,
            "motif": self.motif,
            "statut": self.statut,
            "cree_le": self.cree_le.isoformat() if self.cree_le else None,
        }
