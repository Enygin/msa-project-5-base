# C4 Context Diagram To Be

```mermaid
C4Context
    title System Context: B2B Price List Generation (To Be)

    Person(b2b_client, "B2B-клиент", "Получает кастомный прайс-лист")
    Person(manager, "Менеджер", "Настраивает расписание и отслеживает выполнение")

    System_Boundary(shop, "Онлайн-магазин") {
        System(price_gen, "Модуль генерации прайс-листов", "K8s CronJob: запуск по расписанию, связывание данных, выгрузка CSV/XLS")
        SystemDb(postgres, "PostgreSQL", "products, categories, clients, client_prices")
        System(file_storage, "Файловое хранилище (S3/GCS)", "Сгенерированные CSV/XLS-файлы")
    }

    System_Ext(k8s, "Kubernetes Cluster", "CronJob scheduler, управление Pod")
    System_Ext(monitoring, "Система мониторинга", "Prometheus/Grafana, логи (ELK/Loki)")
    System_Ext(notification, "Система уведомлений", "Email/Slack для оповещений о失败")

    Rel(manager, price_gen, "Настраивает расписание (06:00 ежедневно)", "YAML/CI")
    Rel(k8s, price_gen, "Запускает Pod по расписанию", "CronJob")
    Rel(price_gen, postgres, "Читает данные (JOIN таблиц)", "JDBC/SQL")
    Rel(price_gen, file_storage, "Записывает CSV/XLS", "S3 API")
    Rel(price_gen, monitoring, "Отправляет логи и метрики", "stdout/Prometheus")
    Rel(price_gen, notification, "Отправляет уведомление при ошибке", "HTTP/webhook")
    Rel(b2b_client, file_storage, "Скачивает прайс-лист", "HTTPS")
```

## Описание работы решения

1. **Расписание:** K8s CronJob настроен на `0 6 * * *` (ежедневно в 06:00).
2. **Запуск:** в 06:00 Kubernetes создаёт Job, который запускает Pod с контейнером приложения.
3. **Чтение данных:** приложение подключается к PostgreSQL и выполняет SQL-запрос, связывающий `products`, `categories`, `clients`, `client_prices`.
4. **Генерация файлов:** для каждого B2B-клиента формируется отдельный CSV/XLS-файл с его кастомными ценами.
5. **Сохранение:** файлы записываются в объектное хранилище (S3/GCS) с именем, содержащим ID клиента и дату.
6. **Завершение:** Pod завершается, ресурсы освобождаются.
7. **Мониторинг:** логи Pod собираются в централизованную систему; метрики (время выполнения, количество строк, ошибки) доступны в Prometheus.
8. **Оповещения:** при ошибке (например, недоступность БД) приложение отправляет уведомление в Slack/Email через webhook.