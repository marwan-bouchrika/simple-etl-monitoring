# 🎯 Configuration Manuelle de Grafana pour Monitoring des Logs de Sécurité

## ✅ Services disponibles

Vérifiez que tous les services sont UP :

```bash
docker-compose ps
```

- **Grafana** : http://localhost:3000 (admin / admin123)
- **Prometheus** : http://localhost:9090
- **PostgreSQL** : localhost:5432 (myuser / mypassword / mydatabase)
- **Node Exporter** : http://localhost:9100/metrics
- **PostgreSQL Exporter** : http://localhost:9187/metrics

## 📊 Configuration des Datasources dans Grafana

### 1. Accédez à Grafana
- URL: http://localhost:3000
- Login: `admin`
- Password: `admin123`

### 2. Ajoutez les Datasources

#### Datasource Prometheus
- Allez dans **Configuration > Data Sources > Add data source**
- Choisissez **Prometheus**
- URL: `http://prometheus:9090`
- Cliquez **Save & Test**

#### Datasource PostgreSQL
- Ajoutez une nouvelle source de données **PostgreSQL**
- Host: `db:5432`
- Database: `mydatabase`
- User: `myuser`
- Password: `mypassword`
- SSL Mode: `disable`
- Cliquez **Save & Test**

## 📈 Dashboards recommandés

### Dashboard 1: "Security Logs Overview"

Créez un nouveau dashboard avec ces panels :

#### Panel "Total Logs"
- Type: **Stat**
- Datasource: **PostgreSQL**
- Query:
```sql
SELECT COUNT(*) as "Total Logs" FROM firewall_logs
```

#### Panel "Actions Distribution"
- Type: **Pie Chart**
- Datasource: **PostgreSQL**
- Query:
```sql
SELECT 
  action as "Action", 
  COUNT(*) as "Count" 
FROM firewall_logs 
GROUP BY action
```

#### Panel "Top 10 Services"
- Type: **Bar Chart**
- Datasource: **PostgreSQL**
- Query:
```sql
SELECT 
  service as "Service", 
  COUNT(*) as "Requests" 
FROM firewall_logs 
GROUP BY service 
ORDER BY COUNT(*) DESC 
LIMIT 10
```

#### Panel "Blocked Traffic"
- Type: **Table**
- Datasource: **PostgreSQL**
- Query:
```sql
SELECT 
  src_ip as "Source IP",
  dst_ip as "Destination IP", 
  service as "Service",
  COUNT(*) as "Attempts"
FROM firewall_logs 
WHERE action IN ('deny', 'block')
GROUP BY src_ip, dst_ip, service
ORDER BY COUNT(*) DESC 
LIMIT 20
```

### Dashboard 2: "System Monitoring"

#### Panel "PostgreSQL Connections"
- Type: **Stat**
- Datasource: **Prometheus**
- Query: `pg_stat_database_numbackends`

#### Panel "CPU Usage"
- Type: **Time Series**
- Datasource: **Prometheus**
- Query: `100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)`

#### Panel "Memory Usage"
- Type: **Time Series**
- Datasource: **Prometheus**
- Query: `(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100`

## 🔄 Générer de nouvelles données

Pour alimenter vos dashboards, exécutez l'ETL :

```bash
docker-compose run --rm etl
```

## 🎛️ Métriques Prometheus disponibles

- `pg_stat_database_numbackends` : Connexions PostgreSQL actives
- `node_cpu_seconds_total` : Utilisation CPU
- `node_memory_MemAvailable_bytes` : Mémoire disponible
- `node_memory_MemTotal_bytes` : Mémoire totale
- `pg_stat_database_xact_commit` : Transactions committées
- `pg_database_size_bytes` : Taille de la base de données

## ✅ Votre infrastructure est prête !

Vous avez maintenant :
- ✅ Un pipeline ETL avec 10,000 logs sécurisés
- ✅ PostgreSQL pour le stockage
- ✅ Prometheus pour le monitoring système
- ✅ Grafana pour la visualisation
- ✅ Alerting configuré dans Prometheus

🚀 **Happy Monitoring !**