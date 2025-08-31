from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user,
    login_required, logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
import pymysql

# ----------------------------------------------------
# CONFIGURATION FLASK ET BASE DE DONNÉES
# ----------------------------------------------------
app = Flask(__name__)
app.secret_key = "secret_key_flask"

# Configuration MySQL (adapter selon ton XAMPP)
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:@localhost/pharmacie_db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# ----------------------------------------------------
# CONFIGURATION AUTHENTIFICATION
# ----------------------------------------------------
login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)

# ----------------------------------------------------
# MODELES
# ----------------------------------------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)

class Medicament(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    quantite = db.Column(db.Integer, nullable=False)
    prix = db.Column(db.Float, nullable=False)
    ventes = db.relationship("Vente", backref="medicament", cascade="all, delete")

class Vente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medicament_id = db.Column(db.Integer, db.ForeignKey("medicament.id"), nullable=False)
    quantite = db.Column(db.Integer, nullable=False)

# ----------------------------------------------------
# LOGIN MANAGER
# ----------------------------------------------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ----------------------------------------------------
# INITIALISATION DE LA BASE
# ----------------------------------------------------
def create_admin():
    """Création d’un utilisateur admin par défaut"""
    admin = User.query.filter_by(email="admin@pharmacie.com").first()
    if not admin:
        hashed_pw = generate_password_hash("admin123", method="pbkdf2:sha256")
        new_admin = User(email="admin@pharmacie.com", password=hashed_pw)
        db.session.add(new_admin)
        db.session.commit()
        print("✅ Admin créé : admin@pharmacie.com / admin123")

with app.app_context():
    db.create_all()
    create_admin()

# ----------------------------------------------------
# ROUTES
# ----------------------------------------------------
@app.route("/")
@login_required
def index():
    return render_template("index.html")

# ---------- AUTHENTIFICATION ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash("Connexion réussie ✅", "success")
            return redirect(url_for("index"))
        else:
            flash("Email ou mot de passe incorrect ❌", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Déconnecté avec succès ✅", "info")
    return redirect(url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        if User.query.filter_by(email=email).first():
            flash("Email déjà utilisé ❌", "danger")
            return redirect(url_for("register"))
        hashed_pw = generate_password_hash(password, method="pbkdf2:sha256")
        new_user = User(email=email, password=hashed_pw)
        db.session.add(new_user)
        db.session.commit()
        flash("Inscription réussie ✅", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email")
        user = User.query.filter_by(email=email).first()
        if user:
            flash("Lien de réinitialisation envoyé (simulation) 📩", "info")
        else:
            flash("Email introuvable ❌", "danger")
        return redirect(url_for("login"))
    return render_template("forgot_password.html")

# ---------- GESTION DES MÉDICAMENTS ----------
@app.route("/medicaments")
@login_required
def liste_medicaments():
    medicaments = Medicament.query.all()
    return render_template("medicaments.html", medicaments=medicaments)

@app.route("/ajouter_medicament", methods=["GET", "POST"])
@login_required
def ajouter_medicament():
    if request.method == "POST":
        nom = request.form.get("nom")
        quantite = int(request.form.get("quantite"))
        prix = float(request.form.get("prix"))
        nouveau = Medicament(nom=nom, quantite=quantite, prix=prix)
        db.session.add(nouveau)
        db.session.commit()
        flash("✅ Médicament ajouté", "success")
        return redirect(url_for("liste_medicaments"))
    return render_template("ajouter_medicament.html")

@app.route("/modifier_medicament/<int:id>", methods=["GET", "POST"])
@login_required
def modifier_medicament(id):
    medicament = Medicament.query.get_or_404(id)
    if request.method == "POST":
        medicament.nom = request.form.get("nom")
        medicament.quantite = int(request.form.get("quantite"))
        medicament.prix = float(request.form.get("prix"))
        db.session.commit()
        flash("✅ Médicament modifié", "success")
        return redirect(url_for("liste_medicaments"))
    return render_template("modifier_medicament.html", medicament=medicament)

@app.route("/supprimer_medicament/<int:id>")
@login_required
def supprimer_medicament(id):
    medicament = Medicament.query.get_or_404(id)
    if medicament.ventes:
        flash("❌ Impossible de supprimer : médicament déjà utilisé dans une vente.", "danger")
    else:
        db.session.delete(medicament)
        db.session.commit()
        flash("✅ Médicament supprimé", "success")
    return redirect(url_for("liste_medicaments"))

# ---------- GESTION DES VENTES ----------
@app.route("/ventes", methods=["GET", "POST"])
@login_required
def liste_ventes():
    medicaments = Medicament.query.all()
    if request.method == "POST":
        medicament_id = int(request.form.get("medicament_id"))
        quantite = int(request.form.get("quantite"))
        medicament = Medicament.query.get(medicament_id)
        if medicament and medicament.quantite >= quantite:
            vente = Vente(medicament_id=medicament_id, quantite=quantite)
            medicament.quantite -= quantite
            db.session.add(vente)
            db.session.commit()
            flash("✅ Vente ajoutée", "success")
        else:
            flash("❌ Stock insuffisant", "danger")
        return redirect(url_for("liste_ventes"))

    ventes = Vente.query.all()
    return render_template("ventes.html", ventes=ventes, medicaments=medicaments)

# ----------------------------------------------------
# LANCEMENT
# ----------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True)
