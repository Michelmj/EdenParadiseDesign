"""
EDEN PARADISE - "Services & Packages" hub + the Vendor Network request form.
Put this file next to views.py (Edenvent/vendor_flow.py).
"""
import logging
import os
from datetime import date

from django import forms
from django.shortcuts import redirect, render

from . import order_flow
from .models import VendorRequest

logger = logging.getLogger(__name__)

VENDOR_TYPES = [
    "Photographer", "Videographer", "DJ / Music / Band", "Caterer", "Baker / Desserts",
    "Florist", "Venue", "Hair & Makeup", "Transportation", "Rentals", "Other",
]


def packages(request):
    """The 'Services & Packages' page: three category boxes."""
    return render(request, "Edenvent/packages.html")



class VendorRequestForm(forms.ModelForm):
    vendor_needed = forms.ChoiceField(
        label="Vendor needed",
        choices=[("", "Choose one...")] + [(v, v) for v in VENDOR_TYPES])
    website = forms.CharField(required=False)          # hidden trap for spam bots; must stay empty

    class Meta:
        model = VendorRequest
        fields = ["name", "email", "phone", "event_date", "vendor_needed",
                  "description", "inspiration_link"]
        labels = {
            "name": "Your name", "email": "Email", "phone": "Phone",
            "event_date": "Event date", "description": "Describe the service you need",
            "inspiration_link": "Inspiration link (optional)",
        }
        widgets = {
            "event_date": forms.DateInput(attrs={"type": "date", "min": date.today().isoformat()}),
            "description": forms.Textarea(attrs={"rows": 5}),
            "inspiration_link": forms.URLInput(attrs={"placeholder": "https://pinterest.com/..."}),
        }

    def clean_event_date(self):
        when = self.cleaned_data["event_date"]
        if when < date.today():
            raise forms.ValidationError("The event date can't be in the past.")
        return when



def _email_vendor_request(vr):
    """Emails you the request and sends the customer a confirmation. Failures are logged only."""
    owner = os.environ.get("OWNER_EMAIL", order_flow.OWNER_EMAIL)
    details = (
        f"Name: {vr.name}\nEmail: {vr.email}\nPhone: {vr.phone or '-'}\n"
        f"Event date: {vr.event_date:%a, %b %d, %Y}\nVendor needed: {vr.vendor_needed}\n"
        f"Inspiration link: {vr.inspiration_link or '-'}\n\nDescription:\n{vr.description}")
    try:
        order_flow._send_email(owner, f"Vendor request: {vr.vendor_needed} for {vr.event_date:%b %d, %Y}",
                               "A new vendor network request was submitted.\n\n" + details,
                               reply_to=vr.email)
    except Exception:
        logger.exception("Could not email the owner about vendor request %s", vr.pk)
    try:
        order_flow._send_email(vr.email, "We received your vendor request - Eden Paradise Design",
                               "Thank you for your request. We will contact you shortly.\n\n"
                               "Here is what you sent us:\n\n" + details + "\n\nEden Paradise Design",
                               reply_to=owner)
    except Exception:
        logger.exception("Could not email the customer about vendor request %s", vr.pk)


def vendors(request):
    """Vendor Network & Event Support: the request form."""
    if request.method == "POST":
        form = VendorRequestForm(request.POST)
        if form.is_valid():
            if not form.cleaned_data.get("website"):          # bots fill the hidden field
                vr = form.save()
                _email_vendor_request(vr)
            request.session["vendor_sent"] = True
            return redirect("vendors")
    else:
        form = VendorRequestForm()
    return render(request, "Edenvent/vendors.html",
                  {"form": form, "sent": request.session.pop("vendor_sent", False)})