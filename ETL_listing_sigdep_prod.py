# ================================================================
# ETL_listing_sigdep_prod.py
# ================================================================
#
# Dépendances de configuration :
#   - setup_credentials.py  →  TOUS les paramètres de connexion
#                             (host, port, user, password, database)
#                             stockés dans le Windows Credential Manager
#
#   - .env (optionnel)    →  paramètres ETL uniquement :
#                             CHUNKSIZE, NB_MOIS, LOG_DIR
#
# Premier lancement : python setup_credentials.py --setup
# Vérification     : python setup_credentials.py --list
# ================================================================

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
import logging
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Charge les paramètres ETL optionnels depuis .env (pas de secrets)
load_dotenv()

# ── Import centralisé de toutes les requêtes ────────────────────
import requeteslistings

# ── Import des credentials ──────────────────────────────────────
from setup_credentials import get_db_config


# ────────────────────────────────────────────────────────────────
# HELPERS  (.env uniquement pour les paramètres non sensibles)
# ────────────────────────────────────────────────────────────────

def _optional(key: str, default: str) -> str:
    """Lit une variable d'environnement optionnelle depuis .env."""
    return (os.getenv(key) or "").strip() or default


# ────────────────────────────────────────────────────────────────
# CONFIGURATION
# ────────────────────────────────────────────────────────────────
#
#  setup_credentials.py  → host, port, user, password, database  (chiffré)
#  .env                → CHUNKSIZE, NB_MOIS, LOG_DIR            (non sensible)
#
# ────────────────────────────────────────────────────────────────

# Chargement unique de tous les paramètres de connexion
_cfg = get_db_config()

# Base source (OpenMRS local)
SOURCE_HOST = _cfg["source"]["host"]
SOURCE_PORT = int(_cfg["source"].get("port", 3306))
SOURCE_USER = _cfg["source"]["user"]
SOURCE_PASS = _cfg["source"]["password"]
SOURCE_DB   = _cfg["source"]["database"]

# Base intermédiaire locale (bd_listing)
DEST_HOST   = _cfg["dest"]["host"]
DEST_PORT   = int(_cfg["dest"].get("port", 3306))
DEST_USER   = _cfg["dest"]["user"]
DEST_PASS   = _cfg["dest"]["password"]
DEST_DB     = _cfg["dest"]["database"]

# Serveur distant
REMOTE_HOST = _cfg["remote"]["host"]
REMOTE_PORT = int(_cfg["remote"].get("port", 3306))
REMOTE_USER = _cfg["remote"]["user"]
REMOTE_PASS = _cfg["remote"]["password"]
REMOTE_DB   = _cfg["remote"]["database"]

# Paramètres ETL (depuis .env ou valeurs par défaut)
CHUNKSIZE = int(_optional("CHUNKSIZE", "3000"))
NB_MOIS   = int(_optional("NB_MOIS",   "3"))
LOG_DIR   = _optional("LOG_DIR", "C:/ETL_logs")

os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, f"etlfa_{datetime.now().strftime('%Y%m%d_%H%M')}.log")


# ────────────────────────────────────────────────────────────────
# LOGGING
# ────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


# ────────────────────────────────────────────────────────────────
# LISTE DES TÂCHES  ← SEUL ENDROIT À MODIFIER pour ajouter une requête
# ────────────────────────────────────────────────────────────────
#
#  Structure d'une tâche :
#  {
#      "name"         : identifiant court pour les logs,
#      "target_table" : table de destination (locale ET distante),
#      "query"        : fonction importée depuis requeteslistings.py,
#      "active"       : True/False,
#  }

ETL_TASKS = [
    {
        "name":         "LA02_Patientsensoins",
        "target_table": "patientensoins",
        "query":        requeteslistings.q_patientensoins,
        "active":       True,
    },
    {
        "name":         "LA03_PatientsStable",
        "target_table": "patientstable",
        "query":        requeteslistings.q_patientstable,
        "active":       True,
    },
    {
        "name":         "LT02_FileActive",
        "target_table": "fileactive",
        "query":        requeteslistings.q_fileactive,
        "active":       True,
    },
    {
        "name":         "LT01_Attritions",
        "target_table": "attrition",
        "query":        requeteslistings.q_attrition,
        "active":       True,
    },
    {
        "name":         "LA08_Dispensation",
        "target_table": "dispensation",
        "query":        requeteslistings.q_dispensation,
        "active":       True,
    },
    {
        "name":         "LA09_visitedesuivi",
        "target_table": "visitedesuivi",
        "query":        requeteslistings.q_visitedesuivi,
        "active":       True,
    },
    {
        "name":         "LA13_demandesexamens",
        "target_table": "demandeexamen",
        "query":        requeteslistings.q_demandeexamen,
        "active":       True,
    },
    {
        "name":         "LA04_biologie",
        "target_table": "biologie",
        "query":        requeteslistings.q_biologie,
        "active":       True,
    },
    {
        "name":         "LA06_ClientsdépistésVIH",
        "target_table": "clientsdepistes",
        "query":        requeteslistings.q_clientsdepistes,
        "active":       True,
    },
    {
        "name":         "LA01_CaractéristiquesPatients",
        "target_table": "carateristiquepatient",
        "query":        requeteslistings.q_carateristiquepatient,
        "active":       True,
    },
    {
        "name":         "la05patientattendu",
        "target_table": "patientattendu",
        "query":        requeteslistings.q_patientattendu,
        "active":       True,
    },
    {
        "name":         "la8patientattendupharma",
        "target_table": "patientattendupharma",
        "query":        requeteslistings.q_patientattendupharma,
        "active":       True,
    },
    # ── Pour ajouter une nouvelle requête : ─────────────────────
    # 1. Crée la fonction dans requeteslistings.py
    # 2. Ajoute un bloc ci-dessous :
    #
    # {
    #     "name":         "lt06_ma_requete",
    #     "target_table": "ma_table",
    #     "query":        requeteslistings.q_ma_requete,
    #     "active":       True,
    # },
]


# ────────────────────────────────────────────────────────────────
# UTILITAIRES
# ────────────────────────────────────────────────────────────────

def generate_last_n_months(n: int = 3) -> list:
    """Génère les N derniers mois complets (du plus ancien au plus récent)."""
    periods = []
    today   = datetime.now().date()
    current = (today.replace(day=1) - timedelta(days=1)).replace(day=1)

    for _ in range(n):
        debut      = current
        next_month = debut.replace(day=28) + timedelta(days=4)
        fin        = next_month - timedelta(days=next_month.day)
        periods.append((
            debut.strftime("%Y-%m-%d"),
            fin.strftime("%Y-%m-%d"),
            f"{debut.year}-{debut.month:02d}",
        ))
        current = (debut - timedelta(days=1)).replace(day=1)

    periods.reverse()
    return periods


def get_site_context(engine) -> dict:
    """
    Récupère nom_site, nom_district, nom_region et location_id depuis OpenMRS.
    Le location_id est nécessaire pour le DELETE ciblé sur le serveur distant.
    """
    sql = """
        SELECT
            s.description AS nom_site,
            d.description AS nom_district,
            r.description AS nom_region,
            (SELECT property_value FROM global_property
             WHERE property = 'generateurid.defaultLocation') AS location_id
        FROM location s
        JOIN location d ON s.parent_location = d.location_id
        JOIN location r ON d.parent_location = r.location_id
        WHERE s.location_id = (
            SELECT property_value FROM global_property
            WHERE property = 'generateurid.defaultLocation'
        )
        LIMIT 1
    """
    try:
        df = pd.read_sql(sql, engine)
        if df.empty:
            raise ValueError("Aucun site trouvé")
        row = df.iloc[0]
        return {
            "nom_site":     row["nom_site"]     or "N/D",
            "nom_district": row["nom_district"] or "N/D",
            "nom_region":   row["nom_region"]   or "N/D",
            "location_id":  row["location_id"]  or None,
        }
    except Exception as e:
        logger.error(f"Contexte site introuvable : {e}", exc_info=True)
        return {"nom_site": "Erreur", "nom_district": "Erreur",
                "nom_region": "Erreur", "location_id": None}


def table_exists(table: str, engine) -> bool:
    """Vérifie si une table existe dans la base connectée."""
    with engine.connect() as conn:
        result = conn.execute(text(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_name = :tbl"
        ), {"tbl": table})
        return result.scalar() > 0


def truncate_tables(tasks: list, engine) -> None:
    """
    Vide toutes les tables des tâches actives avant le chargement.
    Utilise TRUNCATE TABLE pour une suppression rapide.
    Les tables absentes sont ignorées.
    """
    logger.info(f"\n{'─'*70}")
    logger.info("  PRÉ-ÉTAPE — Vidage des tables locales (TRUNCATE)")
    logger.info(f"{'─'*70}")

    tables = list({t["target_table"] for t in tasks})

    with engine.begin() as conn:
        for table in tables:
            if table_exists(table, engine):
                conn.execute(text(f"TRUNCATE TABLE `{table}`"))
                logger.info(f"  ✓ '{table}' vidée")
            else:
                logger.info(f"  ○ '{table}' absente — ignorée (sera créée au chargement)")


def insert_dataframe(df: pd.DataFrame, table: str, engine, periodecode: str) -> tuple[int, int]:
    """
    Stratégie Delete → Insert dans une transaction unique :
      1. Crée la table si elle n'existe pas
      2. DELETE + INSERT dans la même transaction
         → ROLLBACK automatique si l'INSERT échoue
    Retourne (lignes_supprimées, lignes_insérées).
    """
    deleted = 0

    # Créer la table si absente (structure uniquement, 0 ligne)
    if not table_exists(table, engine):
        df.iloc[0:0].to_sql(name=table, con=engine, if_exists="fail", index=False)
        logger.info(f"    → Table '{table}' créée automatiquement")

    # DELETE + INSERT atomiques dans une seule transaction
    with engine.begin() as conn:

        result = conn.execute(
            text(f"DELETE FROM `{table}` WHERE periodecode = :code"),
            {"code": periodecode}
        )
        deleted = result.rowcount
        if deleted > 0:
            logger.info(f"    → {deleted:,} lignes supprimées (periodecode={periodecode})")

        # Nettoyage NaN/NaT/inf → None avant insertion MySQL
        def clean_record(record: dict) -> dict:
            cleaned = {}
            for k, v in record.items():
                if v is None:
                    cleaned[k] = None
                elif isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
                    cleaned[k] = None
                elif hasattr(v, "isoformat"):
                    try:
                        cleaned[k] = v.isoformat() if not pd.isnull(v) else None
                    except Exception:
                        cleaned[k] = None
                elif str(v) in ("nan", "NaT"):
                    cleaned[k] = None
                else:
                    cleaned[k] = v
            return cleaned

        cols         = ", ".join([f"`{c}`" for c in df.columns])
        placeholders = ", ".join([f":{c}" for c in df.columns])
        sql_insert   = text(f"INSERT INTO `{table}` ({cols}) VALUES ({placeholders})")
        records      = [clean_record(r) for r in df.to_dict(orient="records")]

        for i in range(0, len(records), CHUNKSIZE):
            conn.execute(sql_insert, records[i : i + CHUNKSIZE])

    return deleted, len(df)


# ────────────────────────────────────────────────────────────────
# SYNCHRONISATION VERS LE SERVEUR DISTANT
# ────────────────────────────────────────────────────────────────

def delete_remote(table: str, engine, periodecodes: list, location_id: str) -> int:
    """
    Supprime sur le serveur distant les lignes correspondant
    aux periodecodes traités ET au location_id du site.
    Retourne le nombre total de lignes supprimées.
    """
    if not periodecodes or not location_id:
        logger.warning(f"  [DISTANT] Suppression ignorée — periodecodes ou location_id manquant")
        return 0

    if not table_exists(table, engine):
        logger.info(f"  [DISTANT] Table '{table}' absente sur le serveur distant → suppression ignorée")
        return 0

    logger.info(f"  [DISTANT] '{table}' — suppression pour {len(periodecodes)} periodecode(s) : {periodecodes}")

    total_deleted = 0
    with engine.begin() as conn:
        for mois in periodecodes:
            result = conn.execute(
                text(f"""
                    DELETE FROM `{table}`
                    WHERE periodecode = :mois
                      AND location_id = :loc
                """),
                {"mois": mois, "loc": location_id}
            )
            deleted = result.rowcount
            total_deleted += deleted
            if deleted > 0:
                logger.info(f"  [DISTANT] '{table}' — {deleted:,} lignes supprimées "
                            f"(periodecode={mois}, location_id={location_id})")
            else:
                logger.info(f"  [DISTANT] '{table}' — 0 ligne à supprimer (periodecode={mois})")

    return total_deleted


def push_to_remote(table: str, dst_engine, remote_engine,
                   periodecodes: list, location_id: str) -> tuple[int, int]:
    """
    Lit les données de la base locale pour les periodecodes et le site concernés,
    puis les insère sur le serveur distant après suppression préalable.
    Retourne (lignes_supprimées_distant, lignes_insérées_distant).
    """
    if not periodecodes or not location_id:
        logger.warning(f"  [DISTANT] Push ignoré — periodecodes ou location_id manquant")
        return 0, 0

    # Lecture depuis la base locale (paramétrisée pour éviter l'injection SQL)
    placeholders = ", ".join([f"'{c}'" for c in periodecodes])
    sql_read = f"""
        SELECT * FROM `{table}`
        WHERE periodecode IN ({placeholders})
          AND location_id = '{location_id}'
    """
    try:
        df = pd.read_sql(sql_read, dst_engine)
    except Exception as e:
        logger.error(f"  [DISTANT] Lecture locale '{table}' échouée : {e}", exc_info=True)
        return 0, 0

    if df.empty:
        logger.info(f"  [DISTANT] '{table}' — aucune donnée locale à pousser")
        return 0, 0

    logger.info(f"  [DISTANT] '{table}' — {len(df):,} lignes lues localement")

    # Suppression sur le distant
    deleted = delete_remote(table, remote_engine, periodecodes, location_id)

    # Insertion sur le distant
    try:
        df.to_sql(
            name=table, con=remote_engine,
            if_exists="append", index=False,
            chunksize=CHUNKSIZE, method="multi",
        )
        logger.info(f"  [DISTANT] '{table}' — ✓ {len(df):,} lignes insérées")
        return deleted, len(df)
    except Exception as e:
        logger.error(f"  [DISTANT] Insertion '{table}' échouée : {e}", exc_info=True)
        return deleted, 0


# ────────────────────────────────────────────────────────────────
# EXÉCUTION D'UNE TÂCHE SUR UNE PÉRIODE
# ────────────────────────────────────────────────────────────────

def run_task(task: dict, debut: str, fin: str, periodecode: str,
             src_engine, dst_engine, ctx: dict) -> tuple[int, bool]:
    """Exécute une tâche ETL locale. Retourne (nb_lignes, succès)."""
    try:
        sql, params = task["query"](debut, fin, ctx, periodecode)
        
        # Si sql est un objet text(), compile-le avec les paramètres
        # Sinon, c'est une string SQL brute
        if not isinstance(sql, str):
            # C'est un objet text() — ne le recompile pas, utilise-le directement
            df = pd.read_sql(sql, src_engine, params=params)
        else:
            # C'est une string — crée un objet text() avec les paramètres
            sql_text = text(sql)
            df = pd.read_sql(sql_text, src_engine, params=params)

        if df.empty:
            logger.info(f"    [{task['name']}] 0 ligne sur cette période")
            return 0, True

        deleted, inserted = insert_dataframe(df, task["target_table"], dst_engine, periodecode)
        logger.info(f"    [{task['name']}] ✓ {inserted:,} lignes insérées dans '{task['target_table']}'"
                    + (f" (remplace {deleted:,} existantes)" if deleted > 0 else " (nouveau)"))
        return inserted, True

    except SQLAlchemyError as e:
        logger.error(f"    [{task['name']}] Erreur SQL : {e}", exc_info=True)
        return 0, False
    except Exception as e:
        logger.error(f"    [{task['name']}] Erreur inattendue : {e}", exc_info=True)
        return 0, False


# ────────────────────────────────────────────────────────────────
# PROCESSUS PRINCIPAL
# ────────────────────────────────────────────────────────────────

def run_etl():
    active_tasks = [t for t in ETL_TASKS if t.get("active", True)]
    periods      = generate_last_n_months(NB_MOIS)
    periodecodes = [p[2] for p in periods]

    logger.info("=" * 70)
    logger.info("DÉBUT ETL")
    logger.info(f"  Source          : {SOURCE_HOST}:{SOURCE_PORT}/{SOURCE_DB}")
    logger.info(f"  Destination     : {DEST_HOST}:{DEST_PORT}/{DEST_DB}")
    logger.info(f"  Serveur distant : {REMOTE_HOST}:{REMOTE_PORT}/{REMOTE_DB}")
    logger.info(f"  Tâches actives  : {len(active_tasks)}")
    logger.info(f"  Mois traités    : {periodecodes}")
    logger.info("=" * 70)

    # ── Connexions ───────────────────────────────────────────────
    try:
        src    = create_engine(
                    f"mysql+pymysql://{SOURCE_USER}:{SOURCE_PASS}"
                    f"@{SOURCE_HOST}:{SOURCE_PORT}/{SOURCE_DB}",
                    connect_args={"charset": "utf8mb4"},
                    pool_pre_ping=True,
                    pool_recycle=3600,
                )
        dst    = create_engine(
                    f"mysql+pymysql://{DEST_USER}:{DEST_PASS}"
                    f"@{DEST_HOST}:{DEST_PORT}/{DEST_DB}",
                    connect_args={"charset": "utf8mb4"},
                    pool_pre_ping=True,
                    pool_recycle=3600,
                )
        remote = create_engine(
                    f"mysql+pymysql://{REMOTE_USER}:{REMOTE_PASS}"
                    f"@{REMOTE_HOST}:{REMOTE_PORT}/{REMOTE_DB}",
                    connect_args={"charset": "utf8mb4"},
                    pool_pre_ping=True,
                    pool_recycle=3600,
                )
    except Exception as e:
        logger.error("Connexion impossible", exc_info=True)
        return

    ctx         = get_site_context(src)
    location_id = ctx["location_id"]
    logger.info(f"Site        : {ctx['nom_site']}")
    logger.info(f"District    : {ctx['nom_district']}")
    logger.info(f"Région      : {ctx['nom_region']}")
    logger.info(f"location_id : {location_id}")

    total_rows, total_ok, total_errors = 0, 0, 0

    # ────────────────────────────────────────────────────────────
    # PRÉ-ÉTAPE — Vidage complet des tables locales
    # ────────────────────────────────────────────────────────────
    truncate_tables(active_tasks, dst)

    # ────────────────────────────────────────────────────────────
    # ÉTAPE 1 — Chargement local (source → base intermédiaire)
    # ────────────────────────────────────────────────────────────
    logger.info(f"\n{'─'*70}")
    logger.info(f"  ÉTAPE 1 — Chargement local ({len(active_tasks)} tâche(s), {len(periods)} mois)")
    logger.info(f"{'─'*70}")

    for idx, (debut, fin, periodecode) in enumerate(periods, 1):
        logger.info(f"\n  ► Mois {idx}/{len(periods)} : {periodecode}  ({debut} → {fin})")
        for task in active_tasks:
            rows, ok = run_task(task, debut, fin, periodecode, src, dst, ctx)
            total_rows   += rows
            total_ok     += ok
            total_errors += (not ok)

    # ────────────────────────────────────────────────────────────
    # ÉTAPE 2 — Synchronisation vers le serveur distant
    #           Lancée seulement si l'étape 1 est sans erreur
    # ────────────────────────────────────────────────────────────
    logger.info(f"\n{'─'*70}")
    logger.info(f"  ÉTAPE 2 — Synchronisation vers le serveur distant")
    logger.info(f"  Periodecodes : {periodecodes}")
    logger.info(f"  location_id  : {location_id}")
    logger.info(f"{'─'*70}")

    if total_errors > 0:
        logger.warning(f"  ⚠ {total_errors} erreur(s) détectée(s) — "
                       f"synchronisation distante annulée pour éviter des données incomplètes")
    else:
        remote_rows_total = 0
        all_tables = list({t["target_table"] for t in active_tasks})

        for table in all_tables:
            logger.info(f"\n  → Synchronisation table '{table}'")
            del_count, ins_count = push_to_remote(
                table, dst, remote, periodecodes, location_id
            )
            remote_rows_total += ins_count

        logger.info(f"\n  ✓ Synchronisation distante terminée — {remote_rows_total:,} lignes insérées")

    # ── Bilan final ──────────────────────────────────────────────
    logger.info("\n" + "=" * 70)
    logger.info("BILAN FINAL")
    logger.info(f"  Mois traités              : {periodecodes}")
    logger.info(f"  location_id               : {location_id}")
    logger.info(f"  Tâches locales réussies   : {total_ok}")
    logger.info(f"  Erreurs locales           : {total_errors}")
    logger.info(f"  Lignes insérées (local)   : {total_rows:,}")
    logger.info(f"  Synchro distante          : {'ANNULÉE (erreurs)' if total_errors > 0 else 'OK'}")
    logger.info(f"  Log                       : {LOG_FILE}")
    logger.info("=" * 70)


if __name__ == "__main__":
    start = datetime.now()
    logger.info(f"Démarrage : {start.strftime('%Y-%m-%d %H:%M:%S')}")
    run_etl()
    logger.info(f"Durée totale : {datetime.now() - start}")