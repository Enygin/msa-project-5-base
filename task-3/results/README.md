# Task3. Реализация Distributed Scheduling с k8s CronJob

## Задача
Ежедневно в 20:00 выгружать данные (таблица `shipments`) из PostgreSQL в CSV
для аналитического хранилища. Стек — Kubernetes, выбран k8s CronJob.

## Состав
- `export.py` — экспорт одной таблицы в CSV.
- `Dockerfile`, `requirements.txt` — сборка образа.
- `k8s/secret.yaml`, `k8s/configmap.yaml` — конфигурация подключения к БД.
- `k8s/postgres.yaml` — тестовая БД для POC в Minikube.
- `k8s/cronjob.yaml` — CronJob с расписанием `0 20 * * *`.

## Запуск в Minikube

```bash
# 1. Запустить Minikube
minikube start

# 2. Собрать образ внутри Docker daemon Minikube
docker build -t logistics-exporter:1.0 ./task-3

# 3. Применить манифесты
kubectl apply -f task-3/k8s/secret.yaml
kubectl apply -f task-3/k8s/configmap.yaml
kubectl apply -f task-3/k8s/postgres.yaml

# 4. Дождаться готовности PostgreSQL
kubectl wait --for=condition=available deployment/postgres --timeout=120s

# 5. Создать тестовую таблицу и наполнить данными
kubectl exec -it deployment/postgres -- psql -U postgres -d logistics -c "
CREATE TABLE IF NOT EXISTS shipments (
  id SERIAL PRIMARY KEY,
  client_id INT,
  driver_id INT,
  vehicle_id INT,
  status TEXT,
  created_at TIMESTAMP DEFAULT NOW()
);
INSERT INTO shipments (client_id, driver_id, vehicle_id, status)
SELECT (random()*1000)::int, (random()*100)::int, (random()*100)::int,
       (ARRAY['created','in_transit','delivered'])[floor(random()*3)+1]
FROM generate_series(1, 1000);
"

# 6. Применить CronJob
kubectl apply -f task-3/k8s/cronjob.yaml

# 7. Проверить CronJob
kubectl get cronjob logistics-export-cronjob

# 8. Ручной запуск Job из CronJob (для демонстрации)
kubectl create job --from=cronjob/logistics-export-cronjob manual-export-1

# 9. Дождаться завершения и посмотреть логи
kubectl wait --for=condition=complete job/manual-export-1 --timeout=120s
kubectl logs job/manual-export-1

# 10. Проверить CSV внутри Pod (до удаления Pod)
POD=$(kubectl get pods -l job-name=manual-export-1 -o jsonpath='{.items[0].metadata.name}')
kubectl exec $POD -- ls -la /export
kubectl exec $POD -- head -5 /export/shipments.csv
