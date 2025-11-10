# Guide de Configuration des Dashboards Grafana

## 🎯 Accès à Grafana
- URL: http://localhost:3000
- Username: admin
- Password: admin123

## 📊 Configuration manuelle des dashboards

### 1. Connexion aux datasources

#### Prometheus (devrait être automatique)
- Type: Prometheus
- URL: http://prometheus:9090

#### PostgreSQL (à ajouter manuellement)
- Type: PostgreSQL
- Host: db:5432
- Database: mydatabase
- Username: myuser
- Password: mypassword
- SSL Mode: disable

### 2. Dashboard "Security Logs"

Créer un nouveau dashboard et ajouter ces panels :

#### Panel 1: Total Logs
- Type: Stat
- Query PostgreSQL: 
```sql
SELECT COUNT(*) as count FROM firewall_logs
```

#### Panel 2: Actions Distribution  
- Type: Table
- Query PostgreSQL:
```sql
SELECT action, COUNT(*) as total 
FROM firewall_logs 
GROUP BY action 
ORDER BY total DESC
```

#### Panel 3: Top Services
- Type: Table  
- Query PostgreSQL:
```sql
SELECT service, COUNT(*) as requests 
FROM firewall_logs 
GROUP BY service 
ORDER BY requests DESC 
LIMIT 10
```

#### Panel 4: Denied Traffic
- Type: Table
- Query PostgreSQL:
```sql
SELECT src_ip, dst_ip, service, COUNT(*) as attempts
FROM firewall_logs 
WHERE action IN ('deny', 'block')
GROUP BY src_ip, dst_ip, service
ORDER BY attempts DESC 
LIMIT 20
```

### 3. Dashboard "System Monitoring"

#### Panel 1: PostgreSQL Connections
- Type: Stat
- Query Prometheus: `pg_stat_database_numbackends`

#### Panel 2: CPU Usage
- Type: Time series
- Query Prometheus: `100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)`

#### Panel 3: Memory Usage
- Type: Time series
- Query Prometheus: `(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100`

## 🚨 Vérification des services

Vérifiez que tous les services sont UP :
- Prometheus: http://localhost:9090/targets
- Node Exporter: http://localhost:9100/metrics
- PostgreSQL Exporter: http://localhost:9187/metrics

## 🔧 Données de test

Pour générer des nouvelles données, exécutez :
```bash
docker-compose run --rm etl
```