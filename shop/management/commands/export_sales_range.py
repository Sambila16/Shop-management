from django.core.management.base import BaseCommand
from django.db.models import F, Sum, DecimalField
from shop.models import SaleItem
import datetime
import csv
from pathlib import Path


class Command(BaseCommand):
    help = 'Export aggregated sales for a date range to CSV file in exports/'

    def add_arguments(self, parser):
        parser.add_argument('--start', required=True, help='Start date YYYY-MM-DD')
        parser.add_argument('--end', required=True, help='End date YYYY-MM-DD')

    def handle(self, *args, **options):
        start = options['start']
        end = options['end']
        try:
            start_d = datetime.date.fromisoformat(start)
            end_d = datetime.date.fromisoformat(end)
        except Exception as exc:
            self.stderr.write('Invalid date format')
            return

        items_qs = SaleItem.objects.filter(sale__created_at__date__gte=start_d, sale__created_at__date__lte=end_d).select_related('product')

        agg = {}
        for it in items_qs:
            key = it.product.name
            entry = agg.setdefault(key, {'product': key, 'quantity': 0, 'total': 0.0})
            entry['quantity'] += it.quantity
            entry['total'] += float(it.quantity * it.unit_price)
        qs = sorted(agg.values(), key=lambda x: x['total'], reverse=True)

        outdir = Path('exports')
        outdir.mkdir(parents=True, exist_ok=True)
        outpath = outdir / f'sales_{start}_{end}.csv'
        with outpath.open('w', newline='', encoding='utf-8') as fh:
            writer = csv.writer(fh)
            writer.writerow(['Product', 'Quantity', 'Total'])
            for it in qs:
                writer.writerow([it['product'], int(it['quantity']), f"{it['total']:.2f}"])

        self.stdout.write(f'Wrote {outpath}')
