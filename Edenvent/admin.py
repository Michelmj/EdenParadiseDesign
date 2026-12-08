# New Admin page with the latest update of line look like the order someone made

# REPLACE THE CONTENTS OF Edenvent/admin.py WITH THIS
from decimal import Decimal, ROUND_HALF_UP

from django.contrib import admin
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from .models import Order

# How the "Rental Details" table looks (grid lines, shaded header, money lined up on the right).
# It uses the admin's own colours, so it looks right in light and dark mode.
SHEET_CSS = mark_safe("""
.sheet { border-collapse: collapse; width: 100%; max-width: 780px; font-size: 14px; }
.sheet caption { caption-side: top; text-align: left; font-weight: 700; font-size: 17px; padding: 0 0 .5rem; }
.sheet th, .sheet td { border: 1px solid var(--border-color, #b5b5b5); padding: .5rem .75rem; vertical-align: middle; }
.sheet thead th { background: var(--darkened-bg, #ececec); text-align: center; font-weight: 700; }
.sheet thead th.l { text-align: left; }
.sheet td.l { text-align: left; }
.sheet td.c { text-align: center; }
.sheet td.r { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.sheet tbody tr:nth-child(even) td { background: var(--darkened-bg, #f6f6f6); }
.sheet tfoot td { font-weight: 600; }
.sheet tfoot td.lab { text-align: right; background: transparent; }
.sheet tfoot tr.first td { border-top: 3px double var(--border-color, #b5b5b5); }
.sheet tfoot tr.grand td { font-size: 16px; font-weight: 700; background: var(--darkened-bg, #ececec); }
.sheet .none { opacity: .55; }
.sheet-note { margin: .6rem 0 0; font-style: italic; opacity: .8; }
""")

CENT = Decimal("0.01")


def _money(value):
    """12.5 -> '$12.50'; nothing (no price set) -> a dash."""
    if value in (None, ""):
        return "—"
    return f"${Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP):,}"


def _pct(rate):
    return format((Decimal(str(rate)) * 100).normalize(), "f")


def _price_list():
    """item / style name -> price, from the price list in views.py. Only used for orders that
    were saved before prices were recorded."""
    try:
        # Changing ".VIEWS" to ".ORDER_FLOW"
        #from .views import ITEMS
        from .order_flow import ITEMS
    except Exception:
        return {}
    prices = {}
    for item in ITEMS:
        if item.get("price") not in (None, ""):
            prices[item["name"]] = item["price"]
        for option in item.get("options", []):
            if option.get("price") not in (None, ""):
                prices[option["name"]] = option["price"]
    return prices


def _sheet(order):
    """(rows, items_total, waiver_rate, waiver, tax_rate, tax, total, estimated)"""
    """Changing total to subtotal"""
    #saved = bool(order.total)                      # an order saved with prices has a total
    saved = bool(order.subtotal)
    current = {} if saved else _price_list()
    rows, running = [], Decimal("0")
    for line in order.lines or []:
        qty = int(line.get("qty") or 0)
        unit = line.get("unit_price")
        if unit in (None, "") and not saved:
            unit = current.get(line.get("name"))
        unit = Decimal(str(unit)) if unit not in (None, "") else None
        total = unit * qty if unit is not None else None
        if total is not None:
            running += total
        rows.append((line.get("name", ""), qty, unit, total))
        """Changing total to subtotal"""
    if saved:
        return (rows, order.items_total, order.waiver_rate, order.damage_waiver,
                #order.tax_rate, order.tax, order.total, False)
                order.tax_rate, order.tax, order.subtotal, False)
        
        #Changing ".VIEWS" to ".ORDER_FLOW" 
    try:
        #from .views import DAMAGE_WAIVER_RATE, TAX_RATE
        from .order_flow import DAMAGE_WAIVER_RATE, TAX_RATE
    except Exception:
        DAMAGE_WAIVER_RATE = TAX_RATE = Decimal("0")
    items_total = running.quantize(CENT, rounding=ROUND_HALF_UP)
    waiver = (items_total * DAMAGE_WAIVER_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    tax = ((items_total + waiver) * TAX_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return rows, items_total, DAMAGE_WAIVER_RATE, waiver, TAX_RATE, tax, items_total + waiver + tax, True


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    #Changing total_owed to amount_owed 
    
    # list_display = ("reference", "name", "start_date", "end_date", "delivery_method",
    #                 "total_owed", "status", "created_at")
    
    list_display = ("reference", "name", "start_date", "end_date", "delivery_method",
                    "amount_owed", "status", "created_at")
    list_filter = ("status", "delivery_method")
    search_fields = ("reference", "name", "email", "event_address")
    
    # the raw money columns and the raw "Lines" box are replaced by the table below
    #Changing total to subtotal
    
    #exclude = ("lines", "items_total", "waiver_rate", "damage_waiver", "tax_rate", "tax", "total")
    exclude = ("lines", "items_total", "waiver_rate", "damage_waiver", "tax_rate", "tax", "subtotal")
    readonly_fields = ("reference", "created_at", "rental_details")

    #Changing total to subtotal
    # @admin.display(description="Total owed", ordering="total")
    # def total_owed(self, order):
    #     return _money(_sheet(order)[6])
    
    @admin.display(description="Subtotal", ordering="subtotal")
    def amount_owed(self, order):
        return _money(_sheet(order)[6])

    @admin.display(description="Rental Details (only you see this)")
    def rental_details(self, order):
        rows, items_total, w_rate, waiver, t_rate, tax, total, estimated = _sheet(order)
        body = format_html_join(
            "",
            "<tr><td class='l'>{}</td><td class='c'>{}</td><td class='r'>{}</td><td class='r'>{}</td></tr>",
            ((name, qty, _money(unit), _money(line_total)) for name, qty, unit, line_total in rows),
        )
        notes = []
        if estimated:
            notes.append(format_html("<p class='sheet-note'>This order was saved before prices were recorded, "
                                     "so these prices come from your current price list.</p>"))
        if any(unit is None for _, _, unit, _ in rows):
            notes.append(mark_safe("<p class='sheet-note'>An item shown with a dash has no price set, "
                                     "so it counts as $0.</p>"))
        notes_html = format_html_join("", "{}", ((note,) for note in notes))
        return format_html(
            "<style>{}</style>"
            "<table class='sheet'><caption>Rental Details</caption>"
            "<thead><tr><th class='l'>Item</th><th>Qty</th><th>Unit Price</th><th>Total</th></tr></thead>"
            "<tbody>{}</tbody>"
            "<tfoot>"
            "<tr class='first'><td colspan='3' class='lab'>Items</td><td class='r'>{}</td></tr>"
            "<tr><td colspan='3' class='lab'>Damage waiver ({}%)</td><td class='r'>{}</td></tr>"
            "<tr><td colspan='3' class='lab'>Sales tax ({}%)</td><td class='r'>{}</td></tr>"
            "<tr class='grand'><td colspan='3' class='lab'>Total owed</td><td class='r'>{}</td></tr>"
            "</tfoot></table>{}",
            SHEET_CSS, body, _money(items_total), _pct(w_rate), _money(waiver),
            _pct(t_rate), _money(tax), _money(total), notes_html,
        )
        
        
from .models import VendorRequest

@admin.register(VendorRequest)
class VendorRequestAdmin(admin.ModelAdmin):
    list_display = ("created", "name", "vendor_needed", "event_date", "email")
    search_fields = ("name", "email", "description")
    

# Adding Testimonial 

from .models import Testimonial, TestimonialComment


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("name", "event_type", "created", "approved")
    list_editable = ("approved",)
    list_filter = ("approved",)


@admin.register(TestimonialComment)
class TestimonialCommentAdmin(admin.ModelAdmin):
    list_display = ("name", "testimonial", "created", "approved")
    list_editable = ("approved",)
    list_filter = ("approved",)

    
    

##################### LAST ADMIN PAGE #######################

# from django.contrib import admin

# from .models import Order


# @admin.register(Order)
# class OrderAdmin(admin.ModelAdmin):
#     list_display = ("reference", "name", "start_date", "end_date", "delivery_method",
#                     "payment_method", "total", "status", "created_at")
#     list_filter = ("status", "payment_method", "delivery_method")
#     search_fields = ("reference", "name", "email", "event_address")
#     readonly_fields = ("reference", "created_at")


# REPLACE THE CONTENTS OF Edenvent/admin.py WITH THIS
# from django.contrib import admin

# from .models import Order


# @admin.register(Order)
# class OrderAdmin(admin.ModelAdmin):
#     list_display = ("reference", "name", "email", "phone", "start_date", "end_date",
#                     "delivery_method", "status", "created_at")
#     list_filter = ("status", "delivery_method")
#     search_fields = ("reference", "name", "email", "event_address")
#     readonly_fields = ("reference", "created_at")
