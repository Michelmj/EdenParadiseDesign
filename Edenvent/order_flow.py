"""
EDEN PARADISE EVENTS - the whole ordering flow in ONE file.

  Order  >  Delivery  >  Review & Submit  >  Order received (+ thank-you email)
  Prices are saved for YOU (admin). Customers see no prices unless you switch it on below.

Put this file next to views.py (Edenvent/order_flow.py).  It reads your price list (ITEMS) from
views.py, so you do NOT need any of the old cart / delivery / checkout / order functions in views.py
any more. They are simply ignored (urls.py no longer points at them), so nothing needs deleting.
"""
import logging, json, os
import secrets, urllib.request
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from django.core import signing
from django.urls import reverse
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify

from . import views as _site
from .models import Order

logger = logging.getLogger(__name__)

# =============================================================================
# SETTINGS  (the only lines you may want to change)
# =============================================================================
SHOW_PRICES_TO_CUSTOMERS = True     # True = customers see prices, the waiver, tax and subtotal
DAMAGE_WAIVER_RATE = Decimal("0.15")   # 15 % of the items total
TAX_RATE = Decimal("0.0825")           # 8.25 %  <-- CHANGE to the sales tax rate that applies to you
AFTER_ADD_GO_TO_CART = False           # False = after "Add to Order" stay on the category page
                                       #         (the cart icon shows the item was added)
                                       # True  = jump straight to the order page
OWNER_EMAIL = "edenparadisedesign@gmail.com"                                       

# =============================================================================
# Your price list, read from views.py
# =============================================================================
ITEMS = _site.ITEMS
CATEGORY_ORDER = getattr(_site, "CATEGORY_ORDER", [])
CATEGORY_IMAGES = getattr(_site, "CATEGORY_IMAGES", {})

for _item in ITEMS:                      # safe to run even if views.py already did this
    _item["slug"] = _item.get("slug") or slugify(_item["name"])
    _item["category_slug"] = _item.get("category_slug") or slugify(_item["category"])
    _item["options"] = _item.get("options", [])
    for _opt in _item["options"]:
        _opt["slug"] = _opt.get("slug") or slugify(_opt["name"])
        _opt.setdefault("image", _item["image"])
        _opt.setdefault("desc", _item.get("desc", ""))
        _opt.setdefault("price", _item.get("price", 0))
        _opt.setdefault("unit", _item.get("unit", ""))

METHODS = {"pickup": "Customer Pick Up", "delivery": "Delivery", "ship": "Ship"}

STEP1_FIELDS = ("start_date", "start_time", "end_date", "end_time",
                "first_name", "last_name", "email", "phone", "notes")
STEP2_FIELDS = ("method", "event_address", "delivery_notes")


# =============================================================================
# Small helpers
# =============================================================================
def _categories():
    order = {name: n for n, name in enumerate(CATEGORY_ORDER)}
    found = {}
    for item in ITEMS:
        cat = found.setdefault(item["category"], {
            "name": item["category"], "slug": item["category_slug"],
            "image": CATEGORY_IMAGES.get(item["category"], item["image"]), "count": 0})
        cat["count"] += 1
    return sorted(found.values(), key=lambda c: order.get(c["name"], 999))


def _other_categories(slug):
    return [c for c in _categories() if c["slug"] != slug]


def _find_item(slug):
    for item in ITEMS:
        if item["slug"] == slug:
            return item
    raise Http404("Item not found")


def _style_of(item, option_slug):
    if not option_slug:
        return None
    for option in item["options"]:
        if option["slug"] == option_slug:
            return option
    raise Http404("Style not found")


def _label(stamp):
    return datetime.strptime(stamp, "%Y-%m-%d %H:%M").strftime("%a, %b %d, %Y at %I:%M %p")


def _day(stamp):
    when = datetime.strptime(stamp, "%Y-%m-%d")
    return f"{when.strftime('%b')} {when.day}, {when.year}"


def _new_reference():
    while True:
        reference = "EP-" + secrets.token_hex(4).upper()
        if not Order.objects.filter(reference=reference).exists():
            return reference


def _price_summary(lines):
    """Items total + 15% damage waiver + sales tax on (items + waiver) = SUBTOTAL (the amount owed)."""
    cent = Decimal("0.01")
    items_total = sum((l["line_total"] for l in lines if l["line_total"] is not None),
                      Decimal("0")).quantize(cent, rounding=ROUND_HALF_UP)
    waiver = (items_total * DAMAGE_WAIVER_RATE).quantize(cent, rounding=ROUND_HALF_UP)
    tax = ((items_total + waiver) * TAX_RATE).quantize(cent, rounding=ROUND_HALF_UP)
    return {"items_total": items_total, "waiver": waiver, "tax": tax,
            "subtotal": items_total + waiver + tax}


def _cart_lines(request):
    lines = []
    for index, entry in enumerate(request.session.get("cart", [])):
        try:
            item = _find_item(entry["slug"])
            option_slug = entry.get("option", "")
            option = _style_of(item, option_slug)
        except Http404:
            continue                      # item was removed from ITEMS after it was added
        product = option or item
        raw = product.get("price")
        unit_price = Decimal(str(raw)) if raw not in (None, "") else None
        lines.append({
            "index": index, "item": item, "option": option_slug,
            "name": product["name"], "image": product["image"], "qty": entry["qty"],
            "unit_price": unit_price,
            "line_total": unit_price * entry["qty"] if unit_price is not None else None,
        })
    return lines


# ---- the order "draft": what the customer typed in steps 1 and 2 (kept in the session) ----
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

# ----------------------- CHANGING _EMAIL_CUSTOMER TO THE BELOW CODE ----------------------------#

# def _email_customer(order):
#     """The thank-you email. If it can't be sent the order is still saved (the problem is logged)."""
#     owner = os.environ.get("OWNER_EMAIL", OWNEER_EMAIL)
#     try:
#         send_mail(
#             subject=f"Your order with Eden Paradise Events ({order.reference})",
#             message="Thank you for submitting your order with us.",
#             from_email=None,
#             recipient_list=[order.email],
#             fail_silently=False,
#         )
#     except Exception:
#         logger.exception("Could not send the order email for %s", order.reference)

def _order_text(order, with_prices):
    method = METHODS.get(order.delivery_method, order.delivery_method)
    out = [f"Order number: {order.reference}", "",
           f"Name: {order.name}", f"Email: {order.email}", f"Phone: {order.phone or '-'}", ""]
    if order.start_date and order.end_date and order.start_time and order.end_time:
        out.append("Order start: " + _label(f"{order.start_date} {order.start_time:%H:%M}"))
        out.append("Order end: " + _label(f"{order.end_date} {order.end_time:%H:%M}"))
    out.append("Method: " + method)
    if order.event_address:
        out.append("Address: " + order.event_address)
    if order.delivery_notes:
        out.append("Delivery notes: " + order.delivery_notes)
    if order.notes:
        out.append("Order notes: " + order.notes)
    out += ["", "Items:"]
    for l in order.lines:
        row = f"  {l['qty']} x {l['name']}"
        if with_prices and l.get("unit_price"):
            row += f"   (${l['unit_price']} each = ${l['line_total']})"
        out.append(row)
    if with_prices:
        out += ["", f"Items: ${order.items_total}", f"Damage waiver: ${order.damage_waiver}",
                f"Sales tax: ${order.tax}", f"Subtotal: ${order.subtotal}"]
    return "\n".join(out)

def _send_email(to, subject, text, reply_to=None):
    key = os.environ.get("RESEND_API_KEY")
    if key:                                         # live site: Resend (works on any Railway plan)
        payload = {"from": os.environ.get("EMAIL_FROM", "Eden Paradise Design <onboarding@resend.dev>"),
                   "to": [to], "subject": subject, "text": text}
        if reply_to:
            payload["reply_to"] = reply_to
        request = urllib.request.Request(
            "https://api.resend.com/emails", data=json.dumps(payload).encode("utf-8"), method="POST",
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                     "User-Agent": "eden-paradise/1.0"})
        urllib.request.urlopen(request, timeout=10).read()
    else:                                           # on your Mac: prints in the Terminal
        send_mail(subject=subject, message=text, from_email=None, recipient_list=[to], fail_silently=False)

def _email_customer(order):
    """Emails the customer (thank-you + order details) and you (order details with prices).
    If an email fails, the order is still saved and the problem is written to the log."""
    owner = os.environ.get("OWNER_EMAIL", OWNER_EMAIL)
    try:
        _send_email(
            order.email, f"Your order with Eden Paradise Events ({order.reference})",
            "Thank you, {{ order.name }}! for submitting your order with us. We are excited to assist in any way possible." 
                "Someone will reach out momentarily to go over the order and payment requirement."
                "Thank you for choosing Eden Paradise Design!.\n\nHere are your order details:\n\n"
            + _order_text(order, SHOW_PRICES_TO_CUSTOMERS)
            + "\n\nWe will contact you shortly to confirm your order.\n\nEden Paradise Design",
            reply_to=owner)
    except Exception:
        logger.exception("Could not email the customer for %s", order.reference)
    try:
        _send_email(owner, f"New order {order.reference} from {order.name}",
                    "A new order was submitted.\n\n" + _order_text(order, True), reply_to=order.email)
    except Exception:
        logger.exception("Could not email the owner for %s", order.reference)

# =============================================================================
# Browsing: category page and item page
# =============================================================================
def category(request, slug):
    cat = next((c for c in _categories() if c["slug"] == slug), None)
    if cat is None:
        raise Http404("Category not found")
    items = [i for i in ITEMS if i["category_slug"] == slug]
    return render(request, "Edenvent/category.html",
                  {"category": cat, "items": items, "other_categories": _other_categories(slug)})


def item_detail(request, slug):
    """One item. Several styles? Ask which one first. Then quantity + Add to Order."""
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
                    entry["qty"] = min(entry["qty"] + qty, 1000)
                    break
            else:
                cart_items.append({"slug": item["slug"], "option": option_slug, "qty": qty})
            request.session["cart"] = cart_items
            request.session["cart_flash"] = f"Added {qty} x {product['name']} to your order."   # shown once by the cart icon
            if AFTER_ADD_GO_TO_CART:
                return redirect("cart")
            return redirect("category", slug=item["category_slug"])

    return render(request, "Edenvent/item.html",
                  {"item": item, "product": product, "option": option_slug,
                   "values": values, "errors": errors, "other_categories": others})


# =============================================================================
# STEP 1: Order
# =============================================================================
def cart(request):
    cart_items = request.session.get("cart", [])
    d = _draft(request)
    errors = []

    if request.method == "POST":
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
            
    lines = _cart_lines(request)
    return render(request, "Edenvent/cart.html", {
        "step": 1, "lines": lines, "d": d, "errors": errors,
        "today": date.today().isoformat(), "categories": _categories(),
        "show_prices": SHOW_PRICES_TO_CUSTOMERS, "p": _price_summary(lines),
        "waiver_percent": format((DAMAGE_WAIVER_RATE * 100).normalize(), "f"),
        "tax_percent": format((TAX_RATE * 100).normalize(), "f"),
    })


# =============================================================================
# STEP 2: Delivery
# =============================================================================
def delivery(request):
    if not _cart_lines(request) or _step1_errors(_draft(request)):
        return redirect("cart")

    d = _draft(request)
    errors = []

    if request.method == "POST":
        d = _save_draft(request, **{key: request.POST.get(key, "").strip() for key in STEP2_FIELDS})
        if d["method"] not in METHODS:
            errors.append("Please choose how you would like to receive your items.")
        elif d["method"] in ("delivery", "ship") and len(d["event_address"]) < 8:
            errors.append("Please enter the address for your " + METHODS[d["method"]].lower() + ".")
        if not errors:
            return redirect("checkout")

    return render(request, "Edenvent/delivery.html", {"step": 2, "d": d, "errors": errors})


# =============================================================================
# STEP 3: Review & Submit
# =============================================================================
def checkout(request):
    lines = _cart_lines(request)
    d = _draft(request)
    if not lines or _step1_errors(d) or d["method"] not in METHODS:
        return redirect("cart")
    needs_address = d["method"] in ("delivery", "ship")
    if needs_address and len(d["event_address"]) < 8:
        return redirect("delivery")

    prices = _price_summary(lines)

    if request.method == "POST":
        start = datetime.strptime(d["start_date"] + " " + d["start_time"], "%Y-%m-%d %H:%M")
        end = datetime.strptime(d["end_date"] + " " + d["end_time"], "%Y-%m-%d %H:%M")
        order = Order.objects.create(
            reference=_new_reference(),
            name=f"{d['first_name']} {d['last_name']}",
            email=d["email"], phone=d["phone"], notes=d["notes"],
            start_date=start.date(), start_time=start.time(),
            end_date=end.date(), end_time=end.time(),
            delivery_method=d["method"],
            event_address=d["event_address"] if needs_address else "",
            delivery_notes=d["delivery_notes"],
            lines=[{
                "name": l["name"], "qty": l["qty"],
                "unit_price": f"{l['unit_price']:.2f}" if l["unit_price"] is not None else "",
                "line_total": f"{l['line_total']:.2f}" if l["line_total"] is not None else "",
            } for l in lines],
            items_total=prices["items_total"],
            waiver_rate=DAMAGE_WAIVER_RATE, damage_waiver=prices["waiver"],
            tax_rate=TAX_RATE, tax=prices["tax"], subtotal=prices["subtotal"],
        )
        request.session["cart"] = []
        request.session.pop("order_draft", None)
        _email_customer(order)
        return redirect("order", reference=order.reference)

    return render(request, "Edenvent/checkout.html", {
        "step": 3, "lines": lines, "d": d,
        "share_url": _share_url(request),
        "show_prices": SHOW_PRICES_TO_CUSTOMERS, "p": prices,
        "waiver_percent": format((DAMAGE_WAIVER_RATE * 100).normalize(), "f"),
        "tax_percent": format((TAX_RATE * 100).normalize(), "f"),
        "method_label": METHODS[d["method"]], "needs_address": needs_address,
        "date_range": f"{_day(d['start_date'])} – {_day(d['end_date'])}",
        "start_label": _label(d["start_date"] + " " + d["start_time"]),
        "end_label": _label(d["end_date"] + " " + d["end_time"]),
    })


def order_detail(request, reference):
    order = get_object_or_404(Order, reference=reference)
    has_dates = bool(order.start_date and order.end_date)
    return render(request, "Edenvent/order.html", {
        "order": order, "show_prices": SHOW_PRICES_TO_CUSTOMERS,
        "waiver_percent": format((order.waiver_rate * 100).normalize(), "f"),
        "tax_percent": format((order.tax_rate * 100).normalize(), "f"),
        "method_label": METHODS.get(order.delivery_method, "Customer Pick Up"),
        "needs_address": order.delivery_method in ("delivery", "ship"),
        "has_dates": has_dates,
        "date_range": f"{_day(str(order.start_date))} – {_day(str(order.end_date))}" if has_dates else "",
        "start_label": _label(f"{order.start_date} {order.start_time:%H:%M}") if has_dates else "",
        "end_label": _label(f"{order.end_date} {order.end_time:%H:%M}") if has_dates else "",
    })

# =============================================================================
# Share your cart: a link that loads the same items into another person's cart
# =============================================================================

SHARE_MAX_AGE = 60 * 60 * 24 * 30          # links work for 30 days


def _share_url(request):
    token = signing.dumps(request.session.get("cart", []), salt="cart-share", compress=True)
    return request.build_absolute_uri(reverse("shared_cart", args=[token]))


def shared_cart(request, token):
    try:
        data = signing.loads(token, salt="cart-share", max_age=SHARE_MAX_AGE)
    except signing.BadSignature:
        request.session["cart_flash"] = "Sorry, that shared cart link is not valid or has expired."
        return redirect("services")

    cart_items = request.session.get("cart", [])
    added = 0
    for entry in data if isinstance(data, list) else []:
        try:
            item = _find_item(entry["slug"])
            option = _style_of(item, entry.get("option", ""))
            qty = int(entry["qty"])
        except (Http404, KeyError, TypeError, ValueError):
            continue
        if not 1 <= qty <= 1000:
            continue
        option_slug = option["slug"] if option else ""
        for existing in cart_items:
            if existing["slug"] == item["slug"] and existing.get("option", "") == option_slug:
                existing["qty"] = qty
                break
        else:
            cart_items.append({"slug": item["slug"], "option": option_slug, "qty": qty})
        added += 1

    if not added:
        request.session["cart_flash"] = "That shared cart was empty."
        return redirect("services")
    request.session["cart"] = cart_items
    request.session["cart_flash"] = f"Loaded {added} item(s) from a shared cart."
    return redirect("cart")

