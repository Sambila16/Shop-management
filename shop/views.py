from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.db import transaction
from django.db.models import F, Q, Sum, DecimalField, ExpressionWrapper
from django.http import HttpResponse
import io
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    HAVE_REPORTLAB = True
except Exception:
    A4 = (595.27, 841.89)
    canvas = None
    HAVE_REPORTLAB = False
from django.core.files.storage import default_storage
from django.db.models.functions import TruncDate
from django.http import JsonResponse
import datetime
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    CategoryForm, CustomerForm, ExpenseForm, ProductForm, SaleForm, SupplierForm
)
from .models import Category, Customer, Expense, Product, Sale, SaleItem, Supplier, DaySale
from .forms import DaySaleForm


def dashboard(request):
    today = timezone.localdate()
    month_start = today.replace(day=1)

    sales_today = Sale.objects.filter(created_at__date=today)
    sales_month = Sale.objects.filter(created_at__date__gte=month_start)
    expenses_today = Expense.objects.filter(created_at__date=today)
    expenses_month = Expense.objects.filter(created_at__date__gte=month_start)

    sales_total_today = sales_today.aggregate(total=Sum("total_amount"))["total"] or Decimal("0")
    sales_total_month = sales_month.aggregate(total=Sum("total_amount"))["total"] or Decimal("0")
    expenses_total_today = expenses_today.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    expenses_total_month = expenses_month.aggregate(total=Sum("amount"))["total"] or Decimal("0")

    profit_today = sum(
        (item.profit for sale in sales_today for item in sale.items.all()),
        Decimal("0"),
    )
    profit_month = sum(
        (item.profit for sale in sales_month for item in sale.items.all()),
        Decimal("0"),
    )

    stock_value = sum((p.stock_value for p in Product.objects.filter(active=True)), Decimal("0"))
    # Build last 30 days sales series
    start_30 = today - datetime.timedelta(days=29)
    last_30_qs = (
        Sale.objects.filter(created_at__date__gte=start_30)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(total=Sum('total_amount'))
        .order_by('day')
    )
    sales_chart_labels = [str(r['day']) for r in last_30_qs]
    sales_chart_data = [float(r['total'] or 0) for r in last_30_qs]

    context = {
        "sales_today": sales_total_today,
        "sales_month": sales_total_month,
        "expenses_today": expenses_total_today,
        "expenses_month": expenses_total_month,
        "profit_today": profit_today - expenses_total_today,
        "profit_month": profit_month - expenses_total_month,
        "stock_value": stock_value,
        "product_count": Product.objects.filter(active=True).count(),
        "customer_count": Customer.objects.count(),
        "low_stock": Product.objects.filter(active=True, stock_quantity__lte=F("minimum_stock")).order_by("stock_quantity")[:8],
        "recent_sales": Sale.objects.select_related("customer").prefetch_related("items__product")[:8],
        "sales_chart_labels": sales_chart_labels,
        "sales_chart_data": sales_chart_data,
        "sales_change": "-",
        "monthly_target": None,
    }
    return render(request, "shop/dashboard.html", context)


def product_list(request):
    q = request.GET.get("q", "").strip()
    products = Product.objects.select_related("category", "supplier")
    if q:
        products = products.filter(
            Q(name__icontains=q) | Q(sku__icontains=q) | Q(barcode__icontains=q)
        )
    return render(request, "shop/products.html", {"products": products, "q": q})


def product_create(request):
    if request.method == "POST":
        form = ProductForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Product added successfully.")
            return redirect("product_list")
    else:
        form = ProductForm()
    return render(request, "shop/form.html", {"form": form, "title": "Add Product"})


def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, "Product updated successfully.")
            return redirect("product_list")
    else:
        form = ProductForm(instance=product)
    return render(request, "shop/form.html", {"form": form, "title": "Edit Product"})


def category_list(request):
    return render(request, "shop/categories.html", {"categories": Category.objects.all()})


def category_create(request):
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("category_list")
    else:
        form = CategoryForm()
    return render(request, "shop/form.html", {"form": form, "title": "Add Category"})


def supplier_list(request):
    return render(request, "shop/suppliers.html", {"suppliers": Supplier.objects.all()})


def supplier_create(request):
    if request.method == "POST":
        form = SupplierForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("supplier_list")
    else:
        form = SupplierForm()
    return render(request, "shop/form.html", {"form": form, "title": "Add Supplier"})


def customer_list(request):
    return render(request, "shop/customers.html", {"customers": Customer.objects.all()})


def customer_create(request):
    if request.method == "POST":
        form = CustomerForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("customer_list")
    else:
        form = CustomerForm()
    return render(request, "shop/form.html", {"form": form, "title": "Add Customer"})


def expense_list(request):
    return render(request, "shop/expenses.html", {"expenses": Expense.objects.all()[:100]})


def expense_create(request):
    if request.method == "POST":
        form = ExpenseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Expense recorded.")
            return redirect("expense_list")
    else:
        form = ExpenseForm()
    return render(request, "shop/form.html", {"form": form, "title": "Add Expense"})


def sale_list(request):
    sales = Sale.objects.select_related("customer", "cashier").prefetch_related("items__product")
    return render(request, "shop/sales.html", {"sales": sales[:100]})


@transaction.atomic
def sale_create(request):
    products = Product.objects.filter(active=True).order_by("name")

    if request.method == "POST":
        form = SaleForm(request.POST)
        if not form.is_valid():
            return render(request, "shop/new_sale.html", {"form": form, "products": products})

        sale = form.save(commit=False)
        if request.user.is_authenticated:
            sale.cashier = request.user
        sale.save()

        product_ids = request.POST.getlist("product_id[]")
        quantities = request.POST.getlist("quantity[]")

        total = Decimal("0")
        item_count = 0

        try:
            for pid, qty_text in zip(product_ids, quantities):
                if not pid or not qty_text:
                    continue
                qty = int(qty_text)
                if qty <= 0:
                    continue

                product = Product.objects.select_for_update().get(pk=pid, active=True)
                if product.stock_quantity < qty:
                    raise ValueError(f"Not enough stock for {product.name}. Available: {product.stock_quantity}")

                SaleItem.objects.create(
                    sale=sale,
                    product=product,
                    quantity=qty,
                    unit_price=product.selling_price,
                    unit_cost=product.buying_price,
                )
                product.stock_quantity = F("stock_quantity") - qty
                product.save(update_fields=["stock_quantity"])
                total += product.selling_price * qty
                item_count += 1

            if item_count == 0:
                raise ValueError("Add at least one product to the sale.")

            sale.total_amount = total
            if sale.payment_method != "credit" and sale.amount_paid == 0:
                sale.amount_paid = total

            if sale.amount_paid > total:
                raise ValueError("Amount paid cannot be greater than the sale total.")

            sale.save(update_fields=["total_amount", "amount_paid"])

            if sale.payment_method == "credit" and sale.customer:
                sale.customer.credit_balance = F("credit_balance") + sale.balance
                sale.customer.save(update_fields=["credit_balance"])

            messages.success(request, f"Sale #{sale.id} created successfully.")
            return redirect("receipt", pk=sale.id)

        except (Product.DoesNotExist, ValueError, InvalidOperation) as exc:
            transaction.set_rollback(True)
            messages.error(request, str(exc))
            return render(request, "shop/new_sale.html", {"form": form, "products": products})

    else:
        form = SaleForm()

    return render(request, "shop/new_sale.html", {"form": form, "products": products})


def receipt(request, pk):
    sale = get_object_or_404(
        Sale.objects.select_related("customer", "cashier").prefetch_related("items__product"),
        pk=pk
    )
    return render(request, "shop/receipt.html", {"sale": sale})


def day_sales_entry(request):
    """Quick entry screen for shop-keeper to record products sold per day."""
    if request.method == "POST":
        form = DaySaleForm(request.POST)
        if form.is_valid():
            ds = form.save(commit=False)
            # auto-calc total if omitted
            if not ds.total:
                ds.total = ds.quantity * ds.unit_price
            ds.save()
            messages.success(request, "Daily sale recorded.")
            return redirect("day_sales_entry")
    else:
        form = DaySaleForm()
    recent = DaySale.objects.select_related("product").all()[:50]
    return render(request, "shop/day_sales.html", {"form": form, "recent": recent})


def day_sales_weekly(request):
    """Show simple weekly totals grouped by day and product."""
    today = timezone.localdate()
    start = today - timezone.timedelta(days=6)
    qs = DaySale.objects.filter(created_at__gte=start)

    # totals per day
    totals_by_day = qs.values("created_at").annotate(total=Sum("total")).order_by("created_at")

    # totals per product
    totals_by_product = qs.values("product__name").annotate(quantity=Sum("quantity"), total=Sum("total")).order_by("-total")

    return render(request, "shop/day_sales_weekly.html", {
        "totals_by_day": totals_by_day,
        "totals_by_product": totals_by_product,
        "start": start,
        "today": today,
    })

def sales_day_detail(request):
    """Return JSON summary of sales by product for a given date (YYYY-MM-DD)."""
    date_str = request.GET.get("date")
    try:
        date_obj = datetime.date.fromisoformat(date_str)
    except Exception:
        return JsonResponse({"error": "invalid date"}, status=400)

    items = (
        SaleItem.objects.filter(sale__created_at__date=date_obj)
        .values("product__name", "product__sku")
        .annotate(
            quantity=Sum("quantity"),
            total=Sum(F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=12, decimal_places=2)),
        )
        .order_by("-total")
    )

    data = [
        {"product": it["product__name"], "sku": it.get("product__sku"), "quantity": int(it["quantity"] or 0), "total": float(it["total"] or 0)}
        for it in items
    ]
    return JsonResponse({"date": str(date_obj), "items": data})


def sales_day_export(request):
    """Export per-day sales as CSV or render printable HTML (format=csv|print)."""
    date_str = request.GET.get("date")
    fmt = request.GET.get("format", "csv")
    try:
        date_obj = datetime.date.fromisoformat(date_str)
    except Exception:
        return JsonResponse({"error": "invalid date"}, status=400)

    items_qs = (
        SaleItem.objects.filter(sale__created_at__date=date_obj)
        .values("product__name", "product__sku")
        .annotate(quantity=Sum("quantity"), total=Sum(F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=12, decimal_places=2)))
    )
    items = [
        {"product": it["product__name"], "sku": it.get("product__sku"), "quantity": int(it["quantity"] or 0), "total": float(it["total"] or 0)}
        for it in items_qs
    ]

    if fmt == "csv":
        import csv
        from django.http import HttpResponse

        filename = f"sales-{date_obj}.csv"
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = f"attachment; filename=\"{filename}\""
        writer = csv.writer(resp)
        writer.writerow(["Product", "SKU", "Quantity", "Total"])
        for it in items:
            writer.writerow([it["product"], it.get("sku") or "", it["quantity"], f"{it['total']:.2f}"])
        return resp

    # printable HTML (user can Save as PDF in browser)
    if fmt == 'print':
        return render(request, "shop/sales_day_print.html", {"date": date_obj, "items": items})

    if fmt == 'pdf':
        # generate simple PDF using reportlab if available
        if not HAVE_REPORTLAB:
            # fallback: render printable HTML
            return render(request, "shop/sales_day_print.html", {"date": date_obj, "items": items})
        buffer = io.BytesIO()
        p = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4
        p.setFont("Helvetica-Bold", 14)
        p.drawString(40, height - 60, f"Sales details — {date_obj}")
        p.setFont("Helvetica", 10)
        y = height - 90
        p.drawString(40, y, "Product")
        p.drawString(260, y, "SKU")
        p.drawString(360, y, "Qty")
        p.drawString(420, y, "Total")
        y -= 18
        for it in items:
            if y < 80:
                p.showPage()
                y = height - 60
            p.drawString(40, y, str(it["product"]))
            p.drawString(260, y, str(it.get("sku") or ""))
            p.drawRightString(390, y, str(it["quantity"]))
            p.drawRightString(500, y, f"TSh {it['total']:.2f}")
            y -= 16
        p.showPage()
        p.save()
        buffer.seek(0)
        return HttpResponse(buffer, content_type="application/pdf")


def sales_range_export(request):
    """Export sales across a date range as CSV. Query params: start=YYYY-MM-DD, end=YYYY-MM-DD"""
    start = request.GET.get("start")
    end = request.GET.get("end")
    try:
        start_d = datetime.date.fromisoformat(start)
        end_d = datetime.date.fromisoformat(end)
    except Exception:
        return JsonResponse({"error": "invalid date range"}, status=400)

    qs = (
        SaleItem.objects.filter(sale__created_at__date__gte=start_d, sale__created_at__date__lte=end_d)
        .values('product__name')
        .annotate(quantity=Sum('quantity'), total=Sum(F('quantity') * F('unit_price'), output_field=DecimalField(max_digits=12, decimal_places=2)))
        .order_by('-total')
    )
    import csv
    resp = HttpResponse(content_type='text/csv')
    resp['Content-Disposition'] = f'attachment; filename="sales_{start}_{end}.csv"'
    writer = csv.writer(resp)
    writer.writerow(['Product', 'Quantity', 'Total'])
    for it in qs:
        writer.writerow([it['product__name'], int(it['quantity'] or 0), f"{float(it['total'] or 0):.2f}"])
    return resp
