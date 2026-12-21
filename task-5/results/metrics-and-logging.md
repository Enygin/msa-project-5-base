# Обоснование метрик, логирования и оповещения

## 1. Контекст

TradeWare переходит от монолита к Spring Batch ETL-сервису. В кейсе указано:
- Отсутствуют средства мониторинга системы — только логи в файл и стандартный мониторинг VM/WildFly.
- Нагрузка: 400 000 строк/сутки, пик ×2–3, 100–150 параллельных загрузок.
- Целевое время: отчёт на 2 000 строк ≤ 30 секунд.
- Требуется централизованный сбор логов и метрик.
- Нужна готовность к микросервисной миграции.

## 2. Выбор инструментов

### 2.1. Метрики — Prometheus + Grafana

**Почему Prometheus:**
- Де-факто стандарт для Kubernetes и микросервисов.
- Pull-модель: не требует изменений в приложении для сбора метрик.
- Нативная интеграция со Spring Boot Actuator + Micrometer.
- PromQL позволяет строить сложные запросы (например, p95 времени обработки).
- Легко разворачивается в GCP (GKE) или используется управляемый Google Cloud Monitoring с Prometheus-совместимым API.

**Почему Grafana:**
- Визуализация метрик из Prometheus.
- Дашборды для бизнес- и технических метрик.
- Алерты через Alertmanager.
- Интеграция с Loki/Elasticsearch для корреляции метрик и логов.

**Альтернативы:**
- **Datadog / New Relic** — мощные, но дорогие; для TradeWare достаточно open-source стека.
- **Google Cloud Monitoring** — нативный для GCP, но менее гибкий в PromQL; можно использовать как дополнение.

### 2.2. Логи — ELK (Elasticsearch + Logstash/Fluentd + Kibana)

**Почему ELK:**
- Централизованный сбор логов из всех Pod'ов и монолита.
- Полнотекстовый поиск и фильтрация по полям (job_id, step, status).
- Kibana для визуализации и корреляции с метриками.
- Гибкая настройка retention и архивирования.

**Альтернатива — Loki + Grafana:**
- Легче в эксплуатации, дешевле по ресурсам.
- Нативная интеграция с Grafana.
- Меньше возможностей полнотекстового поиска, но достаточно для структурированных JSON-логов.

**Рекомендация:** ELK для полнотекстового поиска и аудита; Loki как более лёгкая альтернатива, если ресурсы ограничены. В кейсе упомянуты логи в файл — переход на структурированный JSON в stdout + Fluentd → ELK решает проблему централизации.

### 2.3. Оповещения — Alertmanager

**Почему Alertmanager:**
- Нативная интеграция с Prometheus.
- Гибкие правила алертов (PromQL).
- Маршрутизация по severity: critical → PagerDuty, warning → Slack, info → Email.
- Дедупликация и группировка алертов.

**Каналы:**
- **Slack** — оперативные уведомления для команды DevOps.
- **Email** — для бизнес-стейкхолдеров (отчёт не готов).
- **PagerDuty** — для критических инцидентов (Job failed, PostgreSQL недоступен).

### 2.4. Трейсинг — OpenTelemetry (опционально)

Для будущей микросервисной миграции рекомендуется добавить OpenTelemetry SDK в Spring Batch-сервис и монолит. Трейсы (traces) позволят отслеживать путь запроса через монолит → Spring Batch → PostgreSQL → GCS. Это соответствует цели «внедрять инструменты логирования и мониторинга, которые будут удобно сочетаться с микросервисной архитектурой».

## 3. Метрики для мониторинга

### 3.1. Метрики Spring Batch (технические)

| Метрика | Тип | Источник | Зачем |
|---|---|---|---|
| `spring_batch_job_execution_duration_seconds` | Histogram | Micrometer | Время выполнения Job; SLA ≤ 30 сек на 2 000 строк |
| `spring_batch_step_execution_duration_seconds` | Histogram | Micrometer | Время каждого Step (read/process/write) — выявление узких мест |
| `spring_batch_job_execution_status` | Gauge | JobRepository | Статус Job (COMPLETED/FAILED/STOPPED) |
| `spring_batch_step_read_count` | Counter | Micrometer | Количество прочитанных записей |
| `spring_batch_step_write_count` | Counter | Micrometer | Количество записанных записей |
| `spring_batch_step_skip_count` | Counter | Micrometer | Количество пропущенных записей (skip) |
| `spring_batch_step_retry_count` | Counter | Micrometer | Количество retry — критично для отслеживания нестабильности |
| `spring_batch_job_active_count` | Gauge | Micrometer | Количество активных Job'ов — контроль параллельных загрузок (100–150 в пик) |

### 3.2. Метрики приложения (JVM / Spring Boot)

| Метрика | Тип | Зачем |
|---|---|---|
| `jvm_memory_used_bytes` | Gauge | Потребление памяти; риск OOM при больших chunk |
| `jvm_gc_pause_seconds` | Histogram | Паузы GC — влияют на latency |
| `jvm_threads_live_threads` | Gauge | Количество потоков — контроль параллелизма |
| `http_server_requests_seconds` | Histogram | Время ответа REST API монолита и Spring Batch |
| `hikaricp_connections_active` | Gauge | Активные соединения с PostgreSQL — выявление exhaustion |
| `hikaricp_connections_pending` | Gauge | Ожидающие соединения — признак перегрузки БД |

### 3.3. Метрики инфраструктуры

| Метрика | Тип | Зачем |
|---|---|---|
| `container_cpu_usage_seconds_total` | Counter | CPU Pod'ов — выявление перегрузки |
| `container_memory_working_set_bytes` | Gauge | Память Pod'ов — риск OOMKilled |
| `kube_pod_status_phase` | Gauge | Статус Pod'ов (Running/Failed/Pending) |
| `node_disk_io_time_seconds_total` | Counter | Дисковая нагрузка — влияние на PostgreSQL |
| `postgresql_pg_stat_activity_count` | Gauge | Активные сессии PostgreSQL |
| `postgresql_pg_stat_database_deadlocks` | Counter | Дедлоки — критично для chunk-обработки |

### 3.4. Бизнес-метрики

| Метрика | Тип | Зачем |
|---|---|---|
| `tradeware_reports_processed_total` | Counter | Количество обработанных отчётов |
| `tradeware_rows_processed_total` | Counter | Количество обработанных строк (400k/сутки) |
| `tradeware_report_processing_duration_seconds` | Histogram | Время обработки отчёта — SLA ≤ 30 сек на 2 000 строк |
| `tradeware_report_failed_total` | Counter | Количество failed-отчётов — влияние на бизнес |
| `tradeware_parallel_uploads_active` | Gauge | Количество параллельных загрузок (100–150 в пик) |
| `tradeware_api_latency_seconds` | Histogram | Задержка API для партнёров — репутационный риск |

## 4. Данные для логов

### 4.1. Структурированный JSON-лог

Все сервисы (монолит и Spring Batch) пишут логи в stdout в формате JSON. Fluentd собирает их и отправляет в Elasticsearch.

**Обязательные поля:**

| Поле | Пример | Зачем |
|---|---|---|
| `timestamp` | `2025-01-01T20:00:00Z` | Время события |
| `level` | `INFO` / `ERROR` | Уровень логирования |
| `service` | `spring-batch-etl` / `monolith` | Источник |
| `job_id` | `import-shipments-2025-01-01` | Идентификатор Job |
| `step` | `read-csv` / `process` / `write-db` | Шаг обработки |
| `file_path` | `gs://tradeware-reports/2025-01-01/shipments.csv` | Файл |
| `rows_processed` | `2000` | Количество обработанных строк |
| `duration_ms` | `15000` | Длительность |
| `error_code` | `PARSE_ERROR` | Код ошибки (если есть) |
| `error_message` | `Invalid CSV format at line 42` | Сообщение об ошибке |
| `trace_id` | `abc123...` | Для корреляции с трейсами (OpenTelemetry) |
| `user_id` | `warehouse-123` | Кто загрузил файл |

### 4.2. Что логировать

- **Старт/завершение Job:** `job_id`, `file_path`, `rows_processed`, `duration_ms`, `status`.
- **Старт/завершение Step:** `step`, `read_count`, `write_count`, `skip_count`, `retry_count`.
- **Ошибки:** `error_code`, `error_message`, `stacktrace` (для ERROR), `line_number` (для CSV).
- **Retry / Skip:** `retry_count`, `skip_count`, `reason`.
- **Валидация:** количество невалидных строк, примеры ошибок.
- **Аудит:** `user_id`, `file_path`, `timestamp` — кто загрузил какой файл.

### 4.3. Retention

- **Логи:** 30 дней в Elasticsearch (горячие), 90 дней в S3/GCS (холодные).
- **Метрики:** 15 дней в Prometheus (high resolution), 1 год в Thanos/GCS (downsampled).

## 5. Оповещения (алерты)

| Алерт | Условие | Severity | Канал |
|---|---|---|---|
| Job failed | `spring_batch_job_execution_status == FAILED` | Critical | PagerDuty + Slack |
| SLA breach | `histogram_quantile(0.95, tradeware_report_processing_duration_seconds) > 30` | Warning | Slack |
| High retry rate | `rate(spring_batch_step_retry_count[5m]) > 10` | Warning | Slack |
| High skip rate | `rate(spring_batch_step_skip_count[5m]) > 100` | Warning | Slack |
| PostgreSQL connection exhaustion | `hikaricp_connections_pending > 5` | Critical | PagerDuty |
| Pod OOMKilled | `kube_pod_status_phase{phase="Failed"} == 1` | Critical | PagerDuty |
| Parallel uploads > threshold | `tradeware_parallel_uploads_active > 150` | Warning | Slack |
| API latency | `histogram_quantile(0.95, tradeware_api_latency_seconds) > 1` | Warning | Slack |
| Deadlocks | `increase(postgresql_pg_stat_database_deadlocks[5m]) > 0` | Critical | PagerDuty |

## 6. Дашборды Grafana

1. **Overview:** статус Job'ов, количество обработанных строк, SLA (p95 времени обработки), активные загрузки.
2. **Spring Batch:** по Step'ам — read/write/skip/retry counts, длительность, статусы.
3. **JVM / PostgreSQL:** память, GC, соединения, дедлоки.
4. **Infrastructure:** CPU/RAM Pod'ов, статусы Pod'ов, диск.
5. **Business:** отчёты/сутки, failed-отчёты, API latency для партнёров.

## 7. Соответствие требованиям кейса

| Требование | Решение |
|---|---|
| Централизованный сбор логов и метрик | ELK + Prometheus/Grafana |
| Наблюдаемость Spring Batch | Micrometer + Actuator + JobRepository |
| Retry/ошибки видны | Метрики retry/skip + структурированные логи |
| Готовность к микросервисной миграции | OpenTelemetry + стандартные инструменты |
| SLA ≤ 30 сек на 2 000 строк | Histogram + алерт на p95 > 30 |
| 100–150 параллельных загрузок | Gauge `tradeware_parallel_uploads_active` + алерт |
