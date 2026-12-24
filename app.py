import os
import re
import uuid
import shutil
import logging
from datetime import timedelta
from functools import wraps

import mysql.connector
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, jsonify, send_file
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from werkzeug.exceptions import HTTPException

from config import Config

# ------------------------------------------------------------------
# LOGGING
# ------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger("v2p")

# ------------------------------------------------------------------
# APP SETUP
# ------------------------------------------------------------------
app = Flask(__name__)
app.config.from_object(Config)

app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)
app.config["SESSION_COOKIE_PERMANENT"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True

if os.environ.get("RENDER") or os.environ.get("FORCE_HTTPS") == "1":
    app.config["SESSION_COOKIE_SECURE"] = True
else:
    app.config["SESSION_COOKIE_SECURE"] = False

app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

# ------------------------------------------------------------------
# CONFIG SANITY CHECK
# ------------------------------------------------------------------
try:
    _db_ok = bool(getattr(Config, "DB_CONFIG", None))
except Exception:
    _db_ok = False

if not _db_ok:
    log.warning("DB_CONFIG missing in config.py — database routes will fail.")
if not getattr(Config, "ADMIN_EMAIL", None) or not getattr(Config, "ADMIN_PASSWORD", None):
    log.warning("ADMIN_EMAIL / ADMIN_PASSWORD missing in config.py.")

# ------------------------------------------------------------------
# FFMPEG AUTO-DETECT
# ------------------------------------------------------------------
FFMPEG_PATH = shutil.which("ffmpeg")
if not FFMPEG_PATH:
    candidates = [
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages"),
        "/usr/bin",
        "/usr/local/bin",
        "/opt/homebrew/bin",
    ]
    for base in candidates:
        if os.path.isdir(base) and "WinGet" in base:
            for d in os.listdir(base):
                if "ffmpeg" in d.lower():
                    for root, _dirs, files in os.walk(os.path.join(base, d)):
                        if "ffmpeg.exe" in files:
                            FFMPEG_PATH = os.path.join(root, "ffmpeg.exe")
                            break
        elif base in ("/usr/bin", "/usr/local/bin", "/opt/homebrew/bin"):
            candidate = os.path.join(base, "ffmpeg")
            if os.path.isfile(candidate):
                FFMPEG_PATH = candidate
                break

if FFMPEG_PATH:
    os.environ["PATH"] += os.pathsep + os.path.dirname(FFMPEG_PATH)
    try:
        from pydub import AudioSegment
        AudioSegment.converter = FFMPEG_PATH
    except Exception:
        pass
    log.info("FFmpeg found at: %s", FFMPEG_PATH)
else:
    log.warning("FFmpeg not found on PATH. Audio conversion may fail.")


# ------------------------------------------------------------------
# DATABASE
# ------------------------------------------------------------------
def get_db_connection():
    return mysql.connector.connect(**Config.DB_CONFIG)


# ------------------------------------------------------------------
# MULTI LANGUAGE
# ------------------------------------------------------------------
TRANSLATIONS = {
    "en": {
        "app_name": "Voice to Procedure", "login": "Login", "register": "Register",
        "logout": "Logout", "dashboard": "Dashboard", "admin_dashboard": "Admin Dashboard",
        "speak": "Speak to Speak", "new_procedure": "New Procedure", "title": "Procedure Title",
        "category": "Category", "transcript": "Voice Transcript", "generate": "Generate Procedure",
        "back_dashboard": "Back to Dashboard", "welcome": "Welcome", "procedures": "Procedures",
        "steps": "Steps", "warnings": "Warnings", "start_recording": "Start Voice Recording",
        "stop_recording": "Stop Recording", "not_recording": "Not recording",
        "recording": "Recording... speak now", "recording_stopped": "Recording stopped",
        "email": "Email", "password": "Password", "name": "Full Name",
        "create_account": "Create Account", "have_account": "Already have an account?",
        "no_account": "New here?", "login_success": "Login successful.",
        "invalid_login": "Invalid email or password.",
        "registered": "Registration successful. Please login.",
        "email_exists": "Email already registered.", "all_fields": "All fields are required.",
        "result_title": "Procedure Result", "voice_transcript": "Voice Transcript",
        "generated_procedure": "Generated Procedure", "keywords": "Key Topics (NLP Keywords)",
        "no_warnings": "No warnings detected.",
        "voice_success": "Voice converted to procedure successfully.",
        "voice_required": "Title and voice transcript are required.",
        "please_login": "Please login first.", "not_found": "Procedure not found.",
        "view": "View", "action": "Action", "created": "Created",
        "category_col": "Category", "title_col": "Title", "no_procedures": "No procedures yet.",
        "total_users": "Total Users", "total_procedures": "Total Procedures",
        "all_users": "All Users", "all_procedures": "All Procedures",
        "role": "Role", "language": "Language", "access_denied": "Access denied.",
        "profile": "Profile", "download_txt": "Download TXT", "copy": "Copy",
        "copied": "Copied!", "speak_again": "Speak Again",
        "read_aloud": "Read Aloud", "stop_reading": "Stop",
        "theme": "Theme", "search": "Search",
        "upload_audio": "Upload Audio File", "manual_create": "Manual Create",
        "translate_procedure": "Translate Procedure",
        "friend_translator": "Friend Translator",
        "speak_message": "Speak your message",
        "translate_to": "Translate to",
        "translate": "Translate",
        "translated": "Translated",
        "all_steps": "All Steps", "all_warnings": "All Warnings",
        "user_procedures": "User Procedures",
        "save": "Save", "saved": "Saved",
        "saved_translations": "Saved Translations",
        "delete": "Delete",
        "confirm_password": "Confirm password",
        "sensitive_area": "Sensitive area — please sign in again.",
        "confirm_open": "Confirm & open",
        "recordings": "Recordings",
    },
    "hi": {
        "app_name": "वॉइस टू प्रोसीजर", "login": "लॉगिन", "register": "रजिस्टर",
        "logout": "लॉगआउट", "dashboard": "डैशबोर्ड", "admin_dashboard": "एडमिन डैशबोर्ड",
        "speak": "बोलकर प्रोसीजर बनाएं", "new_procedure": "नया प्रोसीजर",
        "title": "प्रोसीजर शीर्षक", "category": "श्रेणी", "transcript": "वॉइस ट्रांसक्रिप्ट",
        "generate": "प्रोसीजर बनाएं", "back_dashboard": "डैशबोर्ड पर वापस",
        "welcome": "स्वागत है", "procedures": "प्रोसीजर", "steps": "स्टेप्स",
        "warnings": "चेतावनी", "start_recording": "वॉइस रिकॉर्डिंग शुरू करें",
        "stop_recording": "रिकॉर्डिंग रोकें", "not_recording": "रिकॉर्डिंग नहीं हो रही",
        "recording": "रिकॉर्डिंग... अब बोलें", "recording_stopped": "रिकॉर्डिंग बंद",
        "email": "ईमेल", "password": "पासवर्ड", "name": "पूरा नाम",
        "create_account": "खाता बनाएं", "have_account": "पहले से खाता है?",
        "no_account": "नए हैं?", "login_success": "लॉगिन सफल।",
        "invalid_login": "अमान्य ईमेल या पासवर्ड।",
        "registered": "रजिस्ट्रेशन सफल। कृपया लॉगिन करें।",
        "email_exists": "ईमेल पहले से रजिस्टर्ड है।", "all_fields": "सभी फ़ील्ड आवश्यक हैं।",
        "result_title": "प्रोसीजर परिणाम", "voice_transcript": "वॉइस ट्रांसक्रिप्ट",
        "generated_procedure": "जनरेट किया गया प्रोसीजर",
        "keywords": "मुख्य विषय (NLP कीवर्ड)", "no_warnings": "कोई चेतावनी नहीं मिली।",
        "voice_success": "वॉइस से प्रोसीजर सफलतापूर्वक बनाया गया।",
        "voice_required": "शीर्षक और वॉइस ट्रांसक्रिप्ट आवश्यक हैं।",
        "please_login": "कृपया पहले लॉगिन करें।", "not_found": "प्रोसीजर नहीं मिला।",
        "view": "देखें", "action": "कार्रवाई", "created": "बनाया गया",
        "category_col": "श्रेणी", "title_col": "शीर्षक", "no_procedures": "अभी कोई प्रोसीजर नहीं।",
        "total_users": "कुल उपयोगकर्ता", "total_procedures": "कुल प्रोसीजर",
        "all_users": "सभी उपयोगकर्ता", "all_procedures": "सभी प्रोसीजर",
        "role": "भूमिका", "language": "भाषा", "access_denied": "पहुंच अस्वीकृत।",
        "profile": "प्रोफ़ाइल", "download_txt": "TXT डाउनलोड करें", "copy": "कॉपी करें",
        "copied": "कॉपी हो गया!", "speak_again": "फिर बोलें",
        "read_aloud": "पढ़कर सुनाएं", "stop_reading": "रोकें",
        "theme": "थीम", "search": "खोजें",
        "upload_audio": "ऑडियो अपलोड करें", "manual_create": "मैनुअल बनाएं",
        "translate_procedure": "प्रोसीजर अनुवाद करें",
        "friend_translator": "फ्रेंड ट्रांसलेटर",
        "speak_message": "अपना संदेश बोलें",
        "translate_to": "अनुवाद करें",
        "translate": "अनुवाद",
        "translated": "अनुवादित",
        "all_steps": "सभी स्टेप्स", "all_warnings": "सभी चेतावनी",
        "user_procedures": "उपयोगकर्ता प्रोसीजर",
        "save": "सहेजें", "saved": "सहेजा गया",
        "saved_translations": "सहेजे गए अनुवाद",
        "delete": "हटाएं",
        "confirm_password": "पासवर्ड की पुष्टि करें",
        "sensitive_area": "संवेदनशील क्षेत्र — कृपया फिर से साइन इन करें।",
        "confirm_open": "पुष्टि करें और खोलें",
        "recordings": "रिकॉर्डिंग्स",
    },
    "mr": {
        "app_name": "व्हॉइस टू प्रोसिजर", "login": "लॉगिन", "register": "नोंदणी",
        "logout": "लॉगआउट", "dashboard": "डॅशबोर्ड", "admin_dashboard": "अॅडमिन डॅशबोर्ड",
        "speak": "बोलून प्रोसिजर बनवा", "new_procedure": "नवीन प्रोसिजर",
        "title": "प्रोसिजर शीर्षक", "category": "श्रेणी", "transcript": "व्हॉइस ट्रान्स्क्रिप्ट",
        "generate": "प्रोसिजर तयार करा", "back_dashboard": "डॅशबोर्डवर परत",
        "welcome": "स्वागत आहे", "procedures": "प्रोसिजर", "steps": "स्टेप्स",
        "warnings": "इशारे", "start_recording": "व्हॉइस रेकॉर्डिंग सुरू करा",
        "stop_recording": "रेकॉर्डिंग थांबवा", "not_recording": "रेकॉर्डिंग नाही",
        "recording": "रेकॉर्डिंग... आता बोला", "recording_stopped": "रेकॉर्डिंग थांबले",
        "email": "ईमेल", "password": "पासवर्ड", "name": "पूर्ण नाव",
        "create_account": "खाते तयार करा", "have_account": "आधीच खाते आहे?",
        "no_account": "नवीन आहात?", "login_success": "लॉगिन यशस्वी.",
        "invalid_login": "अवैध ईमेल किंवा पासवर्ड.",
        "registered": "नोंदणी यशस्वी. कृपया लॉगिन करा.",
        "email_exists": "ईमेल आधीच नोंदणीकृत आहे.",
        "all_fields": "सर्व फील्ड आवश्यक आहेत.",
        "result_title": "प्रोसिजर निकाल", "voice_transcript": "व्हॉइस ट्रान्स्क्रिप्ट",
        "generated_procedure": "तयार केलेले प्रोसिजर",
        "keywords": "मुख्य विषय (NLP कीवर्ड)", "no_warnings": "कोणतेही इशारे आढळले नाहीत.",
        "voice_success": "व्हॉइस प्रोसिजरमध्ये यशस्वीरित्या रूपांतरित.",
        "voice_required": "शीर्षक आणि व्हॉइस ट्रान्स्क्रिप्ट आवश्यक.",
        "please_login": "कृपया आधी लॉगिन करा.",
        "not_found": "प्रोसिजर सापडले नाही.", "view": "पहा", "action": "क्रिया",
        "created": "तयार केले", "category_col": "श्रेणी", "title_col": "शीर्षक",
        "no_procedures": "अद्याप प्रोसिजर नाहीत.", "total_users": "एकूण वापरकर्ते",
        "total_procedures": "एकूण प्रोसिजर", "all_users": "सर्व वापरकर्ते",
        "all_procedures": "सर्व प्रोसिजर", "role": "भूमिका", "language": "भाषा",
        "access_denied": "प्रवेश नाकारला.",
        "profile": "प्रोफाइल", "download_txt": "TXT डाउनलोड करा", "copy": "कॉपी करा",
        "copied": "कॉपी झाले!", "speak_again": "पुन्हा बोला",
        "read_aloud": "मोठ्याने वाचा", "stop_reading": "थांबा",
        "theme": "थीम", "search": "शोधा",
        "upload_audio": "ऑडिओ अपलोड करा", "manual_create": "मॅन्युअल तयार करा",
        "translate_procedure": "प्रोसिजर भाषांतर",
        "friend_translator": "फ्रेंड ट्रान्सलेटर",
        "speak_message": "तुमचा संदेश बोला",
        "translate_to": "भाषांतर करा",
        "translate": "भाषांतर",
        "translated": "भाषांतरित",
        "all_steps": "सर्व स्टेप्स", "all_warnings": "सर्व इशारे",
        "user_procedures": "वापरकर्ता प्रोसिजर",
        "save": "जतन करा", "saved": "जतन केले",
        "saved_translations": "जतन केलेले भाषांतरे",
        "delete": "हटवा",
        "confirm_password": "पासवर्डची पुष्टी करा",
        "sensitive_area": "संवेदनशील क्षेत्र — कृपया पुन्हा साइन इन करा.",
        "confirm_open": "पुष्टी करा आणि उघडा",
        "recordings": "रेकॉर्डिंग्ज",
    },
    "es": {
        "app_name": "Voz a Procedimiento", "login": "Iniciar sesión",
        "register": "Registrarse", "logout": "Cerrar sesión", "dashboard": "Panel",
        "admin_dashboard": "Panel de Administrador", "speak": "Hablar para Procedimiento",
        "new_procedure": "Nuevo Procedimiento", "title": "Título del Procedimiento",
        "category": "Categoría", "transcript": "Transcripción de Voz",
        "generate": "Generar Procedimiento", "back_dashboard": "Volver al Panel",
        "welcome": "Bienvenido", "procedures": "Procedimientos", "steps": "Pasos",
        "warnings": "Advertencias", "start_recording": "Iniciar Grabación",
        "stop_recording": "Detener Grabación", "not_recording": "No grabando",
        "recording": "Grabando... hable ahora", "recording_stopped": "Grabación detenida",
        "email": "Correo", "password": "Contraseña", "name": "Nombre Completo",
        "create_account": "Crear Cuenta", "have_account": "¿Ya tienes cuenta?",
        "no_account": "¿Nuevo aquí?", "login_success": "Inicio de sesión exitoso.",
        "invalid_login": "Correo o contraseña inválidos.",
        "registered": "Registro exitoso. Por favor inicie sesión.",
        "email_exists": "Correo ya registrado.",
        "all_fields": "Todos los campos son obligatorios.",
        "result_title": "Resultado del Procedimiento",
        "voice_transcript": "Transcripción de Voz",
        "generated_procedure": "Procedimiento Generado",
        "keywords": "Temas Clave (Palabras NLP)",
        "no_warnings": "No se detectaron advertencias.",
        "voice_success": "Voz convertida a procedimiento exitosamente.",
        "voice_required": "Título y transcripción requeridos.",
        "please_login": "Por favor inicie sesión primero.",
        "not_found": "Procedimiento no encontrado.", "view": "Ver", "action": "Acción",
        "created": "Creado", "category_col": "Categoría", "title_col": "Título",
        "no_procedures": "Aún no hay procedimientos.", "total_users": "Total de Usuarios",
        "total_procedures": "Total de Procedimientos", "all_users": "Todos los Usuarios",
        "all_procedures": "Todos los Procedimientos", "role": "Rol", "language": "Idioma",
        "access_denied": "Acceso denegado.",
        "profile": "Perfil", "download_txt": "Descargar TXT", "copy": "Copiar",
        "copied": "¡Copiado!", "speak_again": "Hablar de nuevo",
        "read_aloud": "Leer en voz alta", "stop_reading": "Detener",
        "theme": "Tema", "search": "Buscar",
        "upload_audio": "Subir Audio", "manual_create": "Crear Manual",
        "translate_procedure": "Traducir Procedimiento",
        "friend_translator": "Traductor de Amigos",
        "speak_message": "Habla tu mensaje",
        "translate_to": "Traducir a",
        "translate": "Traducir",
        "translated": "Traducido",
        "all_steps": "Todos los Pasos", "all_warnings": "Todas las Advertencias",
        "user_procedures": "Procedimientos del Usuario",
        "save": "Guardar", "saved": "Guardado",
        "saved_translations": "Traducciones Guardadas",
        "delete": "Eliminar",
        "confirm_password": "Confirmar contraseña",
        "sensitive_area": "Área sensible — inicie sesión de nuevo.",
        "confirm_open": "Confirmar y abrir",
        "recordings": "Grabaciones",
    },
    "fr": {
        "app_name": "Voix en Procédure", "login": "Connexion", "register": "S'inscrire",
        "logout": "Déconnexion", "dashboard": "Tableau de bord",
        "admin_dashboard": "Tableau de bord Admin", "speak": "Parler pour Procédure",
        "new_procedure": "Nouvelle Procédure", "title": "Titre de la Procédure",
        "category": "Catégorie", "transcript": "Transcription Vocale",
        "generate": "Générer la Procédure", "back_dashboard": "Retour au Tableau de bord",
        "welcome": "Bienvenue", "procedures": "Procédures", "steps": "Étapes",
        "warnings": "Avertissements", "start_recording": "Démarrer l'enregistrement",
        "stop_recording": "Arrêter l'enregistrement", "not_recording": "Pas d'enregistrement",
        "recording": "Enregistrement... parlez maintenant",
        "recording_stopped": "Enregistrement arrêté", "email": "Email",
        "password": "Mot de passe", "name": "Nom Complet", "create_account": "Créer un Compte",
        "have_account": "Vous avez déjà un compte?", "no_account": "Nouveau ici?",
        "login_success": "Connexion réussie.", "invalid_login": "Email ou mot de passe invalide.",
        "registered": "Inscription réussie. Veuillez vous connecter.",
        "email_exists": "Email déjà enregistré.", "all_fields": "Tous les champs sont requis.",
        "result_title": "Résultat de la Procédure",
        "voice_transcript": "Transcription Vocale", "generated_procedure": "Procédure Générée",
        "keywords": "Sujets Clés (Mots-clés NLP)",
        "no_warnings": "Aucun avertissement détecté.",
        "voice_success": "Voix convertie en procédure avec succès.",
        "voice_required": "Titre et transcription requis.",
        "please_login": "Veuillez vous connecter d'abord.",
        "not_found": "Procédure introuvable.", "view": "Voir", "action": "Action",
        "created": "Créé", "category_col": "Catégorie", "title_col": "Titre",
        "no_procedures": "Aucune procédure pour le moment.", "total_users": "Total Utilisateurs",
        "total_procedures": "Total Procédures", "all_users": "Tous les Utilisateurs",
        "all_procedures": "Toutes les Procédures", "role": "Rôle", "language": "Langue",
        "access_denied": "Accès refusé.",
        "profile": "Profil", "download_txt": "Télécharger TXT", "copy": "Copier",
        "copied": "Copié!", "speak_again": "Parler à nouveau",
        "read_aloud": "Lire à haute voix", "stop_reading": "Arrêter",
        "theme": "Thème", "search": "Rechercher",
        "upload_audio": "Télécharger Audio", "manual_create": "Créer Manuel",
        "translate_procedure": "Traduire la Procédure",
        "friend_translator": "Traducteur d'Ami",
        "speak_message": "Parlez votre message",
        "translate_to": "Traduire en",
        "translate": "Traduire",
        "translated": "Traduit",
        "all_steps": "Toutes les Étapes", "all_warnings": "Tous les Avertissements",
        "user_procedures": "Procédures de l'Utilisateur",
        "save": "Enregistrer", "saved": "Enregistré",
        "saved_translations": "Traductions Enregistrées",
        "delete": "Supprimer",
        "confirm_password": "Confirmer le mot de passe",
        "sensitive_area": "Zone sensible — veuillez vous reconnecter.",
        "confirm_open": "Confirmer et ouvrir",
        "recordings": "Enregistrements",
    },
}


def get_lang():
    return session.get("language", "en")


def t(key):
    lang = get_lang()
    return TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(key, key)


@app.context_processor
def inject_t():
    return {
        "t": t,
        "current_lang": get_lang(),
        "available_langs": ["en", "hi", "mr", "es", "fr"],
    }


# ------------------------------------------------------------------
# V2P NLP ENGINE v2
# ------------------------------------------------------------------
WARNING_KEYWORDS = [
    "warning", "caution", "careful", "danger", "risk", "avoid",
    "do not", "don't", "never", "important", "alert", "critical",
    "hazard", "unsafe", "beware", "watch out", "stop immediately",
    "चेतावनी", "सावधान", "खतरा", "इशारा", "सूचना", "धोका"
]

CHECK_KEYWORDS = [
    "check", "verify", "ensure", "confirm", "validate", "test",
    "inspect", "review", "monitor", "measure", "compare", "audit",
    "double check", "make sure", "look at",
    "तपासा", "खात्री करा", "जांच करें", "सत्यापित करें"
]

ACTION_KEYWORDS = [
    "open", "close", "start", "stop", "restart", "connect",
    "disconnect", "press", "click", "insert", "remove", "delete",
    "clean", "replace", "turn on", "turn off", "switch", "toggle",
    "upload", "download", "install", "configure", "setup", "set",
    "create", "build", "launch", "enable", "disable", "update",
    "display", "promote", "attract", "use", "run", "execute",
    "save", "submit", "send", "call", "apply", "select",
    "उघडा", "बंद", "सुरू", "थांबवा", "खोलें", "बंद करें"
]

STRUCTURAL_CONNECTORS = [
    " first ", " secondly ", " second ", " then ", " next ",
    " after that ", " after ", " finally ", " lastly ",
    " also ", " moreover ", " additionally ", " furthermore ",
    " step ", " now ", " and then ", " so ",
    " पहले ", " फिर ", " उसके बाद ", " अंत में ",
    " पहिले ", " नंतर ", " शेवटी "
]

STOPWORDS = {
    "the", "and", "for", "that", "with", "this", "from", "then",
    "will", "have", "your", "into", "after", "before", "should",
    "must", "first", "next", "last", "also", "when", "where",
    "which", "what", "there", "their", "about", "would", "could",
    "just", "very", "more", "most", "some", "such", "only",
    "आणि", "हे", "ते", "के", "की", "को", "से", "में", "पर"
}


def nlp_split_sentences(text):
    text = (text or "").strip()
    if not text:
        return []

    parts = re.split(r"(?<=[.!?।])\s+|\n+|;\s+", text)

    final_parts = []
    for p in parts:
        p = p.strip()
        if not p:
            continue

        low = " " + p.lower() + " "
        idx_candidates = []
        for c in STRUCTURAL_CONNECTORS:
            start = 0
            while True:
                i = low.find(c, start)
                if i == -1:
                    break
                idx_candidates.append(i)
                start = i + len(c)

        if idx_candidates:
            idx_candidates = sorted(set(idx_candidates))
            prev = 0
            for i in idx_candidates:
                chunk = p[prev:i].strip()
                if chunk:
                    final_parts.append(chunk)
                prev = i
            tail = p[prev:].strip()
            if tail:
                final_parts.append(tail)
        else:
            final_parts.append(p)

    soft_breaks = [
        " used to ", " to communicate ", " promote ", " increase ",
        " improve ", " collect ", " send ", " sending ", " means ",
        " pressed by ", " attract ", " contain ", " containing ",
        " based on ", " including ", " such as ", " for example ",
        " because ", " while ", " when ", " that ", " which ",
        " and ", " or ", " but "
    ]

    result = []
    for chunk in final_parts:
        chunk = chunk.strip(" ,.-")
        if not chunk:
            continue

        if len(chunk) <= 75:
            result.append(chunk)
            continue

        low = " " + chunk.lower() + " "
        positions = []

        for kw in ACTION_KEYWORDS:
            kw_sp = " " + kw + " "
            start = 0
            while True:
                i = low.find(kw_sp, start)
                if i == -1:
                    break
                positions.append(i)
                start = i + len(kw_sp)

        for kw in soft_breaks:
            start = 0
            while True:
                i = low.find(kw, start)
                if i == -1:
                    break
                positions.append(i)
                start = i + len(kw)

        positions = sorted(set(positions))

        if positions:
            prev = 0
            for i in positions:
                seg = chunk[prev:i].strip(" ,.-")
                if len(seg) >= 3:
                    result.append(seg)
                prev = i
            tail = chunk[prev:].strip(" ,.-")
            if len(tail) >= 3:
                result.append(tail)
        else:
            words = chunk.split()
            current = []
            for w in words:
                current.append(w)
                if len(" ".join(current)) >= 75:
                    result.append(" ".join(current))
                    current = []
            if current:
                result.append(" ".join(current))

    cleaned = []
    for p in result:
        p = p.strip(" ,.-")
        if len(p) < 3:
            continue
        if cleaned and len(p) < 22:
            cleaned[-1] = cleaned[-1] + " " + p
        else:
            cleaned.append(p)

    return cleaned


def nlp_classify(sentence):
    lower = sentence.lower()

    if any(w in lower for w in WARNING_KEYWORDS):
        return "warning"

    if any(w in lower for w in CHECK_KEYWORDS):
        return "check"

    first_words = " ".join(lower.split()[:4])
    if any(w in first_words for w in ACTION_KEYWORDS):
        return "action"

    return "normal"


def nlp_extract_keywords(text, top_n=12):
    words = re.findall(r"[\w\u0900-\u097F]{3,}", (text or "").lower())
    freq = {}
    for w in words:
        if w in STOPWORDS:
            continue
        freq[w] = freq.get(w, 0) + 1
    ranked = sorted(freq.items(), key=lambda x: (-x[1], -len(x[0])))
    return [w for w, _ in ranked[:top_n]]


def generate_procedure(original_text):
    text = (original_text or "").strip()
    if not text:
        return "", [], [], []

    sentences = nlp_split_sentences(text)

    steps = []
    warnings = []
    step_no = 1

    for s in sentences:
        stype = nlp_classify(s)
        if stype == "warning":
            warnings.append(s)
        steps.append({
            "step_number": step_no,
            "description": s,
            "step_type": stype
        })
        step_no += 1

    lines = []
    for s in steps:
        if s["step_type"] == "warning":
            lines.append(f"WARNING: {s['description']}")
        elif s["step_type"] == "check":
            lines.append(f"{s['step_number']}. [CHECK] {s['description']}")
        elif s["step_type"] == "action":
            lines.append(f"{s['step_number']}. [ACTION] {s['description']}")
        else:
            lines.append(f"{s['step_number']}. {s['description']}")

    if warnings:
        lines.append("")
        lines.append("Warnings:")
        for w in warnings:
            lines.append(f" - {w}")

    keywords = nlp_extract_keywords(text)
    return "\n".join(lines), steps, warnings, keywords


# ------------------------------------------------------------------
# AUTH HELPERS (no re-auth prompt when going back to dashboard)
# ------------------------------------------------------------------
def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/transcribe") or request.path.startswith("/translate-ajax") \
                    or request.path.startswith("/translator/save") or request.is_json:
                return jsonify({"error": "Session expired. Please login again."}), 401
            flash(t("please_login"), "error")
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash(t("please_login"), "error")
            return redirect(url_for("login", next=request.path))
        if session.get("user_role") != "admin":
            flash(t("access_denied"), "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper


# ------------------------------------------------------------------
# AUDIO TRANSCRIPTION
# ------------------------------------------------------------------
def _safe_remove(path):
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def transcribe_audio_file(path, lang="en"):
    import speech_recognition as sr

    sound = None
    cleaned_path = None

    try:
        from pydub import AudioSegment
        from pydub.silence import detect_leading_silence

        sound = AudioSegment.from_file(path)
        duration_ms = len(sound)
        if duration_ms < 500:
            raise Exception("Audio clip is too short. Speak at least 1 second.")

        start_trim = detect_leading_silence(sound, silence_threshold=-45.0, chunk_size=25)
        if start_trim >= duration_ms - 500:
            start_trim = 0

        trimmed = sound[start_trim:]
        filtered = trimmed.high_pass_filter(350).low_pass_filter(3000)
        filtered = filtered.apply_gain(+6)

        base, _ = os.path.splitext(path)
        cleaned_path = base + "_clean.wav"
        filtered.export(cleaned_path, format="wav")
        path = cleaned_path
        sound = filtered
    except Exception as e:
        log.warning("Audio pre-processing failed (using raw file): %s", e)
        try:
            from pydub import AudioSegment
            sound = AudioSegment.from_file(path)
        except Exception as e2:
            raise Exception(f"Could not read audio file: {e2}")

    recognizer = sr.Recognizer()
    recognizer.energy_threshold = 300
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.8

    selected_map = {
        "en": "en-US", "hi": "hi-IN", "mr": "mr-IN",
        "es": "es-ES", "fr": "fr-FR"
    }
    selected = selected_map.get(lang, "en-US")
    langs_to_try = [selected, "en-US", "hi-IN", "mr-IN", "es-ES", "fr-FR"]
    ordered = list(dict.fromkeys(langs_to_try))

    CHUNK_MS = 25000
    total_ms = len(sound)
    all_text = []
    first_error = None

    base, _ = os.path.splitext(path)
    chunk_paths = []

    try:
        for start in range(0, total_ms, CHUNK_MS):
            chunk = sound[start:start + CHUNK_MS]
            if len(chunk) < 500:
                continue

            chunk_path = f"{base}_chunk_{start}.wav"
            chunk_paths.append(chunk_path)
            chunk.export(chunk_path, format="wav")

            best_text = ""
            for language in ordered:
                try:
                    with sr.AudioFile(chunk_path) as source:
                        audio = recognizer.record(source)
                    text = recognizer.recognize_google(audio, language=language)
                    if text and len(text.strip()) > len(best_text.strip()):
                        best_text = text.strip()
                    if best_text and len(best_text) >= 4:
                        break
                except sr.UnknownValueError:
                    if first_error is None:
                        first_error = "Audio was unclear or silent."
                    continue
                except sr.RequestError as e:
                    if first_error is None:
                        first_error = f"Speech API unreachable: {e}"
                    continue

            if best_text:
                all_text.append(best_text)
    finally:
        for cp in chunk_paths:
            _safe_remove(cp)
        _safe_remove(cleaned_path)

    final = " ".join(all_text).strip()
    if final:
        return final

    raise Exception(
        first_error or "Speech unclear. Move closer to the mic and speak clearly."
    )


# ------------------------------------------------------------------
# TRANSLATE HELPER
# ------------------------------------------------------------------
def translate_text(text, target_lang="en", source_lang="auto"):
    if not text:
        return ""
    try:
        import requests

        url = "https://translate.googleapis.com/translate_a/single"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0 Safari/537.36"
            )
        }

        chunks = []
        step = 4500
        for i in range(0, len(text), step):
            chunks.append(text[i:i + step])

        out_parts = []
        for chunk in chunks:
            params = {
                "client": "gtx",
                "sl": source_lang,
                "tl": target_lang,
                "dt": "t",
                "q": chunk,
            }
            r = requests.get(url, params=params, headers=headers, timeout=15)
            r.raise_for_status()
            data = r.json()
            translated = "".join(part[0] for part in data[0] if part and part[0])
            out_parts.append(translated)

        return "".join(out_parts)
    except Exception as e:
        log.warning("Translate failed: %s", e)
        return text


# ------------------------------------------------------------------
# JSON ERROR HANDLERS
# ------------------------------------------------------------------
@app.errorhandler(HTTPException)
def handle_http_exception(e):
    if request.path.startswith("/transcribe") or request.path.startswith("/translate-ajax") \
            or request.path.startswith("/translator") or request.path.startswith("/upload-recording") \
            or request.path.startswith("/recording") or request.path.startswith("/admin/recording") \
            or request.is_json:
        return jsonify({"error": e.description}), e.code
    return e


@app.errorhandler(Exception)
def handle_generic_exception(e):
    log.exception("Unhandled exception")
    if request.path.startswith("/transcribe") or request.path.startswith("/translate-ajax") \
            or request.path.startswith("/translator") or request.path.startswith("/upload-recording") \
            or request.path.startswith("/recording") or request.path.startswith("/admin/recording") \
            or request.is_json:
        return jsonify({"error": str(e)}), 500
    return "Internal Server Error", 500


# ------------------------------------------------------------------
# AJAX TRANSCRIBE
# ------------------------------------------------------------------
@app.route("/transcribe", methods=["POST"])
@login_required
def transcribe_route():
    raw_path = None
    wav_path = None
    try:
        if "audio" not in request.files:
            return jsonify({"error": "No audio file uploaded"}), 400

        audio_file = request.files["audio"]
        if not audio_file or audio_file.filename == "":
            return jsonify({"error": "Empty audio file"}), 400

        ext = os.path.splitext(secure_filename(audio_file.filename))[1].lower() or ".webm"
        if ext not in (".webm", ".mp4", ".m4a", ".ogg", ".wav", ".mp3"):
            ext = ".webm"

        upload_dir = os.path.join(os.getcwd(), "generated_pdfs")
        os.makedirs(upload_dir, exist_ok=True)

        raw_path = os.path.join(upload_dir, f"voice_{uuid.uuid4().hex}{ext}")
        audio_file.save(raw_path)

        size = os.path.getsize(raw_path)
        if size < 2500:
            return jsonify({"error": "Recording too short. Speak at least 1 second."}), 400
        if size > 25 * 1024 * 1024:
            return jsonify({"error": "Audio file is too large (max 25 MB)."}), 413

        if ext == ".wav":
            wav_path = raw_path
        else:
            wav_path = os.path.join(upload_dir, f"voice_{uuid.uuid4().hex}.wav")
            try:
                from pydub import AudioSegment
                if FFMPEG_PATH:
                    AudioSegment.converter = FFMPEG_PATH
                AudioSegment.from_file(raw_path).export(wav_path, format="wav")
            except Exception as e:
                log.exception("FFmpeg conversion failed")
                return jsonify({"error": f"Audio conversion failed: {e}"}), 500

        text = transcribe_audio_file(wav_path, lang=get_lang())
        return jsonify({"transcript": text})

    except Exception as e:
        log.exception("Transcribe error")
        return jsonify({"error": str(e)}), 500
    finally:
        if wav_path and wav_path != raw_path:
            _safe_remove(wav_path)
        _safe_remove(raw_path)


# ------------------------------------------------------------------
# AJAX TRANSLATE
# ------------------------------------------------------------------
@app.route("/translate-ajax", methods=["POST"])
@login_required
def translate_ajax():
    try:
        data = request.get_json(silent=True) or {}
        text = (data.get("text") or "").strip()
        target = (data.get("target") or "en").strip()

        if not text:
            return jsonify({"error": "No text"}), 400

        translated = translate_text(text, target_lang=target)
        return jsonify({"translated": translated})
    except Exception as e:
        log.exception("Translate AJAX error")
        return jsonify({"error": str(e)}), 500


# ------------------------------------------------------------------
# TRANSLATOR SAVE / DELETE
# ------------------------------------------------------------------
@app.route("/translator/save", methods=["POST"])
@login_required
def translator_save():
    conn = None
    cursor = None
    try:
        data = request.get_json(silent=True) or {}
        source_text = (data.get("source_text") or "").strip()
        translated_text = (data.get("translated_text") or "").strip()
        target_lang = (data.get("target_lang") or "en").strip()
        source_lang = (data.get("source_lang") or "auto").strip()

        if not source_text or not translated_text:
            return jsonify({"error": "Missing text"}), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO translations (user_id, source_text, source_lang, translated_text, target_lang) "
            "VALUES (%s, %s, %s, %s, %s)",
            (session["user_id"], source_text, source_lang, translated_text, target_lang)
        )
        conn.commit()
        return jsonify({"status": "saved"})
    except Exception as e:
        log.exception("Save translation error")
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@app.route("/translator/delete/<int:translation_id>", methods=["POST"])
@login_required
def translator_delete(translation_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM translations WHERE translation_id = %s AND user_id = %s",
            (translation_id, session["user_id"])
        )
        conn.commit()
        return jsonify({"status": "deleted"})
    except Exception as e:
        log.exception("Delete translation error")
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ------------------------------------------------------------------
# RECORDINGS
# ------------------------------------------------------------------
@app.route("/upload-recording", methods=["POST"])
@login_required
def upload_recording():
    audio = request.files.get("audio")
    if not audio or audio.filename == "":
        return jsonify({"error": "No audio file"}), 400

    try:
        duration = int(request.form.get("duration", 0) or 0)
    except ValueError:
        duration = 0

    upload_dir = os.path.join(os.getcwd(), "static", "recordings")
    os.makedirs(upload_dir, exist_ok=True)

    ext = os.path.splitext(secure_filename(audio.filename))[1].lower() or ".webm"
    fname = f"rec_{uuid.uuid4().hex}{ext}"
    fpath = os.path.join(upload_dir, fname)
    audio.save(fpath)

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO recordings (user_id, filename, path, duration_sec) VALUES (%s, %s, %s, %s)",
            (session["user_id"], audio.filename, fname, duration)
        )
        rec_id = cursor.lastrowid
        conn.commit()
        return jsonify({"ok": True, "recording_id": rec_id, "filename": audio.filename})
    except Exception as e:
        log.exception("upload-recording error")
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@app.route("/recording/<int:recording_id>")
@login_required
def recording_file(recording_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT filename, path FROM recordings WHERE recording_id=%s AND user_id=%s",
            (recording_id, session["user_id"])
        )
        rec = cursor.fetchone()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    if not rec:
        return jsonify({"error": "Not found"}), 404

    fpath = os.path.join(os.getcwd(), "static", "recordings", rec["path"])
    if not os.path.exists(fpath):
        return jsonify({"error": "File missing"}), 404

    as_dl = request.args.get("download") == "1"
    return send_file(fpath, as_attachment=as_dl, download_name=rec["filename"])


# ------------------------------------------------------------------
# CORE ROUTES
# ------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("splash.html")


@app.route("/check-login")
def check_login():
    if "user_id" in session:
        return redirect(url_for("voice_to_procedure"))
    return redirect(url_for("login"))


@app.route("/health")
def health():
    status = {"status": "ok", "database": "unknown", "ffmpeg": bool(FFMPEG_PATH)}
    try:
        conn = get_db_connection()
        conn.close()
        status["database"] = "connected"
        return status, 200
    except Exception as e:
        status["status"] = "error"
        status["database"] = "failed"
        status["message"] = str(e)
        return status, 500


@app.route("/set-language/<lang>")
def set_language(lang):
    if lang in TRANSLATIONS:
        session["language"] = lang
    return redirect(request.referrer or url_for("voice_to_procedure"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash(t("all_fields"), "error")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return redirect(url_for("register"))

        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("SELECT user_id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                flash(t("email_exists"), "error")
                return redirect(url_for("register"))

            password_hash = generate_password_hash(password)
            cursor.execute(
                "INSERT INTO users (name, email, password, role, language) VALUES (%s, %s, %s, %s, %s)",
                (name, email, password_hash, "user", get_lang())
            )
            new_user_id = cursor.lastrowid
            conn.commit()

            session.permanent = True
            session["user_id"] = new_user_id
            session["user_name"] = name
            session["user_role"] = "user"

            flash(t("registered"), "success")
            return redirect(url_for("voice_to_procedure"))
        except Exception as e:
            log.exception("Register error")
            flash("Registration failed. Please try again.", "error")
            return redirect(url_for("register"))
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    next_url = request.form.get("next") or request.args.get("next") or ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if email == getattr(Config, "ADMIN_EMAIL", None) and \
                password == getattr(Config, "ADMIN_PASSWORD", None):
            session.permanent = True
            session["user_id"] = 0
            session["user_name"] = "Administrator"
            session["user_role"] = "admin"
            flash(t("login_success"), "success")
            return redirect(next_url if next_url.startswith("/") else url_for("admin_dashboard"))

        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
            user = cursor.fetchone()
        except Exception as e:
            log.exception("Login DB error")
            flash("Login temporarily unavailable. Please try again.", "error")
            return render_template("login.html"), 503
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

        if user and check_password_hash(user["password"], password):
            session.permanent = True
            session["user_id"] = user["user_id"]
            session["user_name"] = user["name"]
            session["user_role"] = user.get("role", "user")
            if user.get("language"):
                session["language"] = user["language"]

            if next_url.startswith("/"):
                flash(t("login_success"), "success")
                return redirect(next_url)

            if session["user_role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            flash(t("login_success"), "success")
            return redirect(url_for("voice_to_procedure"))

        flash(t("invalid_login"), "error")
        return render_template("login.html"), 401

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------------
# DASHBOARD — simple login_required, never asks password again
# ------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT procedure_id, title, category, created_at FROM procedures "
            "WHERE user_id = %s ORDER BY created_at DESC",
            (session["user_id"],)
        )
        procedures = cursor.fetchall()

        cursor.execute(
            "SELECT COUNT(*) AS total FROM procedures WHERE user_id = %s",
            (session["user_id"],)
        )
        total = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT COUNT(*) AS total FROM procedure_steps "
            "WHERE procedure_id IN (SELECT procedure_id FROM procedures WHERE user_id = %s)",
            (session["user_id"],)
        )
        total_steps = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT COUNT(*) AS total FROM procedure_warnings "
            "WHERE procedure_id IN (SELECT procedure_id FROM procedures WHERE user_id = %s)",
            (session["user_id"],)
        )
        total_warnings = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT recording_id, filename, duration_sec, created_at FROM recordings "
            "WHERE user_id=%s ORDER BY created_at DESC LIMIT 50",
            (session["user_id"],)
        )
        recordings = cursor.fetchall()

        return render_template(
            "dashboard.html",
            procedures=procedures,
            total=total,
            total_steps=total_steps,
            total_warnings=total_warnings,
            recordings=recordings
        )
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@app.route("/profile")
@login_required
def profile():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT user_id, name, email, role, language, created_at "
            "FROM users WHERE user_id = %s",
            (session["user_id"],)
        )
        user = cursor.fetchone()

        if not user:
            flash("User not found.", "error")
            return redirect(url_for("voice_to_procedure"))

        cursor.execute(
            "SELECT COUNT(*) AS total FROM procedures WHERE user_id = %s",
            (session["user_id"],)
        )
        total = cursor.fetchone()["total"]

        return render_template("profile.html", user=user, total=total)
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ------------------------------------------------------------------
# ADMIN DASHBOARD (with all users, procedures, recordings, translations)
# ------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_dashboard():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT user_id, name, email, role, language, created_at "
            "FROM users ORDER BY created_at DESC"
        )
        users = cursor.fetchall()

        cursor.execute("SELECT COUNT(*) AS total FROM users")
        total_users = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM procedures")
        total_procedures = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT p.procedure_id, p.title, p.category, p.created_at, u.name AS user_name "
            "FROM procedures p JOIN users u ON p.user_id = u.user_id "
            "ORDER BY p.created_at DESC LIMIT 50"
        )
        procedures = cursor.fetchall()

        cursor.execute("SELECT COUNT(*) AS total FROM procedure_steps")
        total_steps = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM procedure_warnings")
        total_warnings = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT r.recording_id, r.filename, r.duration_sec, r.created_at, "
            "r.user_id, u.name AS user_name "
            "FROM recordings r LEFT JOIN users u ON r.user_id = u.user_id "
            "ORDER BY r.created_at DESC LIMIT 100"
        )
        recordings = cursor.fetchall()

        cursor.execute("SELECT COUNT(*) AS total FROM recordings")
        total_recordings = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT t.translation_id, t.user_id, u.name AS user_name, "
            "t.source_text, t.translated_text, t.source_lang, t.target_lang, t.created_at "
            "FROM translations t LEFT JOIN users u ON t.user_id = u.user_id "
            "ORDER BY t.created_at DESC LIMIT 100"
        )
        translations = cursor.fetchall()

        cursor.execute("SELECT COUNT(*) AS total FROM translations")
        total_translations = cursor.fetchone()["total"]

        return render_template(
            "admin_dashboard.html",
            users=users,
            procedures=procedures,
            recordings=recordings,
            translations=translations,
            total_users=total_users,
            total_procedures=total_procedures,
            total_steps=total_steps,
            total_warnings=total_warnings,
            total_recordings=total_recordings,
            total_translations=total_translations
        )
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ------------------------------------------------------------------
# ADMIN ACTIONS: delete user, procedure, recording, translation
# ------------------------------------------------------------------
@app.route("/admin/delete-user/<int:user_id>", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT role FROM users WHERE user_id = %s", (user_id,))
        u = cursor.fetchone()
        if not u:
            flash("User not found.", "error")
            return redirect(url_for("admin_dashboard"))
        if u["role"] == "admin":
            flash("Cannot delete an admin account.", "error")
            return redirect(url_for("admin_dashboard"))

        # remove recording files from disk
        cursor.execute("SELECT path FROM recordings WHERE user_id = %s", (user_id,))
        for rec in cursor.fetchall():
            _safe_remove(os.path.join(os.getcwd(), "static", "recordings", rec["path"]))

        cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        conn.commit()
        flash("User and all their data deleted.", "success")
    except Exception as e:
        log.exception("Admin delete user error")
        flash("Could not delete user.", "error")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/delete-procedure/<int:procedure_id>", methods=["POST"])
@admin_required
def admin_delete_procedure(procedure_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM procedures WHERE procedure_id = %s", (procedure_id,))
        conn.commit()
        flash("Procedure deleted.", "success")
    except Exception as e:
        log.exception("Admin delete procedure error")
        flash("Could not delete procedure.", "error")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/recording/<int:recording_id>")
@admin_required
def admin_recording_file(recording_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT filename, path FROM recordings WHERE recording_id = %s",
            (recording_id,)
        )
        rec = cursor.fetchone()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    if not rec:
        return jsonify({"error": "Not found"}), 404

    fpath = os.path.join(os.getcwd(), "static", "recordings", rec["path"])
    if not os.path.exists(fpath):
        return jsonify({"error": "File missing"}), 404

    as_dl = request.args.get("download") == "1"
    return send_file(fpath, as_attachment=as_dl, download_name=rec["filename"])


@app.route("/admin/delete-recording/<int:recording_id>", methods=["POST"])
@admin_required
def admin_delete_recording(recording_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT path FROM recordings WHERE recording_id = %s", (recording_id,))
        rec = cursor.fetchone()
        if rec:
            fpath = os.path.join(os.getcwd(), "static", "recordings", rec["path"])
            _safe_remove(fpath)
            cursor.execute("DELETE FROM recordings WHERE recording_id = %s", (recording_id,))
            conn.commit()
            flash("Recording deleted.", "success")
        else:
            flash("Recording not found.", "error")
    except Exception as e:
        log.exception("Admin delete recording error")
        flash("Could not delete recording.", "error")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/delete-translation/<int:translation_id>", methods=["POST"])
@admin_required
def admin_delete_translation(translation_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM translations WHERE translation_id = %s", (translation_id,))
        conn.commit()
        flash("Translation deleted.", "success")
    except Exception as e:
        log.exception("Admin delete translation error")
        flash("Could not delete translation.", "error")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
    return redirect(url_for("admin_dashboard"))


@app.route("/translator")
@login_required
def translator():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT translation_id, source_text, source_lang, translated_text, target_lang, created_at "
            "FROM translations WHERE user_id = %s ORDER BY created_at DESC LIMIT 20",
            (session["user_id"],)
        )
        saved = cursor.fetchall()
        return render_template("translator.html", saved=saved)
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ------------------------------------------------------------------
# VOICE -> DETAILS -> GENERATE
# ------------------------------------------------------------------
@app.route("/voice-to-procedure", methods=["GET", "POST"])
@login_required
def voice_to_procedure():
    if request.method == "POST":
        transcript = request.form.get("transcript", "").strip()
        raw_path = None
        wav_path = None

        if not transcript and "audio" in request.files:
            audio_file = request.files["audio"]
            if audio_file and audio_file.filename != "":
                try:
                    ext = os.path.splitext(secure_filename(audio_file.filename))[1].lower() or ".webm"
                    if ext not in (".webm", ".mp4", ".m4a", ".ogg", ".wav", ".mp3"):
                        ext = ".webm"

                    upload_dir = os.path.join(os.getcwd(), "generated_pdfs")
                    os.makedirs(upload_dir, exist_ok=True)

                    raw_path = os.path.join(upload_dir, f"voice_{uuid.uuid4().hex}{ext}")
                    audio_file.save(raw_path)

                    if ext == ".wav":
                        wav_path = raw_path
                    else:
                        wav_path = os.path.join(upload_dir, f"voice_{uuid.uuid4().hex}.wav")
                        from pydub import AudioSegment
                        if FFMPEG_PATH:
                            AudioSegment.converter = FFMPEG_PATH
                        AudioSegment.from_file(raw_path).export(wav_path, format="wav")

                    transcript = transcribe_audio_file(wav_path, lang=get_lang())
                except Exception as e:
                    log.exception("Voice transcription failed")
                    flash(f"Audio transcription failed: {e}", "error")
                    return redirect(url_for("voice_to_procedure"))
                finally:
                    if wav_path and wav_path != raw_path:
                        _safe_remove(wav_path)
                    _safe_remove(raw_path)

        if not transcript:
            flash("Transcript is required.", "error")
            return redirect(url_for("voice_to_procedure"))

        session["pending_transcript"] = transcript
        return redirect(url_for("procedure_details"))

    return render_template("voice_to_procedure.html")


@app.route("/procedure-details", methods=["GET", "POST"])
@login_required
def procedure_details():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        transcript = session.get("pending_transcript", "")

        if not title or not transcript:
            flash(t("voice_required"), "error")
            return redirect(url_for("procedure_details"))

        generated_text, steps, warnings, keywords = generate_procedure(transcript)

        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                "INSERT INTO procedures (user_id, title, category, original_text, generated_text) "
                "VALUES (%s, %s, %s, %s, %s)",
                (session["user_id"], title, category, transcript, generated_text)
            )
            procedure_id = cursor.lastrowid

            for s in steps:
                cursor.execute(
                    "INSERT INTO procedure_steps (procedure_id, step_number, description, step_type) "
                    "VALUES (%s, %s, %s, %s)",
                    (procedure_id, s["step_number"], s["description"], s["step_type"])
                )

            for w in warnings:
                cursor.execute(
                    "INSERT INTO procedure_warnings (procedure_id, warning_text) "
                    "VALUES (%s, %s)",
                    (procedure_id, w)
                )

            conn.commit()
            session.pop("pending_transcript", None)
            flash(t("voice_success"), "success")
            return redirect(url_for("view_procedure", procedure_id=procedure_id))
        except Exception as e:
            log.exception("Procedure save error")
            if conn:
                conn.rollback()
            flash("Could not save procedure. Please try again.", "error")
            return redirect(url_for("procedure_details"))
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    transcript = session.get("pending_transcript", "")
    if not transcript:
        return redirect(url_for("voice_to_procedure"))

    return render_template("procedure_details.html", transcript=transcript)


@app.route("/create", methods=["GET", "POST"])
def create_alias():
    return voice_to_procedure()


@app.route("/procedure/<int:procedure_id>/result")
@login_required
def procedure_result(procedure_id):
    return view_procedure(procedure_id)


@app.route("/procedure/<int:procedure_id>")
@login_required
def view_procedure(procedure_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Admin can view any procedure; normal user only their own
        if session.get("user_role") == "admin":
            cursor.execute(
                "SELECT * FROM procedures WHERE procedure_id = %s",
                (procedure_id,)
            )
        else:
            cursor.execute(
                "SELECT * FROM procedures WHERE procedure_id = %s AND user_id = %s",
                (procedure_id, session["user_id"])
            )
        procedure = cursor.fetchone()

        if not procedure:
            flash(t("not_found"), "error")
            return redirect(url_for("admin_dashboard" if session.get("user_role") == "admin" else "dashboard"))

        cursor.execute(
            "SELECT * FROM procedure_steps WHERE procedure_id = %s ORDER BY step_number",
            (procedure_id,)
        )
        steps = cursor.fetchall()

        cursor.execute(
            "SELECT * FROM procedure_warnings WHERE procedure_id = %s",
            (procedure_id,)
        )
        warnings = cursor.fetchall()

        if session.get("user_role") == "admin":
            cursor.execute(
                "SELECT recording_id, filename, duration_sec, created_at FROM recordings "
                "WHERE user_id=%s ORDER BY created_at DESC LIMIT 50",
                (procedure["user_id"],)
            )
        else:
            cursor.execute(
                "SELECT recording_id, filename, duration_sec, created_at FROM recordings "
                "WHERE user_id=%s ORDER BY created_at DESC LIMIT 50",
                (session["user_id"],)
            )
        recordings = cursor.fetchall()

        keywords = nlp_extract_keywords(procedure["original_text"] or "")

        return render_template(
            "view_procedure.html",
            procedure=procedure,
            steps=steps,
            warnings=warnings,
            keywords=keywords,
            recordings=recordings
        )
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ------------------------------------------------------------------
# INIT DB
# ------------------------------------------------------------------
@app.route("/init-db")
def init_db():
    expected = os.environ.get("INIT_DB_TOKEN", "")
    provided = request.args.get("token", "") or request.headers.get("X-Init-Token", "")
    if not expected or provided != expected:
        return jsonify({"error": "Forbidden"}), 403

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(150) UNIQUE NOT NULL,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(20) DEFAULT 'user',
            language VARCHAR(10) DEFAULT 'en',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS procedures (
            procedure_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            title VARCHAR(200) NOT NULL,
            category VARCHAR(100),
            original_text TEXT NOT NULL,
            generated_text TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS procedure_steps (
            step_id INT AUTO_INCREMENT PRIMARY KEY,
            procedure_id INT NOT NULL,
            step_number INT NOT NULL,
            description TEXT NOT NULL,
            step_type VARCHAR(30) DEFAULT 'normal',
            FOREIGN KEY (procedure_id) REFERENCES procedures(procedure_id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS procedure_warnings (
            warning_id INT AUTO_INCREMENT PRIMARY KEY,
            procedure_id INT NOT NULL,
            warning_text TEXT NOT NULL,
            FOREIGN KEY (procedure_id) REFERENCES procedures(procedure_id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS translations (
            translation_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            source_text TEXT NOT NULL,
            source_lang VARCHAR(20),
            translated_text TEXT NOT NULL,
            target_lang VARCHAR(20),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS recordings (
            recording_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            filename VARCHAR(255),
            path VARCHAR(255) NOT NULL,
            duration_sec INT DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
        """)

        conn.commit()
        return "Database tables created successfully!"
    except Exception as e:
        log.exception("init-db failed")
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ------------------------------------------------------------------
# PWA SERVICE WORKER
# ------------------------------------------------------------------
@app.route("/sw.js")
def service_worker():
    return app.send_static_file("sw.js")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=False, host="0.0.0.0", port=port)