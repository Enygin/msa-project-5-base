# Доработанная C4-диаграмма с мониторингом, логированием и оповещением

## Уровень 1: System Context (с мониторингом)

```mermaid
C4Context
    title System Context: TradeWare с мониторингом (To Be)

    Person(warehouse, "Сотрудник склада", "Загружает CSV-отчёт")
    Person(partner, "Партнёр", "Получает остатки через API")
    Person(devops, "DevOps-инженер", "Отслеживает состояние системы")

    System_Boundary(tradeware, "TradeWare") {
        System(monolith, "Монолит ERP", "Java 11 / WildFly")
        System(batch, "Spring Batch ETL", "Обработка CSV")
        SystemDb(pg, "PostgreSQL", "Номенклатура + справочники")
        System(gcs, "Google Cloud Storage", "CSV-файлы")
    }

    System_Ext(prometheus, "Prometheus", "Сбор метрик")
    System_Ext(grafana, "Grafana", "Визуализация и дашборды")
    System_Ext(alertmanager, "Alertmanager", "Маршрутизация алертов")
    System_Ext(elk, "ELK Stack", "Elasticsearch + Fluentd")
    System_Ext(kibana, "Kibana", "Поиск логов")
    System_Ext(notification, "Каналы оповещения", "Slack / Email / PagerDuty")

    Rel(warehouse, monolith, "Загружает CSV", "HTTPS")
    Rel(monolith, batch, "Триггерит Job", "REST")
    Rel(batch, pg, "Читает/пишет", "JDBC")
    Rel(batch, gcs, "Читает CSV", "GCS API")

    Rel(monolith, prometheus, "Метрики", "Actuator /metrics")
    Rel(batch, prometheus, "Метрики", "Actuator /metrics")
    Rel(prometheus, grafana, "Данные", "PromQL")
    Rel(prometheus, alertmanager, "Алерты", "HTTP")
    Rel(alertmanager, notification, "Уведомления", "Webhook")

    Rel(monolith, elk, "Логи", "stdout → Fluentd")
    Rel(batch, elk, "Логи", "stdout → Fluentd")
    Rel(grafana, kibana, "Корреляция метрик и логов", "HTTPS")
    Rel(devops, grafana, "Смотрит дашборды", "HTTPS")
    Rel(devops, kibana, "Ищет логи", "HTTPS")
```

## Уровень 2: Container (с мониторингом)

```mermaid
C4Container
    title Container Diagram: TradeWare с мониторингом

    Person(warehouse, "Сотрудник склада")
    Person(devops, "DevOps-инженер")

    Container_Boundary(tradeware, "TradeWare") {
        Container(monolith, "Монолит ERP", "Java 11 / WildFly", "UI, API")
        Container(batch, "Spring Batch ETL", "Spring Boot / Java 11", "Job: read → process → write")
        ContainerDb(pg, "PostgreSQL", "PostgreSQL 15", "Номенклатура + справочники")
        ContainerDb(gcs, "GCS", "Object Storage", "CSV-файлы")
        Container(job_repo, "JobRepository", "PostgreSQL (схема BATCH_)", "Метаданные запусков")
    }

    Container_Boundary(monitoring, "Мониторинг и логирование") {
        Container(prometheus, "Prometheus", "Prometheus", "Сбор метрик")
        Container(grafana, "Grafana", "Grafana", "Дашборды")
        Container(alertmanager, "Alertmanager", "Alertmanager", "Алерты")
        Container(fluentd, "Fluentd", "Fluentd", "Сбор логов")
        Container(elasticsearch, "Elasticsearch", "Elasticsearch", "Хранение логов")
        Container(kibana, "Kibana", "Kibana", "Поиск логов")
    }

    Container_Ext(slack, "Slack", "Канал уведомлений")
    Container_Ext(email, "Email", "Канал уведомлений")
    Container_Ext(pagerduty, "PagerDuty", "Критические инциденты")

    Rel(warehouse, monolith, "Загружает CSV", "HTTPS")
    Rel(monolith, batch, "Триггерит Job", "REST")
    Rel(batch, pg, "Читает/пишет", "JDBC")
    Rel(batch, gcs, "Читает CSV", "GCS API")
    Rel(batch, job_repo, "Сохраняет состояние", "JDBC")

    Rel(monolith, prometheus, "Метрики", "Actuator /metrics")
    Rel(batch, prometheus, "Метрики", "Actuator /metrics")
    Rel(prometheus, grafana, "Данные", "PromQL")
    Rel(prometheus, alertmanager, "Алерты", "HTTP")
    Rel(alertmanager, slack, "Warning", "Webhook")
    Rel(alertmanager, email, "Info", "SMTP")
    Rel(alertmanager, pagerduty, "Critical", "API")

    Rel(monolith, fluentd, "Логи", "stdout")
    Rel(batch, fluentd, "Логи", "stdout")
    Rel(fluentd, elasticsearch, "Логи", "HTTP")
    Rel(kibana, elasticsearch, "Поиск", "HTTP")
    Rel(grafana, kibana, "Корреляция", "HTTPS")
    Rel(devops, grafana, "Дашборды", "HTTPS")
    Rel(devops, kibana, "Логи", "HTTPS")
```

## Уровень 3: Component (Spring Batch ETL с мониторингом)

```mermaid
C4Component
    title Component Diagram: Spring Batch ETL с мониторингом

    Container_Boundary(batch, "Spring Batch ETL") {
        Component(job_launcher, "JobLauncher", "Spring Batch", "Запуск Job")
        Component(job, "ImportShipmentsJob", "Spring Batch Job", "Job: шаги обработки")
        Component(step_read, "Step 1: Read CSV", "Chunk-oriented", "FlatFileItemReader")
        Component(step_process, "Step 2: Process", "Chunk-oriented", "ItemProcessor")
        Component(step_write, "Step 3: Write DB", "Chunk-oriented", "JdbcBatchItemWriter")
        Component(job_repo, "JobRepository", "Spring Batch", "Состояние Job/Step")
        Component(listener, "JobExecutionListener", "Spring Batch", "Метрики + логи")
        Component(actuator, "Actuator / Micrometer", "Spring Boot", "Экспорт метрик")
        Component(logging, "JSON Logger", "Logback", "Структурированные логи")
    }

    ContainerDb(gcs, "GCS", "Object Storage", "CSV-файлы")
    ContainerDb(pg, "PostgreSQL", "PostgreSQL 15", "Номенклатура + справочники")
    Container(prometheus, "Prometheus", "Prometheus", "Сбор метрик")
    Container(fluentd, "Fluentd", "Fluentd", "Сбор логов")

    Rel(job_launcher, job, "Запускает", "JobParameters")
    Rel(job, step_read, "Шаг 1", "chunk(500)")
    Rel(job, step_process, "Шаг 2", "chunk(500)")
    Rel(job, step_write, "Шаг 3", "chunk(500)")
    Rel(step_read, gcs, "Читает CSV", "GCS API")
    Rel(step_process, pg, "Читает справочники", "JDBC")
    Rel(step_write, pg, "Пишет остатки", "JDBC batch")
    Rel(job, job_repo, "Сохраняет состояние", "JDBC")
    Rel(listener, job, "Слушает события", "JobExecution")
    Rel(listener, actuator, "Обновляет метрики", "Micrometer")
    Rel(listener, logging, "Пишет логи", "JSON")
    Rel(actuator, prometheus, "Экспорт /metrics", "HTTP")
    Rel(logging, fluentd, "stdout", "JSON")
```

## Описание потока мониторинга

1. **Метрики:** Spring Boot Actuator + Micrometer экспортируют метрики на `/actuator/prometheus`. Prometheus скрейпит endpoint каждые 15 секунд.
2. **Логи:** Logback пишет структурированный JSON в stdout. Fluentd (DaemonSet в GKE) собирает логи со всех Pod'ов и отправляет в Elasticsearch.
3. **Визуализация:** Grafana строит дашборды из Prometheus; Kibana — поиск по логам.
4. **Алерты:** Alertmanager получает правила из Prometheus, маршрутизирует по severity: Critical → PagerDuty, Warning → Slack, Info → Email.
5. **Корреляция:** `trace_id` в логах и метриках (OpenTelemetry) позволяет связать метрику с конкретным логом и трейсом.

## Соответствие требованиям кейса

| Требование | Реализация |
|---|---|
| Централизованный сбор логов | Fluentd → Elasticsearch → Kibana |
| Централизованный сбор метрик | Prometheus → Grafana |
| Оповещения | Alertmanager → Slack/Email/PagerDuty |
| Наблюдаемость Spring Batch | Actuator + Micrometer + JobRepository |
| Retry/ошибки видны | Метрики retry/skip + JSON-логи |
| Готовность к микросервисной миграции | OpenTelemetry + стандартные инструменты |
| SLA ≤ 30 сек на 2 000 строк | Histogram + алерт на p95 > 30 |
| 100–150 параллельных загрузок | Gauge + алерт |
