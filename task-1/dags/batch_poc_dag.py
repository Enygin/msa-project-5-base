import csv
import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.email import EmailOperator
from airflow.operators.python import BranchPythonOperator, PythonOperator
from airflow.utils.trigger_rule import TriggerRule

default_args = {
    "owner": "student",
    "retries": 3,
    "retry_delay": timedelta(seconds=10),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=1),
    "email": ["student@example.com"],
    "email_on_failure": True,
    "email_on_retry": True,
}

DATA_FILE = "/opt/airflow/dags/data.csv"

def read_and_analyze(**context):
    """Шаг 1: чтение CSV и анализ. Имитация сбоя при отсутствии файла."""
    if not os.path.exists(DATA_FILE):
        raise FileNotFoundError(f"Data file not found: {DATA_FILE}")

    with open(DATA_FILE, newline="") as f:
        rows = list(csv.DictReader(f))

    total = sum(float(r["amount"]) for r in rows)
    context["ti"].xcom_push(key="row_count", value=len(rows))
    context["ti"].xcom_push(key="total_amount", value=total)
    return total

def check_threshold(**context):
    """Шаг 2: ветвление — превышен ли порог суммы."""
    total = context["ti"].xcom_pull(key="total_amount", task_ids="read_and_analyze")
    if total > 1000:
        return "notify_high_value"
    return "notify_normal"

def notify_high_value(**context):
    total = context["ti"].xcom_pull(key="total_amount", task_ids="read_and_analyze")
    print(f"[HIGH] Total amount {total} exceeds threshold")

def notify_normal(**context):
    total = context["ti"].xcom_pull(key="total_amount", task_ids="read_and_analyze")
    print(f"[NORMAL] Total amount {total} within threshold")

with DAG(
    dag_id="batch_poc_dag",
    default_args=default_args,
    start_date=datetime(2025, 1, 1),
    schedule_interval=None,
    catchup=False,
    tags=["poc", "batch"],
) as dag:

    read_task = PythonOperator(
        task_id="read_and_analyze",
        python_callable=read_and_analyze,
    )

    branch_task = BranchPythonOperator(
        task_id="check_threshold",
        python_callable=check_threshold,
    )

    high_task = PythonOperator(
        task_id="notify_high_value",
        python_callable=notify_high_value,
    )

    normal_task = PythonOperator(
        task_id="notify_normal",
        python_callable=notify_normal,
    )

    # Уведомление при успешном завершении (выполняется всегда после ветки)
    success_email = EmailOperator(
        task_id="send_success_email",
        to="student@example.com",
        subject="Batch POC completed successfully",
        html_content="<p>Pipeline finished. Check logs for details.</p>",
        trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS,
    )

    # Уведомление при ошибке (выполняется при любом падении)
    failure_email = EmailOperator(
        task_id="send_failure_email",
        to="student@example.com",
        subject="Batch POC FAILED",
        html_content="<p>One or more tasks failed. Check Airflow UI.</p>",
        trigger_rule=TriggerRule.ONE_FAILED,
    )

    read_task >> branch_task >> [high_task, normal_task]
    [high_task, normal_task] >> success_email
    read_task >> failure_email  # сработает при падении read_task