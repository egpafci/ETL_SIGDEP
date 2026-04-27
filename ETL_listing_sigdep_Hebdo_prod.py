# etl_pipeline.py
# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE ETL PRINCIPAL  —  VERSION SÉCURISÉE (keyring)
#
# Améliorations apportées :
#   1. Credentials stockés dans Windows Credential Manager (keyring/DPAPI)
#      → plus aucun mot de passe en clair dans les fichiers ou variables
#   2. Requêtes SQL externalisées dans etl_queries.py
#   3. Colonne date_extraction ajoutée uniquement au chargement distant
#   4. Transactions atomiques (DELETE + INSERT dans le même bloc)
#   5. Nettoyage NaN / NaT / Inf → None avant envoi à MySQL
#   6. Fermeture explicite des engines (context manager)
#   7. Période inconnue → exception explicite
#   8. pd.read_sql_query() moderne avec connexion explicite
#   9. location_id toujours présent dans le SELECT
#
# ── PRÉREQUIS ─────────────────────────────────────────────────────────────────
#   python setup_credentials.py --setup   ← à faire UNE SEULE FOIS
# ══════════════════════════════════════════════════════════════════════════════

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from contextlib import contextmanager
import logging
from datetime import datetime, timedelta
import os

# ── Credentials sécurisés (Windows Credential Manager) ───────────────────────
from setup_credentials import get_db_config

# ── Requêtes SQL externalisées ────────────────────────────────────────────────
import requeteslistings



# ══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION GÉNÉRALE  (sans secrets)
# Ces paramètres non sensibles restent en clair dans le script.
# ══════════════════════════════════════════════════════════════════════════════

ENV                = os.getenv("ENV", "development")   # "production" pour les gardes
CHUNKSIZE          = 3000
NB_TASKS_ATTENDUES = 3     # ← passer à 15 quand toutes les requêtes sont prêtes
LOG_DIR            = os.getenv("LOG_DIR", "C:/ETL_logs")


# ══════════════════════════════════════════════════════════════════════════════
# LOGGING
# ══════════════════════════════════════════════════════════════════════════════

os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, f"etlfa_{datetime.now().strftime('%Y%m%d_%H%M')}.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# LISTE DES TÂCHES ETL
# ══════════════════════════════════════════════════════════════════════════════

ETL_TASKS = [
    {
        "name":         "lt02fileactive",
        "periode":      "semaine_derniere",
        "target_table": "fileactivehebdo",
        "query_fn":     requeteslistings.q_fileactivehebdo,
    },
    {
        "name":         "la05patientattendu",
        "periode":      "mois_en_cours",
        "target_table": "patientattendu",
        "query_fn":     requeteslistings.q_patientattenduhebdo,
    },
    {
        "name":         "la8patientattendupharma",
        "periode":      "mois_en_cours",
        "target_table": "patientattendupharma",
        "query_fn":     requeteslistings.q_patientattendupharmahebdo,
    },
    # Ajoutez vos tâches supplémentaires ici :
    # {
    #     "name":         "ma_tache_8",
    #     "periode":      "mois_dernier",
    #     "target_table": "ma_table_8",
    #     "query_fn":     q_ma_requete_8,
    # },
]


# ══════════════════════════════════════════════════════════════════════════════
# CONTEXT MANAGER — Engines (credentials chargés depuis keyring)
# ══════════════════════════════════════════════════════════════════════════════

@contextmanager
def get_engines():
    """
    Lit les credentials depuis le Credential Manager Windows (via keyring),
    crée les trois engines SQLAlchemy et garantit leur fermeture (dispose)
    même en cas d'exception.
    Les mots de passe ne transitent que dans des variables locales en mémoire,
    jamais dans des fichiers ou variables d'environnement.
    """
    # ── Lecture sécurisée des credentials ────────────────────────────────────
    # Lève RuntimeError si le setup n'a pas été effectué.
    try:
        cfg = get_db_config()
    except RuntimeError as e:
        logger.critical(f"Credentials manquants : {e}")
        raise

    engines = {}
    try:
        engines["source"] = create_engine(
            f"mysql+pymysql://{cfg['source']['user']}:{cfg['source']['password']}"
            f"@{cfg['source']['host']}/{cfg['source']['database']}",
            pool_pre_ping=True,
        )
        engines["dest"] = create_engine(
            f"mysql+pymysql://{cfg['dest']['user']}:{cfg['dest']['password']}"
            f"@{cfg['dest']['host']}/{cfg['dest']['database']}",
            pool_pre_ping=True,
        )
        engines["remote"] = create_engine(
            f"mysql+pymysql://{cfg['remote']['user']}:{cfg['remote']['password']}"
            f"@{cfg['remote']['host']}:{cfg['remote']['port']}/{cfg['remote']['database']}",
            pool_pre_ping=True,
        )
        logger.info("Connexions aux bases de données établies.")
        yield engines

    finally:
        # ── Fermeture propre + effacement de la référence cfg ─────────────────
        for engine_name, engine in engines.items():
            try:
                engine.dispose()
                logger.info(f"Engine '{engine_name}' fermé correctement.")
            except Exception:
                logger.warning(f"Impossible de fermer l'engine '{engine_name}'.", exc_info=True)

        # Suppression explicite du dict contenant les mots de passe en mémoire
        cfg.clear()


# ══════════════════════════════════════════════════════════════════════════════
# UTILITAIRES
# ══════════════════════════════════════════════════════════════════════════════

def get_period_dates(period: str) -> tuple[str, str, str]:
    """
    Retourne (debut, fin, periodecode) pour une période nommée.
    Lève ValueError si la période est inconnue.
    """
    today = datetime.now().date()

    if period == "mois_dernier":
        fin   = today.replace(day=1) - timedelta(days=1)
        debut = fin.replace(day=1)
        periodecode = f"{fin.year}-{fin.month:02d}"

    elif period == "semaine_derniere":
        lundi = today - timedelta(days=today.weekday())
        debut = lundi - timedelta(days=7)
        fin   = debut + timedelta(days=6)
        week_num = (fin.day - 1) // 7 + 1
        periodecode = f"{fin.year}{fin.month:02d}S{week_num}"

    elif period == "mois_en_cours":
        debut      = today.replace(day=1)
        next_month = today.replace(day=28) + timedelta(days=4)
        fin        = next_month - timedelta(days=next_month.day)
        periodecode = f"{fin.year}-{fin.month:02d}"

    elif period == "30_derniers_jours":
        debut = today - timedelta(days=30)
        fin   = today
        periodecode = f"{fin.year}-{fin.month:02d}"

    else:
        raise ValueError(
            f"Période inconnue : '{period}'. "
            f"Valeurs acceptées : mois_dernier, semaine_derniere, "
            f"mois_en_cours, 30_derniers_jours."
        )

    return debut.strftime("%Y-%m-%d"), fin.strftime("%Y-%m-%d"), periodecode


def get_site_context(engine) -> dict:
    """
    Récupère les informations de contexte (site, district, région, location_id)
    depuis la base source.
    """
    sql = text("""
        SELECT
            s.description  AS nom_site,
            d.description  AS nom_district,
            r.description  AS nom_region,
            (
                SELECT property_value
                FROM global_property
                WHERE property = 'generateurid.defaultLocation'
            )              AS location_id
        FROM location s
        INNER JOIN location d ON s.parent_location = d.location_id
        INNER JOIN location r ON d.parent_location = r.location_id
        WHERE s.location_id = (
            SELECT property_value
            FROM global_property
            WHERE property = 'generateurid.defaultLocation'
        )
        LIMIT 1
    """)

    try:
        with engine.connect() as conn:
            df = pd.read_sql_query(sql, conn)

        if df.empty:
            logger.warning("Contexte site non trouvé — valeurs par défaut utilisées.")
            return {"nom_site": "N/A", "nom_district": "N/A", "nom_region": "N/A", "location_id": None}

        row = df.iloc[0]
        ctx = {
            "nom_site":     row["nom_site"],
            "nom_district": row["nom_district"],
            "nom_region":   row["nom_region"],
            "location_id":  row["location_id"],
        }
        logger.info(f"Contexte site → {ctx}")
        return ctx

    except Exception:
        logger.error("Erreur récupération contexte site.", exc_info=True)
        return {"nom_site": "N/A", "nom_district": "N/A", "nom_region": "N/A", "location_id": None}


def add_extraction_date(df: pd.DataFrame) -> pd.DataFrame:
    """
    Ajoute la colonne 'date_extraction' (timestamp courant).
    Ajoutée UNIQUEMENT pour le chargement distant.
    """
    df = df.copy()
    df["date_extraction"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return df


def clean_record(record: dict) -> dict:
    """
    Nettoie un enregistrement avant envoi à MySQL :
      - NaN / Inf / -Inf float      → None  (NULL SQL)
      - Timestamp pandas valide     → str ISO 8601
      - NaT pandas                  → None
      - str "nan" / "NaT" résiduels → None
      - toutes les autres valeurs   → inchangées
    """
    cleaned = {}
    for k, v in record.items():
        if v is None:
            cleaned[k] = None
        elif isinstance(v, float) and (v != v or v == float("inf") or v == float("-inf")):
            # v != v est True uniquement pour float('nan')
            cleaned[k] = None
        elif hasattr(v, "isoformat"):
            # Timestamp pandas → string ISO ou None si NaT
            try:
                cleaned[k] = v.isoformat() if not pd.isnull(v) else None
            except Exception:
                cleaned[k] = None
        elif str(v) in ("nan", "NaT"):
            cleaned[k] = None
        else:
            cleaned[k] = v
    return cleaned


def remote_sync(df_with_date: pd.DataFrame, table: str, periodecode: str,
                location_id, remote_engine) -> int:
    """
    Synchronisation distante atomique :
      1. DELETE des lignes du même (periodecode, location_id)
      2. INSERT des nouvelles lignes nettoyées via clean_record()
    Les deux opérations sont dans la MÊME transaction.
    Retourne le nombre de lignes insérées.
    """
    records = [clean_record(r) for r in df_with_date.to_dict(orient="records")]

    columns    = list(df_with_date.columns)
    insert_sql = text(
        f"INSERT INTO {table} ({', '.join(columns)}) "
        f"VALUES ({', '.join(':' + c for c in columns)})"
    )

    with remote_engine.begin() as conn:
        # ── 1. Suppression des données existantes pour cette période/site ──
        result = conn.execute(
            text(f"""
                DELETE FROM {table}
                WHERE periodecode = :periodecode
                  AND location_id = :location_id
            """),
            {"periodecode": periodecode, "location_id": location_id},
        )
        logger.info(f"[DELETE REMOTE] {table} → {result.rowcount} ligne(s) supprimée(s)")

        # ── 2. Insertion par chunks dans la même transaction ───────────────
        inserted = 0
        for i in range(0, len(records), CHUNKSIZE):
            chunk = records[i: i + CHUNKSIZE]
            conn.execute(insert_sql, chunk)
            inserted += len(chunk)

    return inserted


# ══════════════════════════════════════════════════════════════════════════════
# FONCTION PRINCIPALE
# ══════════════════════════════════════════════════════════════════════════════

def run_etl():
    logger.info("=" * 70)
    logger.info("DÉBUT DU PROCESSUS ETL")
    logger.info("=" * 70)

    # ── Garde : script incomplet en production ────────────────────────────────
    if len(ETL_TASKS) < NB_TASKS_ATTENDUES:
        msg = f"Seulement {len(ETL_TASKS)}/{NB_TASKS_ATTENDUES} tâches définies."
        if ENV == "production":
            raise RuntimeError(f"Déploiement bloqué — {msg}")
        logger.warning(msg)

    total_rows = 0
    success    = 0
    errors     = 0

    with get_engines() as engines:
        source_engine = engines["source"]
        dest_engine   = engines["dest"]
        remote_engine = engines["remote"]

        ctx = get_site_context(source_engine)

        for task in ETL_TASKS:
            name     = task["name"]
            table    = task["target_table"]
            periode  = task["periode"]
            query_fn = task["query_fn"]

            try:
                debut, fin, periodecode = get_period_dates(periode)
            except ValueError as e:
                logger.error(f"[CONFIG ERROR] {name} → {e}")
                errors += 1
                continue

            logger.info("-" * 70)
            logger.info(f"[TASK] {name} → {table} | {debut} → {fin} | {periodecode}")

            try:
                # ── EXTRACTION ───────────────────────────────────────────────
                with source_engine.connect() as conn:
                    query_result = query_fn(debut, fin, ctx, periodecode)

                    if isinstance(query_result, tuple):
                        sql, params = query_result
                    else:
                        sql, params = query_result, {}

                    if isinstance(sql, str):
                        sql = text(sql)

                    df = pd.read_sql_query(sql, conn, params=params)

                row_count  = len(df)
                total_rows += row_count
                logger.info(f"[EXTRACTION] {name} → {row_count} ligne(s)")

                # ── NETTOYAGE NaN → None pour le chargement local ─────────────
                df = df.where(df.notna(), other=None)

                # ── CHARGEMENT LOCAL (sans date_extraction) ──────────────────
                df.to_sql(
                    name=table,
                    con=dest_engine,
                    if_exists="replace",
                    index=False,
                    chunksize=CHUNKSIZE,
                    method="multi",
                )
                logger.info(f"[LOCAL LOAD OK] {table} → {row_count} ligne(s)")

                # ── SYNCHRONISATION DISTANTE (avec date_extraction) ──────────
                # clean_record() appliqué dans remote_sync() pour NaN/NaT/Inf
                df_remote   = add_extraction_date(df)
                nb_inserted = remote_sync(
                    df_with_date=df_remote,
                    table=table,
                    periodecode=periodecode,
                    location_id=ctx.get("location_id"),
                    remote_engine=remote_engine,
                )
                logger.info(f"[REMOTE LOAD OK] {table} → {nb_inserted} ligne(s) insérée(s)")

                success += 1

            except SQLAlchemyError:
                logger.error(f"[SQL ERROR] {name}", exc_info=True)
                errors += 1
            except Exception:
                logger.error(f"[ERROR] {name}", exc_info=True)
                errors += 1

    logger.info("=" * 70)
    logger.info("BILAN FINAL")
    logger.info(f"  Tâches réussies  : {success}/{len(ETL_TASKS)}")
    logger.info(f"  Tâches en erreur : {errors}")
    logger.info(f"  Lignes traitées  : {total_rows}")
    logger.info("=" * 70)


# ══════════════════════════════════════════════════════════════════════════════
# LANCEMENT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    start = datetime.now()
    run_etl()
    duration = datetime.now() - start
    logger.info(f"Durée totale d'exécution : {duration}")