
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import (
    create_engine, MetaData, inspect, text, Integer
)

load_dotenv(override=True)

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
SOURCE_DB = Path("instance/nuvopoint.db")

if not DATABASE_URL.startswith("postgresql://"):
    raise RuntimeError("Invalid Neon DATABASE_URL.")

if not SOURCE_DB.exists():
    raise FileNotFoundError(f"SQLite database not found: {SOURCE_DB}")

source_engine = create_engine(
    "sqlite:///" + SOURCE_DB.resolve().as_posix()
)

target_engine = create_engine(DATABASE_URL)

try:
    if target_engine.dialect.name != "postgresql":
        raise RuntimeError("Target is not PostgreSQL.")

    source_meta = MetaData()
    source_meta.reflect(bind=source_engine)

    with target_engine.connect() as conn:
        target_names = set(inspect(conn).get_table_names())

        if not target_names:
            raise RuntimeError("Neon tables are missing.")

        source_names = set(source_meta.tables.keys())

        if source_names != target_names:
            raise RuntimeError(
                f"Table mismatch. SQLite: {source_names}; Neon: {target_names}"
            )

        for table_name in sorted(target_names):
            count = conn.execute(
                text(f'SELECT COUNT(*) FROM "{table_name}"')
            ).scalar()

            if count != 0:
                raise RuntimeError(
                    f"Neon table {table_name} is not empty. Migration stopped."
                )

    with source_engine.connect() as source_conn:
        with target_engine.begin() as target_conn:

            target_meta = MetaData()
            target_meta.reflect(bind=target_conn)

            for table_name in target_names:
                source_columns = {
                    c["name"] for c in inspect(source_engine)
                    .get_columns(table_name)
                }
                target_columns = {
                    c["name"] for c in inspect(target_conn)
                    .get_columns(table_name)
                }

                if source_columns != target_columns:
                    raise RuntimeError(
                        f"Column mismatch in {table_name}"
                    )

            ordered_tables = [
                target_meta.tables[t.name]
                for t in target_meta.sorted_tables
            ]

            print("STARTING DATA MIGRATION...")

            for target_table in ordered_tables:
                source_table = source_meta.tables[target_table.name]

                result = source_conn.execute(
                    source_table.select()
                ).mappings()

                rows = result.fetchall()

                if rows:
                    for start in range(0, len(rows), 500):
                        batch = [
                            dict(row)
                            for row in rows[start:start + 500]
                        ]
                        target_conn.execute(
                            target_table.insert(),
                            batch
                        )

                print(f"{target_table.name}: {len(rows)} copied")

            print("RESETTING ID SEQUENCES...")

            for table in ordered_tables:
                pk_columns = list(table.primary_key.columns)

                if len(pk_columns) != 1:
                    continue

                pk = pk_columns[0]

                if not isinstance(pk.type, Integer):
                    continue

                sequence = target_conn.execute(
                    text(
                        "SELECT pg_get_serial_sequence(:table_name, :column_name)"
                    ),
                    {
                        "table_name": table.name,
                        "column_name": pk.name
                    }
                ).scalar()

                if sequence:
                    max_id = target_conn.execute(
                        text(
                            f'SELECT MAX("{pk.name}") FROM "{table.name}"'
                        )
                    ).scalar()

                    if max_id is not None:
                        target_conn.execute(
                            text(
                                "SELECT setval(CAST(:seq AS regclass), :max_id, true)"
                            ),
                            {"seq": sequence, "max_id": max_id}
                        )

    print("\nVERIFYING MIGRATION...")

    with source_engine.connect() as source_conn:
        with target_engine.connect() as target_conn:
            for table_name in sorted(source_meta.tables.keys()):
                source_count = source_conn.execute(
                    text(f'SELECT COUNT(*) FROM "{table_name}"')
                ).scalar()

                target_count = target_conn.execute(
                    text(f'SELECT COUNT(*) FROM "{table_name}"')
                ).scalar()

                status = "OK" if source_count == target_count else "MISMATCH"

                print(
                    f"{table_name}: SQLite={source_count}, "
                    f"Neon={target_count} [{status}]"
                )

                if source_count != target_count:
                    raise RuntimeError(
                        f"Verification failed for {table_name}"
                    )

    print("\nMIGRATION SUCCESSFUL!")
    print("All records were copied and verified.")

finally:
    source_engine.dispose()
    target_engine.dispose()
