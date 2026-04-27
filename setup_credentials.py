# etl_credentials.py
# ══════════════════════════════════════════════════════════════════════════════
# GESTION SÉCURISÉE DES CREDENTIALS — Windows Credential Manager (keyring)
#
# Les mots de passe sont stockés dans le Credential Manager de Windows,
# chiffrés via DPAPI (lié au compte Windows courant).
# Aucun mot de passe n'apparaît en clair dans un fichier.
#
# ── UTILISATION ──────────────────────────────────────────────────────────────
#
#   1ère utilisation (enregistrement des secrets) :
#       python etl_credentials.py --setup
#
#   Vérification des secrets enregistrés :
#       python etl_credentials.py --list
#
#   Suppression de tous les secrets :
#       python etl_credentials.py --delete
#
#   Dans le pipeline ETL :
#       from etl_credentials import get_db_config
#       cfg = get_db_config()
#       # cfg["source"]["password"], cfg["dest"]["password"], etc.
#
# ── INSTALLATION ─────────────────────────────────────────────────────────────
#   pip install keyring
# ══════════════════════════════════════════════════════════════════════════════

import keyring
import getpass
import argparse
import sys
import os

# ── Identifiants utilisés comme clés dans le Credential Manager ──────────────
# Format : SERVICE_NAME  →  affiché dans "Gestionnaire d'informations d'identification"
#          USERNAME       →  identifie le secret dans ce service

APP_NAME = "ETL_SIGDEP"          # Préfixe visible dans le Credential Manager

# Définition de tous les secrets gérés :
#   (service_name, username, description_affichée_au_setup)
CREDENTIALS_SCHEMA = [
    # ── Base source (OpenMRS local) ───────────────────────────────────────────
    (f"{APP_NAME}_SOURCE", "host",     "Hôte base sigdep        (ex: localhost)"),
    (f"{APP_NAME}_SOURCE", "user",     "Utilisateur base sigdep (ex: root)"),
    (f"{APP_NAME}_SOURCE", "password", "Mot de passe base sigdep"),
    (f"{APP_NAME}_SOURCE", "database", "Nom base sigdep "),

    # ── Base intermédiaire locale (bd_listing) ─────────────────────────────────
    (f"{APP_NAME}_DEST",   "host",     "Hôte base listing         (ex: localhost)"),
    (f"{APP_NAME}_DEST",   "user",     "Utilisateur base listing  (ex: root)"),
    (f"{APP_NAME}_DEST",   "password", "Mot de passe base listing"),
    (f"{APP_NAME}_DEST",   "database", "Nom base listing"),

    # ── Base distante (serveur distant) ──────────────────────────────────────
    (f"{APP_NAME}_REMOTE", "host",     "Hôte base distante       (ex: 192.168.1.10)"),
    (f"{APP_NAME}_REMOTE", "port",     "Port base distante        (ex: 3306)"),
    (f"{APP_NAME}_REMOTE", "user",     "Utilisateur base distante"),
    (f"{APP_NAME}_REMOTE", "password", "Mot de passe base distante"),
    (f"{APP_NAME}_REMOTE", "database", "Nom base distante"),
]


# ══════════════════════════════════════════════════════════════════════════════
# API PUBLIQUE — utilisée par etl_pipeline.py
# ══════════════════════════════════════════════════════════════════════════════

def get_secret(service: str, username: str) -> str:
    """
    Lit un secret depuis le Credential Manager.
    Lève RuntimeError si le secret est absent (setup non effectué).
    """
    value = keyring.get_password(service, username)
    if value is None:
        raise RuntimeError(
            f"Secret introuvable : service='{service}', username='{username}'.\n"
            f"Lancez d'abord : python etl_credentials.py --setup"
        )
    return value


def get_db_config() -> dict:
    """
    Retourne un dictionnaire structuré avec tous les paramètres de connexion.

    Structure retournée :
    {
        "source": {"host": ..., "user": ..., "password": ..., "database": ...},
        "dest":   {"host": ..., "user": ..., "password": ..., "database": ...},
        "remote": {"host": ..., "user": ..., "password": ..., "database": ..., "port": ...},
    }
    """
    return {
        "source": {
            "host":     get_secret(f"{APP_NAME}_SOURCE", "host"),
            "user":     get_secret(f"{APP_NAME}_SOURCE", "user"),
            "password": get_secret(f"{APP_NAME}_SOURCE", "password"),
            "database": get_secret(f"{APP_NAME}_SOURCE", "database"),
        },
        "dest": {
            "host":     get_secret(f"{APP_NAME}_DEST", "host"),
            "user":     get_secret(f"{APP_NAME}_DEST", "user"),
            "password": get_secret(f"{APP_NAME}_DEST", "password"),
            "database": get_secret(f"{APP_NAME}_DEST", "database"),
        },
        "remote": {
            "host":     get_secret(f"{APP_NAME}_REMOTE", "host"),
            "port":     int(get_secret(f"{APP_NAME}_REMOTE", "port")),
            "user":     get_secret(f"{APP_NAME}_REMOTE", "user"),
            "password": get_secret(f"{APP_NAME}_REMOTE", "password"),
            "database": get_secret(f"{APP_NAME}_REMOTE", "database"),
        },
    }


# ══════════════════════════════════════════════════════════════════════════════
# COMMANDES CLI — setup / list / delete
# ══════════════════════════════════════════════════════════════════════════════

def cmd_setup():
    """
    Invite l'utilisateur à saisir chaque secret et le stocke dans le
    Credential Manager. Les mots de passe sont saisis masqués (getpass).
    """
    print("=" * 65)
    print(f"  Configuration des secrets ETL → {APP_NAME}")
    print("  Les valeurs sont stockées dans le Credential Manager Windows.")
    print("  Appuyez sur Entrée pour conserver la valeur existante.")
    print("=" * 65)

    saved   = 0
    skipped = 0

    for service, username, description in CREDENTIALS_SCHEMA:
        existing = keyring.get_password(service, username)
        hint     = " [déjà configuré, Entrée pour garder]" if existing else ""

        # Saisie masquée pour les mots de passe, visible pour le reste
        is_password = (username == "password")
        prompt      = f"\n  {description}{hint}\n  → "

        try:
            if is_password:
                value = getpass.getpass(prompt)
            else:
                value = input(prompt).strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\n  Setup interrompu.")
            sys.exit(1)

        if value == "" and existing is not None:
            print(f"  ✔  {service}/{username} → conservé")
            skipped += 1
            continue

        if value == "":
            print(f"  ⚠  Valeur vide ignorée pour {service}/{username}")
            continue

        keyring.set_password(service, username, value)
        print(f"  ✔  {service}/{username} → enregistré")
        saved += 1

    print()
    print("=" * 65)
    print(f"  Setup terminé : {saved} secret(s) enregistré(s), "
          f"{skipped} conservé(s).")
    print("=" * 65)


def cmd_list():
    """Affiche l'état (présent / manquant) de chaque secret, sans révéler les valeurs."""
    print()
    print(f"  État des secrets — {APP_NAME}")
    print(f"  {'SERVICE':<25} {'CLÉ':<12} {'ÉTAT'}")
    print("  " + "-" * 55)

    all_ok = True
    for service, username, _ in CREDENTIALS_SCHEMA:
        value  = keyring.get_password(service, username)
        status = "✔  présent" if value else "✘  MANQUANT"
        if not value:
            all_ok = False
        print(f"  {service:<25} {username:<12} {status}")

    print()
    if all_ok:
        print("  Tous les secrets sont configurés.")
    else:
        print("  Des secrets manquent — lancez : python etl_credentials.py --setup")
    print()


def cmd_delete():
    """Supprime tous les secrets du Credential Manager après confirmation."""
    print()
    confirm = input(
        f"  Supprimer TOUS les secrets '{APP_NAME}' du Credential Manager ? [oui/NON] : "
    ).strip().lower()

    if confirm != "oui":
        print("  Annulé.")
        return

    deleted = 0
    for service, username, _ in CREDENTIALS_SCHEMA:
        try:
            keyring.delete_password(service, username)
            print(f"  ✔  {service}/{username} → supprimé")
            deleted += 1
        except keyring.errors.PasswordDeleteError:
            pass    # Secret déjà absent, on ignore

    print(f"\n  {deleted} secret(s) supprimé(s).")
    print()


# ══════════════════════════════════════════════════════════════════════════════
# POINT D'ENTRÉE CLI
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=f"Gestion des credentials ETL ({APP_NAME}) via Windows Credential Manager."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--setup",  action="store_true", help="Enregistrer / mettre à jour les secrets")
    group.add_argument("--list",   action="store_true", help="Lister l'état des secrets (sans les afficher)")
    group.add_argument("--delete", action="store_true", help="Supprimer tous les secrets")

    args = parser.parse_args()

    if args.setup:
        cmd_setup()
    elif args.list:
        cmd_list()
    elif args.delete:
        cmd_delete()
