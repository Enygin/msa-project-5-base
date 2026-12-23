# ADR-001: Выбор Apache Airflow для пакетной обработки данных

## Контекст

Маркетинговому отделу необходимо расширенно обрабатывать данные клиентов,
объединяя их из разных источников:

- CSV-файлы со статусами доставок (файловое хранилище);
- PostgreSQL: заказы, платежи, расширенные данные о пользователях;
- Kafka: цепочка событий по модификации заказов.

Ожидаемый объём — около 1 млн записей за один запуск.

К решению предъявляются требования:
- гибкое формирование пайплайна;
- интеграция с BigQuery, Redshift, Kafka и Spark;
- встроенный мониторинг и оповещения;
- ветвление, условные операторы, event-triggers;
- fallback-logic, retry, email-уведомления «из коробки»;
- локально развёрнутое POC с последующим применением в облачной инфраструктуре.

Текущая система обработки не справляется с нагрузкой и запрашиваемым
функционалом. Необходимо выбрать и обосновать технологическое решение.

## Рассмотренные варианты

### Вариант №1 «Spring Batch»

Фреймворк для пакетной обработки на Java. Job состоит из Step;
Step — chunk-oriented (ItemReader → ItemProcessor → ItemWriter) или tasklet.
JobRepository хранит состояние запусков, обеспечивая restartability.
Retry/skip настраиваются через `faultTolerant()`.

**Интеграции:** с BigQuery, Redshift, Kafka и Spark готовых провайдеров
уровня Airflow нет — интеграция пишется вручную.

**Мониторинг:** JobRepository + Micrometer/Actuator → Prometheus/Grafana;
Web UI отсутствует.

**Event-triggers:** отсутствуют; запуск — по расписанию (Spring Scheduler,
Quartz) или через внешний listener.

### Вариант №2 «Kubernetes CronJob»

Объект Kubernetes, запускающий Job по расписанию. Pod создаётся по cron,
выполняет задачу и завершается; ресурсы освобождаются.

**Интеграции:** все интеграции (BigQuery, Redshift, Kafka, Spark) —
вручную, внутри контейнера.

**Мониторинг:** только логи Pod (stdout → Fluentd/ELK) и метрики
Prometheus; встроенного UI и оповещений нет.

**Event-triggers:** отсутствуют; только расписание.

**Оркестрация:** отсутствует — ветвления, зависимости, retry,
restartability пишутся с нуля.

### Вариант №3 «Apache Spark»

Распределённый движок обработки данных. Естественно масштабируется,
отлично работает на больших объёмах.

**Интеграции:** нативно с BigQuery и Redshift; с Kafka — через
Spark Structured Streaming; с файловыми источниками — нативно.

**Мониторинг:** Spark UI + внешние инструменты.

**Event-triggers:** отсутствуют; Spark — процессор данных, а не оркестратор.
Для оркестрации всё равно нужен внешний инструмент (Airflow, Cloud Scheduler).

**Стоимость:** требует управляемого кластера (Dataproc, EMR) или
собственной инфраструктуры.

### Вариант №4 «Apache Airflow»

Платформа оркестрации пайплайнов. Workflow as Code: DAG на Python,
узлы — задачи, стрелки — зависимости.

**Интеграции:** готовые провайдеры для всех заданных систем:
- BigQuery — `apache-airflow-providers-google` (`BigQueryInsertJobOperator`,
  `BigQueryCreateEmptyTableOperator`, `BigQueryCheckOperator`);
- Redshift — `apache-airflow-providers-amazon` (`S3ToRedshiftOperator`,
  `RedshiftSQLOperator`);
- Kafka — `apache-airflow-providers-apache-kafka` (`KafkaProducerOperator`,
  `KafkaConsumerOperator`, `KafkaTopicSensor`);
- Spark — `apache-airflow-providers-apache-spark` (`SparkSubmitOperator`).

**Мониторинг:** встроенный Web UI, логи задач, SLA, callbacks, алерты.

**Ветвление и условия:** `BranchPythonOperator`, `trigger_rule`
(`all_success`, `one_success`, `none_failed_min_one_success`, `all_done`).

**Event-triggers:** сенсоры (`FileSensor`, `KafkaSensor`, `HttpSensor`),
REST API (`POST /api/v1/dags/{dag_id}/dagRuns` с `conf`).

**Fallback / retry / email:** `retries`, `retry_delay`,
`retry_exponential_backoff`, `on_failure_callback`, `email_on_failure`,
`email_on_retry`, `EmailOperator`.

**Облачное размещение:** управляемые сервисы (Google Cloud Composer,
Amazon MWAA, Astronomer) или Helm chart в Kubernetes с
`KubernetesExecutor` / `CeleryExecutor`.

## Сравнение альтернатив

| Вариант решения | Преимущества | Недостатки |
|---|---|---|
| Вариант №1 «Spring Batch» | - Нативная интеграция с Java-экосистемой<br>- Chunk-oriented processing снижает нагрузку на БД<br>- Restartability через JobRepository<br>- Retry/skip из коробки | - Нет готовых провайдеров для BigQuery, Redshift, Kafka, Spark<br>- Нет встроенного Web UI и оповещений<br>- Нет event-triggers<br>- Для оркестрации множества пайплайнов нужен дополнительный слой (SCDF/Airflow) |
| Вариант №2 «Kubernetes CronJob» | - Минимальная инфраструктура<br>- Нативная интеграция с облаком<br>- Ресурсы потребляются только во время выполнения | - Нет оркестрации: ветвления, зависимости, retry, restartability — с нуля<br>- Нет встроенного мониторинга и оповещений<br>- Нет event-triggers<br>- Все интеграции — вручную |
| Вариант №3 «Apache Spark» | - Распределённая обработка<br>- Естественная масштабируемость<br>- Нативные интеграции с BigQuery, Redshift, Kafka | - Spark — процессор, а не оркестратор; нужен внешний оркестратор<br>- Требует управляемого кластера (Dataproc/EMR)<br>- Высокая стоимость эксплуатации<br>- Избыточен для 1 млн записей |
| Вариант №4 «Apache Airflow» | - Готовые провайдеры для BigQuery, Redshift, Kafka, Spark<br>- Встроенный мониторинг, оповещения, SLA<br>- Ветвление, условия, event-triggers<br>- Fallback, retry, email из коробки<br>- Облачное размещение: Cloud Composer, MWAA, Helm/K8s<br>- Отсутствие vendor lock-in | - Требует развёртывания и поддержки стека (Scheduler, Webserver, Metadata DB, Workers)<br>- Для простых задач избыточен |

## Принятое решение

**Принято решение №4 «Apache Airflow».**

### Обоснование

**1. Покрытие заданных интеграций готовыми модулями.**
Airflow — единственный из рассмотренных вариантов, который закрывает все
четыре заданные интеграции (BigQuery, Redshift, Kafka, Spark) официальными
провайдерами. Разработка сводится к объявлению задачи в DAG, а не к
написанию клиентского кода для каждого API. Провайдеры поддерживаются
вендорами и обновляются вместе с изменениями API, что сокращает время
разработки и снижает риск ошибок.

**2. Встроенные мониторинг, оповещения и observability.**
Web UI, логи задач, SLA, callbacks и алерты доступны «из коробки».
Это закрывает требование «встроенный мониторинг и оповещения» без
развёртывания дополнительных инструментов.

**3. Ветвление, условия, event-triggers.**
`BranchPythonOperator` и `trigger_rule` покрывают ветвление и условные
операторы; сенсоры (`KafkaSensor`, `FileSensor`, `HttpSensor`) и REST API —
event-triggers.

**4. Fallback-logic, retry, email.**
`retries`, `retry_exponential_backoff`, `on_failure_callback`,
`email_on_failure` настраиваются декларативно, без написания собственного
механизма.

**5. Облачное размещение без vendor lock-in.**
Airflow разворачивается как управляемый сервис (Google Cloud Composer,
Amazon MWAA, Astronomer) — провайдер берёт на себя администрирование
Scheduler, Webserver, Metadata DB и масштабирование. Альтернативно —
Helm chart в Kubernetes с `KubernetesExecutor` (изоляция задач в Pod)
или `CeleryExecutor` (распределённые воркеры). Один и тот же DAG работает
локально (Docker Compose) и в любом облаке — плавный переход от POC
к продакшену без переписывания логики.

**6. Соответствие объёму и нагрузке.**
1 млн записей за запуск обрабатывается параллельными задачами
(`KubernetesExecutor` / `CeleryExecutor`); Airflow оркестрирует, а не
обрабатывает данные сам — тяжёлая обработка делегируется Spark или
BigQuery через соответствующие операторы.

### Последствия

**Положительные:**
- Все заданные интеграции закрываются готовыми провайдерами.
- Встроенные мониторинг, оповещения, retry и ветвление.
- Плавный переход от локального POC к облачному продакшену.
- Отсутствие привязки к конкретному облаку.

**Отрицательные:**
- Требуется развёртывание и поддержка стека Airflow (если не использовать
  управляемый сервис).
- Для простых задач (одна SQL-команда раз в месяц) Airflow избыточен.

**Риски и митигация:**
- Нагрузка на команду эксплуатации при самостоятельном развёртывании —
  митигация: использовать управляемый сервис (Cloud Composer / MWAA).
- Сложность управления при росте числа DAG'ов — митигация: разбиение
  по командам/доменам, RBAC, теги.
