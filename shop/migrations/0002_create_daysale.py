from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql=(
                """
                CREATE TABLE IF NOT EXISTS shop_daysale (
                    id integer PRIMARY KEY AUTOINCREMENT,
                    product_id integer NOT NULL,
                    quantity integer NOT NULL,
                    unit_price numeric(12,2) NOT NULL,
                    total numeric(12,2) NOT NULL,
                    created_at date NOT NULL,
                    FOREIGN KEY(product_id) REFERENCES shop_product(id) DEFERRABLE INITIALLY DEFERRED
                );
                """
            ),
            reverse_sql=("DROP TABLE IF EXISTS shop_daysale;"),
        ),
    ]
