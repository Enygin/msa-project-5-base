# Инициализировать БД
docker compose up airflow-init

# Запустить все сервисы
docker compose up -d

# Открыть Airflow UI
# http://localhost:8080  (airflow / airflow)

# Включить DAG batch_poc_dag и запустить вручную (Trigger DAG)

# Для проверки retry: временно переименовать dags/data.csv → data.csv.bak
#    и запустить DAG снова

# Проверить почту: http://localhost:8025 (MailHog)