
import hashlib
import json
import logging
import secrets
import time
import urllib.error
import urllib.request
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from .forms import ContactForm
from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from .models import Order

logger = logging.getLogger(__name__)

# ============================================================================
# 2. Put these settings near the top of views.py, under the imports.
#    CHANGE ALL THREE to your real details.
# ============================================================================
TAX_RATE = Decimal("0.0825")            # 8.25 %. Change to the sales tax rate that applies to you.
ZELLE_ID = "edenparadisedesign@gmail.com"  # the email or phone number registered with Zelle
CASHAPP_TAG = "$YourCashTag"            # your Cash App $cashtag
DAMAGE_WAIVER_RATE = Decimal("0.15")   # 15% of the item total, added to every order
#SHOW_PRICES_TO_CUSTOMERS = True   # False = only you see prices (admin). True = customers see them too.
SHOP_ADDRESS = "113 SW Glenwood Dr, Port St. Lucie, FL 34984"     # customers measure the miles from here
METHODS = {"pickup": "Customer Pick Up", "delivery": "Delivery", "ship": "Ship"}


# Pick-up / delivery fee by distance (in miles):
#   under 20 miles            -> $70
#   20 to 30 miles (inclusive) -> $110
#   over 30 miles             -> $150
LOCAL_MILES, MID_MILES = Decimal("20"), Decimal("30")
FEE_LOCAL, FEE_MID, FEE_FAR = Decimal("70"), Decimal("110"), Decimal("150")
MAX_MILES = Decimal("500")             # guards against typos
PICKUP_FEE = Decimal("0")     # fee when the customer picks the items up themselves (0 = free)

# Is sales tax charged on the damage waiver and on the delivery fee?
# True = yes, False = no. Ask your accountant which is right for you.
TAX_WAIVER = True
TAX_DELIVERY = True


ITEMS = [
     ####################### - FURNITURRE & SEATING - ############################
    {"name": "Chiavary Chairs", "category": "Furniture & Seating", "price": 5,
     "image": "Furniture & Seating/Chiavary Chairs.png", "desc": "Choose the Chair that fits your event.",
     "options": [
         {"name": "Gold Chiavari Chair", "price": 5, "image": "Furniture & Seating/Gold Chiavary.png", 
          "desc": "Elegant gold chairs with cushions."}, 
         {"name": "Silver Chiavari Chair", "price": 4, "image": "Furniture & Seating/Silver Chiavary.png", 
          "desc": "Elegant silver chairs with cushions."}]},
    
    {"name": "Round Folding Tables", "price": 15, "category": "Furniture & Seating",
     "image": "Furniture & Seating/Round Folding Tables.png", "desc": "60-inch round tables, seat 8 to 10 guests."},
    
    {"name": "Cocktail Folding Tables", "price": 10, "category": "Furniture & Seating", 
     "image": "Furniture & Seating/Cocktail Folding Tables.png"},
    
    {"name": "White Folding Chairs", "price": 2.5, "category": "Furniture & Seating", "image": "Furniture & Seating/White Folding Chairs.png"},
    {"name": "White Folding Tables", "price": 10, "category": "Furniture & Seating", "image": "Furniture & Seating/White Folding Tables.png"},
    
     ####################### - CENTERPIECES & CANDLE HOLDERS - ############################
    
    {"name": "Clear Tower Vase", "category": "Centerpieces & Candle Holders", "price": 5, 
     "image": "Centerpieces & Candle Holders/Clear Tower Vase.png"},
    
    {"name": "Glass Hurricane", "price": 6, "category": "Centerpieces & Candle Holders", 
     "image": "Centerpieces & Candle Holders/Glass Hurricane.png"},
    
    {"name": "Glass Tealight Candle Holder", "price": 0.25, "category": "Centerpieces & Candle Holders",
     "image": "Centerpieces & Candle Holders/Glass Tealight Candle Holder.png"},
    
    {"name": "High Clear Vase", "price": 5, "category": "Centerpieces & Candle Holders", 
     "image": "Centerpieces & Candle Holders/High Clear Vase.png"},
    
    {"name": "Taper Clear Candlestick Holders", "price": 2, "category": "Centerpieces & Candle Holders", 
     "image": "Centerpieces & Candle Holders/Taper Clear Candlestick Holders.png"},
    
    {"name": "Clear Tower Vase", "category": "Centerpieces & Candle Holders", "price": 5, 
     "image": "Centerpieces & Candle Holders/Clear Tower Vase.png",
     "options": [
         {"name": "Flat Bottom Lamp", "category": "Centerpieces & Candle Holders", "price": 5, 
          "image": "Centerpieces & Candle Holders/Clear Tower Vase.png"},
         ]},
    
    ####################### - TABLEWARE & DRINKWARE - ############################
    
    {"name": "Cream Buffet Plates", "category": "Tableware & Drinkware", "price": 1, "image": "Tableware & Drinkware/Cream Buffet Plates.png",
     "options":[
        {"name": "Oval Cream Buffet Plates", "price": 1, "image": "Tableware & Drinkware/Oval Cream Buffet Plates.png"},
        {"name": "Round Cream Buffet Plates", "price": 1, "image": "Tableware & Drinkware/Round Cream Buffet Plates.png"}]},
    
    {"name": "Drink Dispenser", "price": 15, "category": "Tableware & Drinkware", "image": "Tableware & Drinkware/Drink Dispenser.png",
     "options": [
         {"name": "Blue Drink Dispenser Glasses", "price": 15, "image": "Tableware & Drinkware/Blue Drink Dispenser Glasses.png"},
         {"name": "Pink Drink Dispenser Glasses", "price": 15, "image": "Tableware & Drinkware/Pink Drink Dispenser Glasses.png"}]},
    
    {"name": "Glass Beverage Dispenser with Metal Stand", "category": "Tableware & Drinkware", "price": 15,
     "image": "Tableware & Drinkware/Glass Beverage Dispenser with Metal Stand.png"},
    
     {"name": "Glass Bud Vase Set of 30", "category": "Tableware & Drinkware", "price": 20,
    "image": "Tableware & Drinkware/Glass Bud Vase Set of 30.png"},
     
    {"name": "Pink Glass Pitcher", "category": "Tableware & Drinkware", "price": 10, 
     "image": "Tableware & Drinkware/Pink Glass Pitcher.png"},
    
    {"name": "Plastic Wine Glasses", "price": 0.5, "category": "Tableware & Drinkware", 
     "image": "Tableware & Drinkware/Plastic Wine Glasses.png",
     "options": [
         {"name": "Blue Plastic Wine Glasses", "price": 0.5, "image": "Tableware & Drinkware/Blue Plastic Wine Glasses.png"},
         
         {"name": "Pink Plastic Wine Glasses", "price": 0.5, "image": "Tableware & Drinkware/Pink Plastic Wine Glasses.png"}]},
    
    {"name": "Round Beaded Charger Plate", "price": 0.5, "category": "Tableware & Drinkware", 
     "image": "Tableware & Drinkware/Round Beaded Charger Plate.png",
     "options": [
              {"name": "Gold Round Beaded Rim Plastic Charger Plate", "price": 0.5,
               "image": "Tableware & Drinkware/Gold Round Beaded Rim Plastic Charger Plate.png"},
              {"name": "Silver Round Beaded Rim Plastic Charger Plate", "price": 0.5, 
               "image": "Tableware & Drinkware/Silver Round Beaded Rim Plastic Charger Plate.png"}]},
    
    {"name": "Vardagendlass", "category": "Tableware & Drinkware", "price": 0.7, "image": "Tableware & Drinkware/Vardagendlass.png"},
    {"name": "Champagne Flute", "price": 0.89, "category": "Tableware & Drinkware", "image": "Tableware & Drinkware/Champagne Flute.png"},
    {"name": "Water Goblet", "category": "Tableware & Drinkware", "price": 0.89, "image": "Tableware & Drinkware/Water Goblet.png"},
    
     # {"name": "Event Tent 20x20", "price": 275.00, "unit": "per event",
        #  "image": "tent.svg", "desc": "Weatherproof tent with setup and takedown."},
        # {"name": "Floral Centerpieces", "price": 45.00, "unit": "each",
        #  "image": "centerpiece.svg", "desc": "Fresh seasonal flowers in a custom vase."},
        # {"name": "Balloon Arch", "price": 180.00, "unit": "per arch",
        #  "image": "arch.svg", "desc": "Custom colors to match your theme."},
        # {"name": "String Lights Package", "price": 120.00, "unit": "per package",
        #  "image": "lights.svg", "desc": "Warm ambient lighting for up to 50 ft."},
        # {"name": "Sound System & DJ", "price": 450.00, "unit": "up to 4 hours",
        #  "image": "sound.svg", "desc": "Speakers, microphone and a professional DJ."},
        # {"name": "Photo Backdrop", "price": 95.00, "unit": "per event",
        #  "image": "backdrop.svg", "desc": "Styled backdrop for guest photos."},
    ]

CATEGORY_ORDER = [
    "Furniture & Seating",
    "Tableware & Drinkware",
    "Centerpieces & Candle Holders",
]

# Create your views here.

def about(request):
    return render(request, 'Edenvent/about.html')

def builders(request):
    return render(request, 'Edenvent/builders.html')

def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            first_name = form.cleaned_data['name'].split()[0]
            messages.success(
                request,
                f"Thank you, {first_name}! We received your message and will reply within one business day.",   
            )
            return redirect('contact')
    else:
        form = ContactForm()
    return render(request, 'Edenvent/contact.html', {'form': form})

def faqs(request):
    return render(request, 'Edenvent/faqs.html')

def home(request):
    return render(request, 'Edenvent/home.html')

def pricing(request):
    return render(request, 'Edenvent/pricing.html')

def testimonial(request):
    return render(request, 'Edenvent/testimonial.html')

CATEGORY_IMAGES = {
    "Furniture & Seating": "Furniture & Seating/furniture-seating.png",
    "Tableware & Drinkware": "Tableware & Drinkware/tableware-drinkware.png",
    "Centerpieces & Candle Holders": "Centerpieces & Candle Holders/centerpieces-candle-holders.png",
}

#  C. REPLACING 3-line loop that makes slugs ("for _item in ITEMS: ...")
#     with this one. It also prepares the "options" (styles) of each item.
# ============================================================================
for _item in ITEMS:
    _item["slug"] = slugify(_item["name"])
    _item["category_slug"] = slugify(_item["category"])
    _item["options"] = _item.get("options", [])      # [] = item has only one kind
    for _opt in _item["options"]:
        _opt["slug"] = slugify(_opt["name"])
        _opt.setdefault("image", _item["image"])      # style picture (falls back to item picture)
        _opt.setdefault("desc", _item.get("desc", ""))
        _opt.setdefault("price", _item.get("price", 0))
        _opt.setdefault("unit", _item.get("unit", ""))
        

def _categories():
    """One entry per category, in CATEGORY_ORDER order, with its picture from CATEGORY_IMAGES."""
    order = {name: n for n, name in enumerate(CATEGORY_ORDER)}
    found = {}
    for item in ITEMS:
        cat = found.setdefault(item["category"], {
            "name": item["category"],
            "slug": item["category_slug"],
            "image": CATEGORY_IMAGES.get(item["category"], item["image"]),
            "count": 0,
        })
        cat["count"] += 1
    return sorted(found.values(), key=lambda c: order.get(c["name"], 999))

def _other_categories(slug):
    """Every category excepth the one with this slug."""
    return [c for c in _categories() if c["slug"] != slug]

def _find_item(slug):
    for item in ITEMS:
        if item["slug"] == slug:
            return item
    raise Http404("Item not found")


def _label(stamp):
    """'2026-11-21 10:00' -> 'Sat, Nov 21, 2026 at 10:00 AM'"""
    return datetime.strptime(stamp, "%Y-%m-%d %H:%M").strftime("%a, %b %d, %Y at %I:%M %p")


def services(request):
    """Services page: shows categories only."""
    return render(request, "Edenvent/services.html", {"categories": _categories()})


def category(request, slug):
    """One category: shows only the items in it."""
    cat = next((c for c in _categories() if c["slug"] == slug), None)
    if cat is None:
        raise Http404("Category not found")
    items = [i for i in ITEMS if i["category_slug"] == slug]
    return render(request, "Edenvent/category.html", 
                  {"category": cat, "items": items, "other_categories": _other_categories(slug)})


@require_POST

# ============================================================================
# 3. Every item in ITEMS now needs a "price" (a number), for example:
#    {"name": "Chiavary Chairs", "category": "Furniture & Seating", "price": 4.50, ...}
#    Prices are NOT shown while browsing. They only appear at checkout.
#
# 4. Paste everything below at the bottom of views.py.
# ============================================================================

def _new_reference():
    while True:
        reference = "EP-" + secrets.token_hex(4).upper()
        if not Order.objects.filter(reference=reference).exists():
            return reference


# ============================================================================
#  D. DELETE these old functions from views.py:
#       item_detail, cart, _cart_lines, _totals, checkout, order_detail
#     (keep _find_item, _label, _categories, services, category, cart_remove,
#      _new_reference). Then paste everything below at the bottom.
# ============================================================================


def item_detail(request, slug):
    """One item. If it has several styles, first ask which one. Then: quantity + Add to Order."""
    item = _find_item(slug)
    option = _style_of(item, request.GET.get("option", ""))
    others = _other_categories(item["category_slug"])

    if item["options"] and option is None:
        return render(request, "Edenvent/item_options.html",
                      {"item": item, "options": item["options"], "other_categories": others})

    product = option or item
    option_slug = option["slug"] if option else ""
    values = {"qty": "1"}
    errors = []

    if request.method == "POST":
        values["qty"] = request.POST.get("qty", "").strip()
        qty = 0
        try:
            qty = int(values["qty"])
            if not 1 <= qty <= 1000:
                raise ValueError
        except ValueError:
            errors.append("Please enter a quantity of at least 1.")

        if not errors:
            cart_items = request.session.get("cart", [])
            for entry in cart_items:
                if entry["slug"] == item["slug"] and entry.get("option", "") == option_slug:
                    entry["qty"] = min(entry["qty"] + qty, 1000)   # same item again: add to the quantity
                    break
            else:
                cart_items.append({"slug": item["slug"], "option": option_slug, "qty": qty})
            request.session["cart"] = cart_items
            messages.success(request, f"Added {qty} x {product['name']} to your order.")
            return redirect("cart")

    return render(request, "Edenvent/item.html",
                  {"item": item, "product": product, "option": option_slug,
                   "values": values, "errors": errors, "other_categories": others})



# ---- the order "draft": what the customer has typed in steps 1 and 2 (kept in the session) ----

STEP1_FIELDS = ("start_date", "start_time", "end_date", "end_time",
                "first_name", "last_name", "email", "phone", "notes")
STEP2_FIELDS = ("method", "event_address", "delivery_notes")


def _draft(request):
    draft = {"start_date": "", "start_time": "10:00", "end_date": "", "end_time": "16:00",
             "first_name": "", "last_name": "", "email": "", "phone": "", "notes": "",
             "method": "pickup", "event_address": "", "delivery_notes": ""}
    draft.update(request.session.get("order_draft", {}))
    return draft


def _save_draft(request, **changes):
    draft = _draft(request)
    draft.update(changes)
    request.session["order_draft"] = draft
    return draft


def _step1_errors(d):
    errors = []
    start = end = None
    try:
        start = datetime.strptime(d["start_date"] + " " + d["start_time"], "%Y-%m-%d %H:%M")
        end = datetime.strptime(d["end_date"] + " " + d["end_time"], "%Y-%m-%d %H:%M")
    except ValueError:
        errors.append("Please choose the order start and end date and time.")
    if start and end:
        if start.date() < date.today():
            errors.append("The start date can't be in the past.")
        if end <= start:
            errors.append("The order end must be after the order start.")
    if not d["first_name"] or not d["last_name"]:
        errors.append("Please enter your first and last name.")
    try:
        validate_email(d["email"])
    except ValidationError:
        errors.append("Please enter a valid email address.")
    return errors


def _day(stamp):
    """'2026-11-30' -> 'Nov 30, 2026' (no zero in front of the day)"""
    when = datetime.strptime(stamp, "%Y-%m-%d")
    return f"{when.strftime('%b')} {when.day}, {when.year}"


# ---------------------------------------------------------------- STEP 1: Order

def cart(request):
    """Step 1 - Order: dates, contact details, quantities. Add more items, remove items."""
    cart_items = request.session.get("cart", [])
    d = _draft(request)
    errors = []

    if request.method == "POST":
        # quantities
        for index, entry in enumerate(cart_items):
            raw = request.POST.get(f"qty_{index}")
            if raw is None:
                continue
            try:
                qty = int(raw)
                if not 1 <= qty <= 1000:
                    raise ValueError
                entry["qty"] = qty
            except ValueError:
                errors.append("Quantities must be a number from 1 to 1000.")
                break
        request.session["cart"] = cart_items
        d = _save_draft(request, **{key: request.POST.get(key, "").strip() for key in STEP1_FIELDS})

        action = request.POST.get("action", "")
        if action.startswith("remove-"):
            try:
                index = int(action[len("remove-"):])
                if 0 <= index < len(cart_items):
                    cart_items.pop(index)
                    request.session["cart"] = cart_items
            except ValueError:
                pass
            return redirect("cart")
        if action == "add-more":
            return redirect("services")
        if action == "continue":
            if not cart_items:
                errors.append("Your order is empty. Please add at least one item.")
            errors += _step1_errors(d)
            if not errors:
                return redirect("delivery")

    return render(request, "Edenvent/cart.html", {
        "step": 1, "lines": _cart_lines(request), "d": d, "errors": errors,
        "today": date.today().isoformat(), "categories": _categories(),
    })


def _cart_lines(request):
    """The items in the order, with prices (prices are shown to customers only if SHOW_PRICES_TO_CUSTOMERS is True)."""
    lines = []
    for index, entry in enumerate(request.session.get("cart", [])):
        try:
            item = _find_item(entry["slug"])
            option_slug = entry.get("option", "")
            option = _style_of(item, option_slug)
        except Http404:
            continue  # the item or style was removed from ITEMS since it was added
        product = option or item
        raw_price = product.get("price")
        unit_price = Decimal(str(raw_price)) if raw_price not in (None, "") else None
        lines.append({
            "index": index,
            "item": item,
            "option": option_slug,
            "name": product["name"],
            "image": product["image"],
            "qty": entry["qty"],
            "unit_price": unit_price,                       # None = no price set for this item
            "line_total": unit_price * entry["qty"] if unit_price is not None else None,
        })
    return lines

# ---------------------------------------------------------------- STEP 2: Checkout
# def checkout(request):
#     """Step 3 - Review & Submit. Saves the order and shows the order number."""
#     lines = _cart_lines(request)
#     d = _draft(request)
#     if not lines or _step1_errors(d) or d["method"] not in METHODS:
#         return redirect("cart")
#     needs_address = d["method"] in ("delivery", "ship")
#     if needs_address and len(d["event_address"]) < 8:
#         return redirect("delivery")

#     prices = _price_summary(lines)

#     if request.method == "POST":
#         start = datetime.strptime(d["start_date"] + " " + d["start_time"], "%Y-%m-%d %H:%M")
#         end = datetime.strptime(d["end_date"] + " " + d["end_time"], "%Y-%m-%d %H:%M")
#         order = Order.objects.create(
#             reference=_new_reference(),
#             name=f"{d['first_name']} {d['last_name']}",
#             email=d["email"],
#             phone=d["phone"],
#             notes=d["notes"],
#             start_date=start.date(), start_time=start.time(),
#             end_date=end.date(), end_time=end.time(),
#             delivery_method=d["method"],
#             event_address=d["event_address"] if needs_address else "",
#             delivery_notes=d["delivery_notes"],
#             lines=[{
#                 "name": line["name"],
#                 "qty": line["qty"],
#                 "unit_price": f"{line['unit_price']:.2f}" if line["unit_price"] is not None else "",
#                 "line_total": f"{line['line_total']:.2f}" if line["line_total"] is not None else "",
#             } for line in lines],
#             items_total=prices["items_total"],
#             waiver_rate=DAMAGE_WAIVER_RATE,
#             damage_waiver=prices["waiver"],
#             tax_rate=TAX_RATE,
#             tax=prices["tax"],
#             subtotal=prices["subtotal"],
#         )
#         request.session["cart"] = []
#         request.session.pop("order_draft", None)
#         _email_customer(order)          # the thank-you email (the order is already saved)
#         return redirect("order", reference=order.reference)

#     return render(request, "Edenvent/checkout.html", {
#         "step": 3, "lines": lines, "d": d,
#         "show_prices": SHOW_PRICES_TO_CUSTOMERS, "p": prices,
#         "waiver_percent": format((DAMAGE_WAIVER_RATE * 100).normalize(), "f"),
#         "tax_percent": format((TAX_RATE * 100).normalize(), "f"),
#         "method_label": METHODS[d["method"]],
#         "needs_address": needs_address,
#         "date_range": f"{_day(d['start_date'])} – {_day(d['end_date'])}",
#         "start_label": _label(d["start_date"] + " " + d["start_time"]),
#         "end_label": _label(d["end_date"] + " " + d["end_time"]),
#     })


# ---------------------------------------------------------------- STEP 2: Delivery

# def delivery(request):
#     """Step 2 - Delivery: Ship, Delivery or Pick Up, plus notes."""
#     if not _cart_lines(request) or _step1_errors(_draft(request)):
#         return redirect("cart")

#     d = _draft(request)
#     errors = []

#     if request.method == "POST":
#         d = _save_draft(request, **{key: request.POST.get(key, "").strip() for key in STEP2_FIELDS})
#         if d["method"] not in METHODS:
#             errors.append("Please choose how you would like to receive your items.")
#         elif d["method"] in ("delivery", "ship") and len(d["event_address"]) < 8:
#             errors.append("Please enter the address for your " + METHODS[d["method"]].lower() + ".")
#         if not errors:
#             return redirect("checkout")

#     return render(request, "Edenvent/delivery.html", {"step": 2, "d": d, "errors": errors})

def _price_summary(lines):
    """Items total + 15% damage waiver + sales tax on (items + waiver) = total owed."""
    cent = Decimal("0.01")
    items_total = sum((line["line_total"] for line in lines if line["line_total"] is not None),
                      Decimal("0")).quantize(cent, rounding=ROUND_HALF_UP)
    waiver = (items_total * DAMAGE_WAIVER_RATE).quantize(cent, rounding=ROUND_HALF_UP)
    tax = ((items_total + waiver) * TAX_RATE).quantize(cent, rounding=ROUND_HALF_UP)
    return {"items_total": items_total, "waiver": waiver, "tax": tax,
            "total": items_total + waiver + tax}


# ---------------------------------------------------------------- STEP 3: Review & Submit

def _email_customer(order):
    """Send the thank-you email. If the email cannot be sent, the order is still saved
    and the customer still sees the Order received page (the problem is logged)."""
    try:
        send_mail(
            subject=f"Your order with Eden Paradise Events ({order.reference})",
            message="Thank you for submitting your order with us.",
            from_email=None,                 # uses DEFAULT_FROM_EMAIL from settings.py
            recipient_list=[order.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Could not send the order email for %s", order.reference)

# def order_detail(request, reference):
#     """'Order received' page with the order number."""
#     order = get_object_or_404(Order, reference=reference)
#     has_dates = bool(order.start_date and order.end_date)   # older test orders have none
#     return render(request, "Edenvent/order.html", {
#         "order": order,
#         "show_prices": SHOW_PRICES_TO_CUSTOMERS,
#         "waiver_percent": format((order.waiver_rate * 100).normalize(), "f"),
#         "tax_percent": format((order.tax_rate * 100).normalize(), "f"),
#         "method_label": METHODS.get(order.delivery_method, "Customer Pick Up"),
#         "needs_address": order.delivery_method in ("delivery", "ship"),
#         "has_dates": has_dates,
#         "date_range": f"{_day(str(order.start_date))} – {_day(str(order.end_date))}" if has_dates else "",
#         "start_label": _label(f"{order.start_date} {order.start_time:%H:%M}") if has_dates else "",
#         "end_label": _label(f"{order.end_date} {order.end_time:%H:%M}") if has_dates else "",
#     })


def _style_of(item, option_slug):
    """The chosen style (option) of an item, or None. Raises Http404 for an unknown style."""
    if not option_slug:
        return None
    for option in item["options"]:
        if option["slug"] == option_slug:
            return option
    raise Http404("Style not found")


CENT = Decimal("0.01")
ROUTES_URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
METERS_PER_MILE = Decimal("1609.344")


def _money(amount):
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _totals(lines, delivery=None):
    """Item total + 15% damage waiver = subtotal. Then delivery, sales tax, total.
    `delivery` is None until the customer has entered their miles."""
    items_total = _money(sum((line["line_total"] for line in lines), Decimal("0")))
    waiver = _money(items_total * DAMAGE_WAIVER_RATE)
    subtotal = items_total + waiver

    taxable = items_total
    if TAX_WAIVER:
        taxable += waiver
    if delivery is not None and TAX_DELIVERY:
        taxable += delivery
    tax = _money(taxable * TAX_RATE)

    total = subtotal + (delivery or Decimal("0")) + tax
    return {"items_total": items_total, "waiver": waiver, "subtotal": subtotal,
            "delivery": delivery, "tax": tax, "total": total}


def _new_reference():
    while True:
        reference = "EP-" + secrets.token_hex(4).upper()
        if not Order.objects.filter(reference=reference).exists():
            return reference

def _checkout_reference(request):
    """The order number is made when the checkout page opens, so the customer can put it in
    the Zelle / Cash App note before paying."""
    reference = request.session.get("checkout_ref")
    if not reference or Order.objects.filter(reference=reference).exists():
        reference = _new_reference()
        request.session["checkout_ref"] = reference
    return reference



################################## OLD CODES ##################################

# ------------------------------------------------------1 Google
# class DistanceError(Exception):
#     """A problem we can show to the customer in plain words."""


# def _route_meters(origin, destination):
#     """Driving distance in meters from origin to destination, using Google's Routes API."""
#     if not GOOGLE_MAPS_API_KEY or GOOGLE_MAPS_API_KEY.startswith("PASTE_"):
#         logger.error("GOOGLE_MAPS_API_KEY is not set in views.py")
#         raise DistanceError("Automatic distance is not set up yet. Please contact us to place your order.")

#     body = json.dumps({
#         "origins": [{"waypoint": {"address": origin}}],
#         "destinations": [{"waypoint": {"address": destination}}],
#         "travelMode": "DRIVE",
#     }).encode("utf-8")
#     request = urllib.request.Request(ROUTES_URL, data=body, method="POST", headers={
#         "Content-Type": "application/json",
#         "X-Goog-Api-Key": GOOGLE_MAPS_API_KEY,
#         "X-Goog-FieldMask": "originIndex,destinationIndex,distanceMeters,status,condition",
#     })
#     try:
#         with urllib.request.urlopen(request, timeout=8) as response:
#             data = json.load(response)
#     except urllib.error.HTTPError as error:
#         logger.error("Routes API error %s: %s", error.code, error.read()[:500])
#         if error.code == 400:
#             raise DistanceError("We couldn't find that address. Please include the street, city, state and ZIP.")
#         raise DistanceError("We couldn't check the distance right now. Please try again in a moment.")
#     except (urllib.error.URLError, TimeoutError, ValueError) as error:
#         logger.error("Routes API request failed: %r", error)
#         raise DistanceError("We couldn't check the distance right now. Please try again in a moment.")

#     for element in (data if isinstance(data, list) else [data]):
#         if element.get("condition") == "ROUTE_EXISTS" and "distanceMeters" in element:
#             return element["distanceMeters"]
#     raise DistanceError("We couldn't find a driving route to that address. Please include the street, city, state and ZIP.")


# def _driving_miles(address, request):
#     """Driving miles (one decimal) from SHOP_ADDRESS to the address. Repeated addresses are
#     remembered for a day, and each visitor is limited to 30 new lookups an hour."""
#     clean = " ".join(address.lower().split())
#     key = "miles:" + hashlib.sha1(clean.encode("utf-8")).hexdigest()
#     cached = cache.get(key)
#     if cached is not None:
#         return Decimal(cached)

#     now = time.time()
#     recent = [stamp for stamp in request.session.get("lookups", []) if stamp > now - 3600]
#     if len(recent) >= 30:
#         raise DistanceError("Too many address checks. Please wait a few minutes and try again.")
#     recent.append(now)
#     request.session["lookups"] = recent

#     meters = _route_meters(SHOP_ADDRESS, address)
#     miles = (Decimal(str(meters)) / METERS_PER_MILE).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
#     cache.set(key, str(miles), 60 * 60 * 24)
#     return miles


# def distance(request):
#     """Called by the checkout page as soon as the customer has typed the event address."""
#     address = request.GET.get("address", "").strip()
#     if len(address) < 8:
#         return JsonResponse({"ok": False, "error": ""})
#     try:
#         miles = _driving_miles(address, request)
#     except DistanceError as error:
#         return JsonResponse({"ok": False, "error": str(error)})
#     return JsonResponse({"ok": True, "miles": str(miles),
#                          "fee_cents": int(delivery_fee_for(miles) * 100)})


# def delivery_fee_for(miles):
#     if miles < LOCAL_MILES:
#         return FEE_LOCAL
#     if miles <= MID_MILES:
#         return FEE_MID
#     return FEE_FAR


# def _parse_miles(text):
#     try:
#         miles = Decimal(text)
#     except InvalidOperation:
#         return None
#     if not miles.is_finite() or miles < 0 or miles > MAX_MILES:
#         return None
#     return miles

# ---------------------------------------------------------------- STEP 2: Delivery


# def _cart_lines(request):
#     """The items in the order, with prices (Decimal = exact money)."""
#     lines = []
#     for index, entry in enumerate(request.session.get("cart", [])):
#         try:
#             item = _find_item(entry["slug"])
#             option_slug = entry.get("option", "")
#             option = _style_of(item, option_slug)
#         except Http404:
#             continue  # the item or style was removed from ITEMS since it was added
#         product = option or item
#         unit_price = Decimal(str(product.get("price", 0)))
#         lines.append({
#             "index": index,
#             "item": item,
#             "option": option_slug,
#             "name": product["name"],
#             "image": product["image"],
#             "qty": entry["qty"],
#             "unit_price": unit_price,
#             "line_total": unit_price * entry["qty"],
#         })
#     return lines

# METHODS = {"pickup": "Customer Pick Up", "delivery": "Delivery", "ship": "Ship"}


# def _cart_lines(request):
#     """The items in the order (no prices)."""
#     lines = []
#     for index, entry in enumerate(request.session.get("cart", [])):
#         try:
#             item = _find_item(entry["slug"])
#             option_slug = entry.get("option", "")
#             option = _style_of(item, option_slug)
#         except Http404:
#             continue  # the item or style was removed from ITEMS since it was added
#         product = option or item
#         lines.append({
#             "index": index,
#             "item": item,
#             "option": option_slug,
#             "name": product["name"],
#             "image": product["image"],
#             "qty": entry["qty"],
#         })
#     return lines

# def delivery(request):
#     """Step 2 - Delivery: customer pick up, or delivery to the event address."""
#     if not _cart_lines(request) or _step1_errors(_draft(request)):
#         return redirect("cart")

#     d = _draft(request)
#     errors = []

#     if request.method == "POST":
#         d = _save_draft(request, **{key: request.POST.get(key, "").strip() for key in STEP2_FIELDS})
#         if d["method"] not in ("pickup", "delivery"):
#             errors.append("Please choose how you would like to receive your items.")
#         elif d["method"] == "delivery":
#             if len(d["event_address"]) < 8:
#                 errors.append("Please enter the address of your event.")
#             else:
#                 try:
#                     _driving_miles(d["event_address"], request)
#                 except DistanceError as error:
#                     errors.append(str(error))
#         if not errors:
#             return redirect("checkout")

#     return render(request, "Edenvent/delivery.html", {
#         "step": 2, "d": d, "errors": errors, "shop_address": SHOP_ADDRESS,
#     })


# def checkout(request):
#     """Step 3 - Review & Submit: everything with prices, then Zelle / Cash App, then Submit."""
#     lines = _cart_lines(request)
#     d = _draft(request)
#     if not lines or _step1_errors(d):
#         return redirect("cart")

#     if d["method"] == "delivery":
#         try:
#             miles = _driving_miles(d["event_address"], request)
#         except DistanceError as error:
#             messages.error(request, str(error))
#             return redirect("delivery")
#         fee = delivery_fee_for(miles)
#     else:
#         miles, fee = Decimal("0"), PICKUP_FEE

#     t = _totals(lines, fee)
#     reference = _checkout_reference(request)
#     payment_method = "zelle"
#     errors = []

#     if request.method == "POST":
#         payment_method = request.POST.get("payment_method", "")
#         if payment_method not in ("zelle", "cashapp"):
#             errors.append("Please choose Zelle or Cash App.")
#         if not errors:
#             start = datetime.strptime(d["start_date"] + " " + d["start_time"], "%Y-%m-%d %H:%M")
#             end = datetime.strptime(d["end_date"] + " " + d["end_time"], "%Y-%m-%d %H:%M")
#             order = Order.objects.create(
#                 reference=reference,
#                 name=f"{d['first_name']} {d['last_name']}",
#                 email=d["email"],
#                 phone=d["phone"],
#                 notes=d["notes"],
#                 start_date=start.date(), start_time=start.time(),
#                 end_date=end.date(), end_time=end.time(),
#                 delivery_method=d["method"],
#                 event_address=d["event_address"] if d["method"] == "delivery" else "",
#                 delivery_notes=d["delivery_notes"],
#                 miles=miles,
#                 payment_method=payment_method,
#                 lines=[{
#                     "name": line["name"],
#                     "qty": line["qty"],
#                     "unit_price": f"{line['unit_price']:.2f}",
#                     "line_total": f"{line['line_total']:.2f}",
#                 } for line in lines],
#                 items_total=t["items_total"],
#                 waiver_rate=DAMAGE_WAIVER_RATE,
#                 damage_waiver=t["waiver"],
#                 subtotal=t["subtotal"],
#                 delivery_fee=t["delivery"],
#                 tax_rate=TAX_RATE,
#                 tax=t["tax"],
#                 total=t["total"],
#             )
#             request.session["cart"] = []
#             request.session.pop("order_draft", None)
#             request.session.pop("checkout_ref", None)
#             return redirect("order", reference=order.reference)

#     start_stamp = d["start_date"] + " " + d["start_time"]
#     end_stamp = d["end_date"] + " " + d["end_time"]
#     return render(request, "Edenvent/checkout.html", {
#         "step": 3, "lines": lines, "t": t, "d": d, "errors": errors,
#         "is_delivery": d["method"] == "delivery",
#         "miles": miles,
#         "date_range": f"{_day(d['start_date'])} – {_day(d['end_date'])}",
#         "start_label": _label(start_stamp),
#         "end_label": _label(end_stamp),
#         "reference": reference,
#         "payment_method": payment_method,
#         "tax_percent": format((TAX_RATE * 100).normalize(), "f"),
#         "waiver_percent": format((DAMAGE_WAIVER_RATE * 100).normalize(), "f"),
#         "zelle_id": ZELLE_ID,
#         "cashapp_tag": "$" + CASHAPP_TAG.lstrip("$"),
#         "cashapp_url": f"https://cash.app/${CASHAPP_TAG.lstrip('$')}/{t['total']}",
#     })


# def checkout(request):
#     """Step 3 - Review & Submit. Saves the order and shows the order number."""
#     lines = _cart_lines(request)
#     d = _draft(request)
#     if not lines or _step1_errors(d) or d["method"] not in METHODS:
#         return redirect("cart")
#     needs_address = d["method"] in ("delivery", "ship")
#     if needs_address and len(d["event_address"]) < 8:
#         return redirect("delivery")

#     if request.method == "POST":
#         start = datetime.strptime(d["start_date"] + " " + d["start_time"], "%Y-%m-%d %H:%M")
#         end = datetime.strptime(d["end_date"] + " " + d["end_time"], "%Y-%m-%d %H:%M")
#         order = Order.objects.create(
#             reference=_new_reference(),
#             name=f"{d['first_name']} {d['last_name']}",
#             email=d["email"],
#             phone=d["phone"],
#             notes=d["notes"],
#             start_date=start.date(), start_time=start.time(),
#             end_date=end.date(), end_time=end.time(),
#             delivery_method=d["method"],
#             event_address=d["event_address"] if needs_address else "",
#             delivery_notes=d["delivery_notes"],
#             lines=[{"name": line["name"], "qty": line["qty"]} for line in lines],
#         )
#         request.session["cart"] = []
#         request.session.pop("order_draft", None)
#         return redirect("order", reference=order.reference)

#     return render(request, "Edenvent/checkout.html", {
#         "step": 3, "lines": lines, "d": d,
#         "method_label": METHODS[d["method"]],
#         "needs_address": needs_address,
#         "date_range": f"{_day(d['start_date'])} – {_day(d['end_date'])}",
#         "start_label": _label(d["start_date"] + " " + d["start_time"]),
#         "end_label": _label(d["end_date"] + " " + d["end_time"]),
#     })


# def order_detail(request, reference):
#     """'Order received' page with the order number."""
#     order = get_object_or_404(Order, reference=reference)
#     has_dates = bool(order.start_date and order.end_date)   # older test orders have none
#     return render(request, "Edenvent/order.html", {
#         "order": order,
#         "is_delivery": order.delivery_method == "delivery",
#         "has_dates": has_dates,
#         "date_range": f"{_day(str(order.start_date))} \u2013 {_day(str(order.end_date))}" if has_dates else "",
#         "start_label": _label(f"{order.start_date} {order.start_time:%H:%M}") if has_dates else "",
#         "end_label": _label(f"{order.end_date} {order.end_time:%H:%M}") if has_dates else "",
#         "tax_percent": format((order.tax_rate * 100).normalize(), "f"),
#         "waiver_percent": format((order.waiver_rate * 100).normalize(), "f"),
#     })

# def checkout(request):
#     """Step 3 - Review & Submit. Saves the order and shows the order number."""
#     lines = _cart_lines(request)
#     d = _draft(request)
#     if not lines or _step1_errors(d) or d["method"] not in METHODS:
#         return redirect("cart")
#     needs_address = d["method"] in ("delivery", "ship")
#     if needs_address and len(d["event_address"]) < 8:
#         return redirect("delivery")

#     if request.method == "POST":
#         start = datetime.strptime(d["start_date"] + " " + d["start_time"], "%Y-%m-%d %H:%M")
#         end = datetime.strptime(d["end_date"] + " " + d["end_time"], "%Y-%m-%d %H:%M")
#         order = Order.objects.create(
#             reference=_new_reference(),
#             name=f"{d['first_name']} {d['last_name']}",
#             email=d["email"],
#             phone=d["phone"],
#             notes=d["notes"],
#             start_date=start.date(), start_time=start.time(),
#             end_date=end.date(), end_time=end.time(),
#             delivery_method=d["method"],
#             event_address=d["event_address"] if needs_address else "",
#             delivery_notes=d["delivery_notes"],
#             lines=[{"name": line["name"], "qty": line["qty"]} for line in lines],
#         )
#         request.session["cart"] = []
#         request.session.pop("order_draft", None)
#         _email_customer(order)          # the thank-you email (the order is already saved)
#         return redirect("order", reference=order.reference)

#     return render(request, "Edenvent/checkout.html", {
#         "step": 3, "lines": lines, "d": d,
#         "method_label": METHODS[d["method"]],
#         "needs_address": needs_address,
#         "date_range": f"{_day(d['start_date'])} – {_day(d['end_date'])}",
#         "start_label": _label(d["start_date"] + " " + d["start_time"]),
#         "end_label": _label(d["end_date"] + " " + d["end_time"]),
#     })


# def order_detail(request, reference):
#     """'Order received' page with the order number."""
#     order = get_object_or_404(Order, reference=reference)
#     has_dates = bool(order.start_date and order.end_date)   # older test orders have none
#     return render(request, "Edenvent/order.html", {
#         "order": order,
#         "method_label": METHODS.get(order.delivery_method, "Customer Pick Up"),
#         "needs_address": order.delivery_method in ("delivery", "ship"),
#         "has_dates": has_dates,
#         "date_range": f"{_day(str(order.start_date))} – {_day(str(order.end_date))}" if has_dates else "",
#         "start_label": _label(f"{order.start_date} {order.start_time:%H:%M}") if has_dates else "",
#         "end_label": _label(f"{order.end_date} {order.end_time:%H:%M}") if has_dates else "",
#     })
