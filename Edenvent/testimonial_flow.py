"""
EDEN PARADISE - Testimonials: list, add a testimonial, open one and comment on it.
Put this file next to views.py (Edenvent/testimonial_flow.py).
"""
import logging
import os

from django import forms
from django.shortcuts import get_object_or_404, redirect, render

from . import order_flow
from .models import Testimonial, TestimonialComment

logger = logging.getLogger(__name__)

# False = you approve each testimonial / comment in the admin before it shows (recommended, stops spam)
# True  = they show on the website immediately
AUTO_APPROVE = True


class TestimonialForm(forms.ModelForm):
    website = forms.CharField(required=False)           # hidden trap for spam bots; must stay empty

    class Meta:
        model = Testimonial
        fields = ["name", "event_type", "message"]
        labels = {"name": "Your name", "event_type": "Type of event (optional)",
                  "message": "Your testimonial"}
        widgets = {"event_type": forms.TextInput(attrs={"placeholder": "Wedding, 140 guests"}),
                   "message": forms.Textarea(attrs={"rows": 5})}


class CommentForm(forms.ModelForm):
    website = forms.CharField(required=False)

    class Meta:
        model = TestimonialComment
        fields = ["name", "message"]
        labels = {"name": "Your name", "message": "Your comment"}
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}


def _tell_owner(subject, text):
    owner = os.environ.get("OWNER_EMAIL", order_flow.OWNER_EMAIL)
    try:
        order_flow._send_email(owner, subject, text)
    except Exception:
        logger.exception("Could not email the owner: %s", subject)


def testimonials(request):
    """The list. The Comment icon is switched off here: you have to open a testimonial first."""
    items = Testimonial.objects.filter(approved=True)
    return render(request, "Edenvent/testimonial.html",
                  {"testimonials": items, "can_comment": False,
                   "notice": request.session.pop("testimonial_notice", "")})


def testimonial_add(request):
    if request.method == "POST":
        form = TestimonialForm(request.POST)
        if form.is_valid():
            if not form.cleaned_data.get("website"):
                t = form.save(commit=False)
                t.approved = AUTO_APPROVE
                t.save()
                _tell_owner(f"New testimonial from {t.name}",
                            f"{t.name} ({t.event_type or '-'}) wrote:\n\n{t.message}\n\n"
                            "Approve it in the admin: Testimonials.")
            request.session["testimonial_notice"] = (
                "Thank you! Your testimonial was posted." if AUTO_APPROVE
                else "Thank you! Your testimonial was sent and will appear once we approve it.")
            return redirect("testimonial")
    else:
        form = TestimonialForm()
    return render(request, "Edenvent/testimonial_add.html", {"form": form, "can_comment": False})


def testimonial_detail(request, pk):
    """One testimonial opened. The Comment icon is switched on here."""
    t = get_object_or_404(Testimonial, pk=pk, approved=True)
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            if not form.cleaned_data.get("website"):
                c = form.save(commit=False)
                c.testimonial = t
                c.approved = AUTO_APPROVE
                c.save()
                _tell_owner(f"New comment from {c.name}",
                            f"{c.name} commented on {t.name}'s testimonial:\n\n{c.message}\n\n"
                            "Approve it in the admin: Testimonial comments.")
            request.session["testimonial_notice"] = (
                "Thank you! Your comment was posted." if AUTO_APPROVE
                else "Thank you! Your comment was sent and will appear once we approve it.")
            return redirect("testimonial_detail", pk=t.pk)
    else:
        form = CommentForm()
    return render(request, "Edenvent/testimonial_detail.html",
                  {"t": t, "comments": t.comments.filter(approved=True), "form": form,
                   "can_comment": True, "notice": request.session.pop("testimonial_notice", "")})
