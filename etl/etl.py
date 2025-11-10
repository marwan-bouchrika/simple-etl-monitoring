import csv
import psycopg2
import logging
import time
import os
import sys
from datetime import datetime
from collections import defaultdict

# Configuration du logging
handlers = [logging.StreamHandler()]  # Console seulement pour Docker

# Si on n'est pas dans Docker, on ajoute le fichier log
if not os.path.exists('/home/etluser'):
    handlers.append(logging.FileHandler('etl_logs.log'))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=handlers
)
logger = logging.getLogger(__name__)

def wait_for_db(host, max_retries=30, delay=1):
    """Attendre que PostgreSQL soit prêt"""
    logger.info(f"Attente de la disponibilité de PostgreSQL sur {host}...")
    
    for attempt in range(max_retries):
        try:
            conn = psycopg2.connect(
                host=host,
                port=5432,
                database="mydatabase",
                user="myuser",
                password="mypassword",
                connect_timeout=5
            )
            conn.close()
            logger.info(f"PostgreSQL est prêt après {attempt + 1} tentative(s)")
            return True
        except psycopg2.OperationalError as e:
            if attempt < max_retries - 1:
                logger.info(f"Tentative {attempt + 1}/{max_retries} - PostgreSQL pas encore prêt, attente {delay}s...")
                time.sleep(delay)
            else:
                logger.error(f"Impossible de se connecter à PostgreSQL après {max_retries} tentatives")
                return False
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la connexion: {e}")
            return False
    
    return False

class ETLMonitor:
    def __init__(self):
        self.start_time = time.time()
        self.records_processed = 0
        self.records_inserted = 0
        self.records_skipped = 0
        self.errors_count = 0
        self.error_details = []
        self.action_stats = defaultdict(int)
        self.service_stats = defaultdict(int)
        
    def log_record(self, action, service, inserted=True):
        self.records_processed += 1
        if inserted:
            self.records_inserted += 1
        else:
            self.records_skipped += 1
        self.action_stats[action] += 1
        self.service_stats[service] += 1
        
        # Log de progression toutes les 1000 records
        if self.records_processed % 1000 == 0:
            logger.info(f"Traité {self.records_processed} records - "
                       f"Insérés: {self.records_inserted}, "
                       f"Ignorés: {self.records_skipped}")
    
    def log_error(self, error, record_data=None):
        self.errors_count += 1
        error_info = {
            'timestamp': datetime.now().isoformat(),
            'error': str(error),
            'record': record_data
        }
        self.error_details.append(error_info)
        logger.error(f"Erreur #{self.errors_count}: {error}")
        if record_data:
            logger.error(f"Données du record: {record_data}")
    
    def get_summary(self):
        execution_time = time.time() - self.start_time
        return {
            'execution_time': round(execution_time, 2),
            'records_processed': self.records_processed,
            'records_inserted': self.records_inserted,
            'records_skipped': self.records_skipped,
            'errors_count': self.errors_count,
            'records_per_second': round(self.records_processed / execution_time, 2) if execution_time > 0 else 0,
            'success_rate': round((self.records_inserted / self.records_processed) * 100, 2) if self.records_processed > 0 else 0,
            'top_actions': dict(sorted(self.action_stats.items(), key=lambda x: x[1], reverse=True)[:5]),
            'top_services': dict(sorted(self.service_stats.items(), key=lambda x: x[1], reverse=True)[:10])
        }

# Initialisation du monitoring
monitor = ETLMonitor()
logger.info("Démarrage du processus ETL")

# Connexion à la DB PostgreSQL
# Initialisation du monitoring
monitor = ETLMonitor()
logger.info("Démarrage du processus ETL")

try:
    # Connexion à la DB PostgreSQL
    logger.info("Connexion à la base de données PostgreSQL...")
    
    # Détection de l'environnement (Docker vs local)
    # Si on est dans Docker, utiliser "db", sinon "localhost"
    db_host = "db" if os.path.exists("/.dockerenv") else "localhost"
    logger.info(f"Connexion vers l'hôte: {db_host}")
    
    # Attendre que PostgreSQL soit prêt
    if not wait_for_db(db_host):
        logger.critical("Impossible de se connecter à PostgreSQL - Arrêt du processus")
        sys.exit(1)
    
    conn = psycopg2.connect(
        host=db_host,
        port=5432,
        database="mydatabase",
        user="myuser",
        password="mypassword"
    )
    logger.info("Connexion à la base de données réussie")
    cur = conn.cursor()

    # Création de la table si elle n'existe pas
    logger.info("Création/vérification de la table firewall_logs...")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS firewall_logs (
        timestamp TIMESTAMP,
        src_ip TEXT,
        dst_ip TEXT,
        action TEXT,
        service TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (timestamp, src_ip, dst_ip, service)
    )
    """)
    conn.commit()
    logger.info("Table firewall_logs prête")

    # Vérification de l'existence du fichier CSV
    if os.path.exists('/home/etluser/data'):
        csv_file = '/home/etluser/data/logs.csv'
    else:
        csv_file = 'logs.csv'
        
    if not os.path.exists(csv_file):
        raise FileNotFoundError(f"Le fichier {csv_file} n'existe pas")
    
    logger.info(f"Début du traitement du fichier {csv_file}")
    
    # Lecture du CSV et insertion avec déduplication
    with open(csv_file, newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        batch_size = 1000
        batch_records = []
        
        for row in reader:
            try:
                # Validation des données
                if not all([row.get('timestamp'), row.get('src_ip'), 
                           row.get('dst_ip'), row.get('action'), row.get('service')]):
                    monitor.log_error("Données manquantes dans le record", row)
                    monitor.log_record(row.get('action', 'unknown'), 
                                     row.get('service', 'unknown'), inserted=False)
                    continue
                
                # Préparation du record pour insertion
                record = (row['timestamp'], row['src_ip'], row['dst_ip'], 
                         row['action'], row['service'])
                batch_records.append(record)
                
                # Insertion par batch pour améliorer les performances
                if len(batch_records) >= batch_size:
                    try:
                        cur.executemany("""
                            INSERT INTO firewall_logs (timestamp, src_ip, dst_ip, action, service)
                            VALUES (%s, %s, %s, %s, %s)
                            ON CONFLICT (timestamp, src_ip, dst_ip, service) DO NOTHING
                        """, batch_records)
                        conn.commit()
                        
                        # Log des statistiques pour ce batch
                        for _, _, _, action, service in batch_records:
                            monitor.log_record(action, service, inserted=True)
                        
                        batch_records.clear()
                        
                    except Exception as e:
                        conn.rollback()
                        monitor.log_error(f"Erreur insertion batch: {e}")
                        # Traitement individuel en cas d'erreur de batch
                        for record in batch_records:
                            try:
                                cur.execute("""
                                    INSERT INTO firewall_logs (timestamp, src_ip, dst_ip, action, service)
                                    VALUES (%s, %s, %s, %s, %s)
                                    ON CONFLICT (timestamp, src_ip, dst_ip, service) DO NOTHING
                                """, record)
                                conn.commit()
                                monitor.log_record(record[3], record[4], inserted=True)
                            except Exception as individual_error:
                                monitor.log_error(f"Erreur insertion individuelle: {individual_error}", record)
                                monitor.log_record(record[3], record[4], inserted=False)
                        batch_records.clear()
                        
            except Exception as e:
                monitor.log_error(f"Erreur traitement record: {e}", row)
                monitor.log_record(row.get('action', 'unknown'), 
                                 row.get('service', 'unknown'), inserted=False)
        
        # Traitement du dernier batch
        if batch_records:
            try:
                cur.executemany("""
                    INSERT INTO firewall_logs (timestamp, src_ip, dst_ip, action, service)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (timestamp, src_ip, dst_ip, service) DO NOTHING
                """, batch_records)
                conn.commit()
                
                for _, _, _, action, service in batch_records:
                    monitor.log_record(action, service, inserted=True)
                    
            except Exception as e:
                conn.rollback()
                monitor.log_error(f"Erreur insertion dernier batch: {e}")
                for record in batch_records:
                    try:
                        cur.execute("""
                            INSERT INTO firewall_logs (timestamp, src_ip, dst_ip, action, service)
                            VALUES (%s, %s, %s, %s, %s)
                            ON CONFLICT (timestamp, src_ip, dst_ip, service) DO NOTHING
                        """, record)
                        conn.commit()
                        monitor.log_record(record[3], record[4], inserted=True)
                    except Exception as individual_error:
                        monitor.log_error(f"Erreur insertion finale: {individual_error}", record)
                        monitor.log_record(record[3], record[4], inserted=False)

    # Statistiques finales de la base de données
    cur.execute("SELECT COUNT(*) FROM firewall_logs")
    total_db_records = cur.fetchone()[0]
    logger.info(f"Total des enregistrements en base: {total_db_records}")

except psycopg2.Error as db_error:
    monitor.log_error(f"Erreur de base de données: {db_error}")
    logger.critical(f"Erreur critique de base de données: {db_error}")
    
except FileNotFoundError as file_error:
    monitor.log_error(f"Fichier non trouvé: {file_error}")
    logger.critical(f"Fichier non trouvé: {file_error}")
    
except Exception as e:
    monitor.log_error(f"Erreur inattendue: {e}")
    logger.critical(f"Erreur critique inattendue: {e}")
    
finally:
    # Fermeture des connexions
    try:
        if 'cur' in locals():
            cur.close()
        if 'conn' in locals():
            conn.close()
        logger.info("Connexions fermées")
    except:
        pass
    
    # Rapport final de monitoring
    summary = monitor.get_summary()
    
    logger.info("="*60)
    logger.info("RAPPORT FINAL ETL")
    logger.info("="*60)
    logger.info(f"Temps d'exécution: {summary['execution_time']} secondes")
    logger.info(f"Records traités: {summary['records_processed']}")
    logger.info(f"Records insérés: {summary['records_inserted']}")
    logger.info(f"Records ignorés: {summary['records_skipped']}")
    logger.info(f"Erreurs: {summary['errors_count']}")
    logger.info(f"Vitesse de traitement: {summary['records_per_second']} records/sec")
    logger.info(f"Taux de succès: {summary['success_rate']}%")
    
    logger.info("\nTop 5 Actions:")
    for action, count in summary['top_actions'].items():
        logger.info(f"  {action}: {count}")
    
    logger.info("\nTop 10 Services:")
    for service, count in summary['top_services'].items():
        logger.info(f"  {service}: {count}")
    
    if monitor.error_details:
        if os.path.exists('/home/etluser'):
            logger.warning(f"\nDétails des {len(monitor.error_details)} erreurs affichées ci-dessus (pas de fichier log en mode Docker)")
        else:
            logger.warning(f"\nDétails des {len(monitor.error_details)} erreurs enregistrées dans etl_logs.log")
    
    logger.info("="*60)
    
    if monitor.errors_count == 0:
        logger.info("ETL terminé avec succès sans erreur !")
    elif summary['success_rate'] > 95:
        logger.warning(f"ETL terminé avec quelques erreurs (taux de succès: {summary['success_rate']}%)")
    else:
        logger.error(f"ETL terminé avec de nombreuses erreurs (taux de succès: {summary['success_rate']}%)")

print("ETL terminé - Consultez les logs pour plus de détails")
