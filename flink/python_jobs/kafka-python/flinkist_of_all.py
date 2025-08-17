import os
from pyflink.datastream import StreamExecutionEnvironment
from pyflink.table import StreamTableEnvironment, EnvironmentSettings

def main():
    # ------------------------------
    # Create streaming environment
    # ------------------------------
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(1)

    settings = EnvironmentSettings.new_instance()\
                .in_streaming_mode()\
                .build()

    tbl_env = StreamTableEnvironment.create(
        stream_execution_environment=env,
        environment_settings=settings
    )

    # ------------------------------
    # Add Kafka connector jar
    # ------------------------------
    kafka_jar = os.path.join(os.path.abspath(os.path.dirname(__file__)),
                             'flink-sql-connector-kafka-4.0.0-2.0.jar')
    tbl_env.get_config().get_configuration().set_string("pipeline.jars", f"file://{kafka_jar}")

    # ------------------------------
    # Drop tables if exist
    # ------------------------------
    tbl_env.execute_sql("DROP TABLE IF EXISTS order_payments")
    tbl_env.execute_sql("DROP TABLE IF EXISTS payments_aggregated_windowed")
    tbl_env.execute_sql("DROP TABLE IF EXISTS payments_installments_windowed")

    # ------------------------------
    # Source table
    # ------------------------------
    tbl_env.execute_sql("""
        CREATE TABLE order_payments (
            order_id STRING,
            payment_sequential INT,
            payment_type STRING,
            payment_installments INT,
            payment_value DOUBLE,
            proctime AS PROCTIME()
        ) WITH (
            'connector' = 'kafka',
            'topic' = 'olist.order_payments',
            'properties.bootstrap.servers' = 'kafka:29092',
            'properties.group.id' = 'flink-group',
            'scan.startup.mode' = 'earliest-offset',
            'format' = 'debezium-json',
            'debezium-json.schema-include' = 'true'
        )
    """)

    # ------------------------------
    # Sink tables with proper transactional-id-prefix
    # ------------------------------
    tbl_env.execute_sql("""
        CREATE TABLE payments_aggregated_windowed (
            payment_type STRING,
            window_end TIMESTAMP(3),
            avg_payment_value DOUBLE,
            max_payment_value DOUBLE,
            min_payment_value DOUBLE,
            payment_count BIGINT,
            total_payment_value DOUBLE
        ) WITH (
            'connector' = 'kafka',
            'topic' = 'olist_payments_aggregated_windowed',
            'properties.bootstrap.servers' = 'kafka:29092',
            'properties.transaction.timeout.ms' = '300000',
            'sink.semantic' = 'at-least-once',
            'sink.transactional-id-prefix' = 'aggregated_sink',
            'format' = 'json'
        )
    """)

    tbl_env.execute_sql("""
        CREATE TABLE payments_installments_windowed (
            payment_type STRING,
            payment_installments INT,
            window_end TIMESTAMP(3),
            installment_count BIGINT
        ) WITH (
            'connector' = 'kafka',
            'topic' = 'olist_payments_installments_windowed',
            'properties.bootstrap.servers' = 'kafka:29092',
            'properties.transaction.timeout.ms' = '300000',
            'sink.semantic' = 'at-least-once',
            'sink.transactional-id-prefix' = 'installments_sink',
            'format' = 'json'
        )
    """)

    # ------------------------------
    # Insert queries
    # ------------------------------
    tbl_env.execute_sql("""
        INSERT INTO payments_aggregated_windowed
        SELECT
            payment_type,
            TUMBLE_END(proctime, INTERVAL '20' SECOND) AS window_end,
            AVG(payment_value) AS avg_payment_value,
            MAX(payment_value) AS max_payment_value,
            MIN(payment_value) AS min_payment_value,
            COUNT(*) AS payment_count,
            SUM(payment_value) AS total_payment_value
        FROM order_payments
        GROUP BY
            payment_type,
            TUMBLE(proctime, INTERVAL '20' SECOND)
    """)

    tbl_env.execute_sql("""
        INSERT INTO payments_installments_windowed
        SELECT
            payment_type,
            payment_installments,
            TUMBLE_END(proctime, INTERVAL '20' SECOND) AS window_end,
            COUNT(*) AS installment_count
        FROM order_payments
        GROUP BY
            payment_type,
            payment_installments,
            TUMBLE(proctime, INTERVAL '20' SECOND)
    """)

if __name__ == "__main__":
    main()
