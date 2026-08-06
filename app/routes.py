# app/routes.py

import os
import json
import io
import csv
from datetime import date

from flask import render_template, request, jsonify, current_app, Response, session, redirect

from flask_mail import Message

from app import app, db, mail
from app.models import DemandeConge
from app.nlp_module import get_bot_response


# =====================================================
#  Helper : envoi d'email
# =====================================================
def send_notification_email(subject: str, body: str, to: str | None = None) -> None:
    """
    Envoie un email via Flask-Mail.
    - subject : sujet du mail
    - body : contenu texte
    - to : destinataire, si None => MAIL_ADMIN
    """
    dest = to or current_app.config.get("MAIL_ADMIN")
    if not dest:
        print("[MAIL] Aucun destinataire configuré, email ignoré.")
        return

    try:
        msg = Message(subject=subject, recipients=[dest], body=body)
        mail.send(msg)
        print(f"[MAIL] Email envoyé à {dest} : {subject}")
    except Exception as e:
        print(f"[MAIL] Erreur envoi email : {e}")


# =====================================================
#  Page principale : chatbot RH
# =====================================================
@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


# =====================================================
#  API Chatbot (JSON)
# =====================================================
@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json() or {}
    question = (data.get("message") or "").strip()

    if not question:
        return jsonify({"ok": False, "error": "message manquant"}), 400

    try:
        bot_response = get_bot_response(question)
    except Exception as e:
        print(f"[NLP] Erreur get_bot_response: {e}")
        return jsonify({"ok": False, "error": "Erreur interne NLP"}), 500

    return jsonify({"ok": True, "response": bot_response})


# =====================================================
#  Fiches RH (JSON)
# =====================================================
@app.route("/api/fiches", methods=["GET"])
def api_fiches():
    data_dir = current_app.config.get("DATA_DIR")
    data_path = os.path.join(data_dir, "fiches_rh.json")

    try:
        with open(data_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        if isinstance(raw, dict):
            fiches = []
            for code, bloc in raw.items():
                bloc = bloc or {}
                bloc.setdefault("code", code)
                fiches.append(bloc)
        elif isinstance(raw, list):
            fiches = raw
        else:
            fiches = []
    except FileNotFoundError:
        return jsonify({"ok": True, "fiches": []})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

    return jsonify({"ok": True, "fiches": fiches})


# =====================================================
#  API Demandes de congé (liste + création)
# =====================================================
@app.route("/api/demandes", methods=["GET", "POST"])
def api_demandes():
    from sqlalchemy import func

    # --------- GET : liste ---------
    if request.method == "GET":
        statut = (request.args.get("statut") or "").strip()
        q = (request.args.get("q") or "").strip().lower()

        query = DemandeConge.query

        if statut:
            query = query.filter_by(statut=statut)

        demandes = query.order_by(DemandeConge.id.desc()).all()

        if q:
            def _match(d: DemandeConge) -> bool:
                hay = f"{d.employe or ''} {d.motif or ''} {d.type_conge or ''}"
                return q in hay.lower()
            demandes = [d for d in demandes if _match(d)]

        return jsonify({
            "ok": True,
            "total": len(demandes),
            "items": [d.to_dict() for d in demandes],
        })

    # --------- POST : création ---------
    data = request.get_json() or {}

    employe = (data.get("employe") or "").strip()
    email = (data.get("email") or "").strip()
    type_conge = (data.get("type_conge") or "").strip()
    motif = (data.get("motif") or "").strip()
    date_debut_str = (data.get("date_debut") or "").strip()
    date_fin_str = (data.get("date_fin") or "").strip()

    if not employe or not type_conge or not date_debut_str or not date_fin_str:
        return jsonify({"ok": False, "error": "Champs obligatoires manquants"}), 400

    try:
        date_deb = date.fromisoformat(date_debut_str)
        date_fin = date.fromisoformat(date_fin_str)
    except ValueError:
        return jsonify({"ok": False, "error": "Format de date invalide (YYYY-MM-DD)"}), 400

    dem = DemandeConge(
        employe=employe,
        email=email or None,
        type_conge=type_conge,
        date_debut=date_deb,
        date_fin=date_fin,
        motif=motif,
        statut="en_attente",
    )
    db.session.add(dem)
    db.session.commit()

    # ✉️ Mail au RH (admin)
    subject_admin = f"[Chatbot RH] Nouvelle demande de congé #{dem.id}"
    body_admin = (
        f"Une nouvelle demande de congé a été créée.\n\n"
        f"Employé : {dem.employe}\n"
        f"Email : {dem.email or 'N/A'}\n"
        f"Type de congé : {dem.type_conge}\n"
        f"Du : {dem.date_debut} au {dem.date_fin}\n"
        f"Motif : {dem.motif}\n"
        f"Statut : {dem.statut}\n"
    )
    send_notification_email(subject_admin, body_admin)  # vers MAIL_ADMIN

    # ✉️ Mail à l’employé (accusé de réception)
    if dem.email:
        subject_user = "[Chatbot RH] Votre demande de congé a été enregistrée"
        body_user = (
            f"Bonjour {dem.employe},\n\n"
            f"Votre demande de congé a bien été enregistrée.\n\n"
            f"- Type : {dem.type_conge}\n"
            f"- Du : {dem.date_debut} au {dem.date_fin}\n"
            f"- Statut actuel : {dem.statut}\n\n"
            f"Vous recevrez un email lorsque la demande sera approuvée ou refusée.\n"
        )
        send_notification_email(subject_user, body_user, to=dem.email)

    return jsonify({"ok": True, "demande": dem.to_dict()}), 201


# =====================================================
#  Admin : page
# =====================================================
@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():
    error = None

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username == "admin" and password == "admin123":
            session["admin_logged_in"] = True
            return redirect("/admin")
        else:
            error = "Nom d'utilisateur ou mot de passe incorrect."

    return render_template("admin_login.html", error=error)


@app.route("/admin", methods=["GET"])
def admin_page():
    if not session.get("admin_logged_in"):
        return redirect("/admin-login")
    return render_template("admin.html")


@app.route("/logout")
def logout():
    session.pop("admin_logged_in", None)
    return redirect("/")


# =====================================================
#  Admin : actions (valider / refuser)
# =====================================================
@app.route("/api/demandes/<int:demande_id>/valider", methods=["POST"])
def api_valider_demande(demande_id: int):
    dem = DemandeConge.query.get_or_404(demande_id)
    dem.statut = "approuve"
    db.session.commit()

    # ✉️ Mail à l’employé (ou admin si pas d’email)
    subject = "[Chatbot RH] Votre demande de congé a été APPROUVÉE"
    body = (
        f"Bonjour {dem.employe},\n\n"
        f"Votre demande de congé a été APPROUVÉE.\n\n"
        f"- Type : {dem.type_conge}\n"
        f"- Du : {dem.date_debut} au {dem.date_fin}\n"
        f"- Motif : {dem.motif}\n\n"
        f"Cordialement,\nLe service RH."
    )
    send_notification_email(subject, body, to=dem.email)

    return jsonify({
        "ok": True,
        "message": f"✅ Demande {dem.id} approuvée",
        "demande": dem.to_dict()
    })


@app.route("/api/demandes/<int:demande_id>/refuser", methods=["POST"])
def api_refuser_demande(demande_id: int):
    dem = DemandeConge.query.get_or_404(demande_id)
    dem.statut = "refuse"
    db.session.commit()

    # ✉️ Mail à l’employé (ou admin si pas d’email)
    subject = "[Chatbot RH] Votre demande de congé a été REFUSÉE"
    body = (
        f"Bonjour {dem.employe},\n\n"
        f"Votre demande de congé a été REFUSÉE.\n\n"
        f"- Type : {dem.type_conge}\n"
        f"- Du : {dem.date_debut} au {dem.date_fin}\n"
        f"- Motif : {dem.motif}\n\n"
        f"Pour plus d'informations, merci de contacter le service RH.\n"
    )
    send_notification_email(subject, body, to=dem.email)

    return jsonify({
        "ok": True,
        "message": f"❌ Demande {dem.id} refusée",
        "demande": dem.to_dict()
    })


# =====================================================
#  Export CSV
# =====================================================
@app.route("/api/demandes/export.csv", methods=["GET"])
def export_demandes_csv():
    statut = (request.args.get("statut") or "").strip()
    q = (request.args.get("q") or "").strip().lower()

    query = DemandeConge.query
    if statut:
        query = query.filter_by(statut=statut)
    rows = query.order_by(DemandeConge.id.desc()).all()

    if q:
        def _match(d: DemandeConge) -> bool:
            hay = (d.employe or "") + " " + (d.motif or "") + " " + (d.type_conge or "")
            return q in hay.lower()
        rows = [d for d in rows if _match(d)]

    sio = io.StringIO()
    writer = csv.writer(sio, delimiter=";")
    writer.writerow(["id", "employe", "email", "type_conge", "date_debut",
                     "date_fin", "motif", "statut", "cree_le"])
    for d in rows:
        writer.writerow([
            d.id,
            d.employe,
            d.email or "",
            d.type_conge,
            d.date_debut.isoformat() if d.date_debut else "",
            d.date_fin.isoformat() if d.date_fin else "",
            (d.motif or "").replace("\n", " ").strip(),
            d.statut,
            d.cree_le.isoformat(timespec="seconds") if d.cree_le else "",
        ])

    csv_text = "\ufeff" + sio.getvalue()
    return Response(
        csv_text,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="demandes_conge.csv"'}
    )


# =====================================================
#  Stats (pour l’interface admin)
# =====================================================
@app.route("/api/stats/demandes", methods=["GET"])
def api_stats_demandes():
    from sqlalchemy import func

    total = db.session.query(func.count(DemandeConge.id)).scalar() or 0

    rows_statut = (
        db.session.query(DemandeConge.statut, func.count(DemandeConge.id))
        .group_by(DemandeConge.statut)
        .all()
    )
    by_status = {s or "inconnu": c for s, c in rows_statut}

    rows_type = (
        db.session.query(DemandeConge.type_conge, func.count(DemandeConge.id))
        .group_by(DemandeConge.type_conge)
        .all()
    )
    by_type = {t or "Inconnu": c for t, c in rows_type}

    return jsonify({
        "ok": True,
        "total": total,
        "by_status": by_status,
        "by_type": by_type,
    })
