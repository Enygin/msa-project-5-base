# C4-диаграмма архитектуры с внедрённым Spring Batch

## Уровень 1: System Context

```mermaid
C4Context
    title System Context: TradeWare с Spring Batch (To Be)

    Person(warehouse, "Сотрудник склада", "Загружает CSV-отчёт об остатках")
    Person(partner, "Партнёр / региональный склад", "Получает актуальные данные об остатках через API")
    Person(analyst, "Аналитик", "Использует отчёты для планирования")

    System_Boundary(tradeware, "TradeWare") {
        System(monolith, "Монолит ERP", "Java 11 / WildFly: UI, API, бизнес-логика")
        System(batch, "Spring Batch ETL-сервис", "Обработка CSV: валидация, обогащение, загрузка в PostgreSQL")
        SystemDb(pg, "PostgreSQL", "БД номенклатуры + БД справочников")
        System(gcs, "Google Cloud Storage", "Хранилище загруженных CSV-файлов")
    }

    System_Ext(monitoring, "Система мониторинга", "Prometheus / Grafana / ELK")

    Rel(warehouse, monolith, "Загружает CSV через UI", "HTTPS")
    Rel(monolith, gcs, "Сохраняет файл", "GCS API")
    Rel(monolith, batch, "Триггерит обработку", "REST / очередь")
    Rel(batch, gcs, "Читает CSV", "GCS API")
    Rel(batch, pg, "Читает справочники, пишет остатки", "JDBC")
    Rel(batch, monitoring, "Метрики и логи", "Actuator / stdout")
    Rel(partner, monolith, "Запрашивает остатки", "REST API")
    Rel(analyst, monolith, "Смотрит отчёты", "HTTPS")
```

## Уровень 2: Container

```mermaid
C4Container
    title Container Diagram: Spring Batch ETL-сервис

    Person(warehouse, "Сотрудник склада")
    Person(partner, "Партнёр")

    Container_Boundary(tradeware, "TradeWare") {
        Container(monolith, "Монолит ERP", "Java 11 / WildFly", "UI, API, бизнес-логика")
        Container(batch_app, "Spring Batch ETL", "Spring Boot / Java 11", "Job: read → process → write")
        ContainerDb(pg, "PostgreSQL", "PostgreSQL 15", "Номенклатура + справочники")
        ContainerDb(gcs, "GCS", "Object Storage", "CSV-файлы")
        Container(job_repo, "JobRepository", "PostgreSQL (схема BATCH_)", "Метаданные запусков")
    }

    Container_Ext(monitoring, "Мониторинг", "Prometheus / Grafana / ELK")

    Rel(warehouse, monolith, "Загружает CSV", "HTTPS")
    Rel(monolith, gcs, "Сохраняет файл", "GCS API")
    Rel(monolith, batch_app, "Запускает Job", "REST / Cloud Scheduler")
    Rel(batch_app, gcs, "Читает CSV", "GCS API")
    Rel(batch_app, pg, "Читает справочники, пишет остатки", "JDBC")
    Rel(batch_app, job_repo, "Сохраняет состояние", "JDBC")
    Rel(batch_app, monitoring, "Метрики / логи", "Actuator / stdout")
    Rel(partner, monolith, "Запрашивает остатки", "REST API")
```

## Уровень 3: Component (Spring Batch ETL)

```mermaid
C4Component
    title Component Diagram: Spring Batch ETL-сервис

    Container_Boundary(batch_app, "Spring Batch ETL") {
        Component(job_launcher, "JobLauncher", "Spring Batch", "Точка входа для запуска Job")
        Component(job, "ImportShipmentsJob", "Spring Batch Job", "Job: шаги обработки CSV")
        Component(step_read, "Step 1: Read CSV", "Chunk-oriented Step", "ItemReader: FlatFileItemReader")
        Component(step_process, "Step 2: Process", "Chunk-oriented Step", "ItemProcessor: валидация + обогащение")
        Component(step_write, "Step 3: Write DB", "Chunk-oriented Step", "ItemWriter: JdbcBatchItemWriter")
        Component(job_repo, "JobRepository", "Spring Batch", "Хранит JobExecution / StepExecution")
        Component(listener, "JobExecutionListener", "Spring Batch", "Логирование, метрики, уведомления")
    }

    ContainerDb(gcs, "GCS", "Object Storage", "CSV-файлы")
    ContainerDb(pg, "PostgreSQL", "PostgreSQL 15", "Номенклатура + справочники")
    Container_Ext(monitoring, "Мониторинг", "Prometheus / Grafana")

    Rel(job_launcher, job, "Запускает", "JobParameters")
    Rel(job, step_read, "Шаг 1", "chunk(500)")
    Rel(job, step_process, "Шаг 2", "chunk(500)")
    Rel(job, step_write, "Шаг 3", "chunk(500)")
    Rel(step_read, gcs, "Читает CSV", "GCS API")
    Rel(step_process, pg, "Читает справочники", "JDBC")
    Rel(step_write, pg, "Пишет остатки", "JDBC batch")
    Rel(job, job_repo, "Сохраняет состояние", "JDBC")
    Rel(listener, monitoring, "Метрики", "Micrometer")
```

## Описание работы решения

1. **Загрузка файла:** сотрудник склада загружает CSV через UI монолита. Монолит сохраняет файл в GCS и вызывает Spring Batch ETL-сервис (REST или через Cloud Scheduler).
2. **Запуск Job:** `JobLauncher` запускает `ImportShipmentsJob` с параметром `filePath` (путь в GCS).
3. **Step 1 — Read:** `FlatFileItemReader` читает CSV chunk'ами по 500 записей.
4. **Step 2 — Process:** `ItemProcessor` валидирует формат, обогащает данные из справочников PostgreSQL (промоакции, характеристики товаров).
5. **Step 3 — Write:** `JdbcBatchItemWriter` записывает обновлённые остатки в БД номенклатуры batch-вставками (commit после каждого chunk).
6. **JobRepository:** сохраняет состояние после каждого chunk. При сбое Job перезапускается с последнего успешного chunk.
7. **Мониторинг:** `JobExecutionListener` отправляет метрики (время выполнения, количество обработанных записей, ошибки) в Prometheus; логи — в stdout (собираются Fluentd → ELK).
8. **Retry / Skip:** настроены через `faultTolerant()`: retry на `ConnectionException`, skip на `ParseException` с лимитом.

## Соответствие требованиям кейса

| Требование | Реализация |
|---|---|
| 100–150 параллельных загрузок | Горизонтальное масштабирование Spring Batch-приложения (несколько Pod в GKE) + chunk-обработка |
| 2 000 строк ≤ 30 секунд | Chunk 500, batch-вставки, параллельные Step'ы при необходимости |
| Централизованные логи и метрики | Actuator → Prometheus; логи → ELK |
| Retry-механизмы | `faultTolerant().retryLimit().skipLimit()` |
| Постепенная миграция из монолита | Spring Batch-сервис — отдельный jar, развёрнут рядом; монолит вызывает его по REST |
| Гибкий пайплайн | Job → Step → Reader/Processor/Writer; добавление новых Step'ов без изменения существующих |
