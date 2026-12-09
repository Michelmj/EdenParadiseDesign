
"""
EDEN PARADISE - Testimonials: list, add a testimonial, open one and comment on it.
Put this file next to views.py (Edenvent/testimonial_flow.py).
"""
import logging
import os

from django import forms
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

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


def _can_delete(request, t):
    """The person who wrote it (this browser) or a logged-in admin."""
    if request.user.is_authenticated and request.user.is_staff:
        return True
    return t.pk in request.session.get("my_testimonials", [])


# def _can_delete_comment(request, c):
#     if request.user.is_authenticated and request.user.is_staff:
#         return True
#     return c.pk in request.session.get("my_comments", [])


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
                mine = request.session.get("my_testimonials", [])    # remembers who wrote it
                mine.append(t.pk)
                request.session["my_testimonials"] = mine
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
    t = get_object_or_404(Testimonial, pk=pk)
    if not t.approved and not _can_delete(request, t):
        raise Http404("Not found")
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            if not form.cleaned_data.get("website"):
                c = form.save(commit=False)
                c.testimonial = t
                c.approved = AUTO_APPROVE
                c.save()
                mine = request.session.get("my_comments", [])        # remembers who wrote it
                mine.append(c.pk)
                request.session["my_comments"] = mine
                _tell_owner(f"New comment from {c.name}",
                            f"{c.name} commented on {t.name}'s testimonial:\n\n{c.message}\n\n"
                            "Approve it in the admin: Testimonial comments.")
            request.session["testimonial_notice"] = (
                "Thank you! Your comment was posted." if AUTO_APPROVE
                else "Thank you! Your comment was sent and will appear once we approve it.")
            return redirect("testimonial_detail", pk=t.pk)
    else:
        form = CommentForm()
    comments = list(t.comments.filter(approved=True))
    for c in comments:
        c.can_delete = _can_delete_comment(request, c)
    return render(request, "Edenvent/testimonial_detail.html",
                  {"t": t, "comments": comments, "form": form,
                   "can_comment": True, "can_delete": _can_delete(request, t),
                   "notice": request.session.pop("testimonial_notice", "")})


@require_POST
def testimonial_delete(request, pk):
    t = get_object_or_404(Testimonial, pk=pk)
    if not _can_delete(request, t):
        return HttpResponseForbidden("You can only remove a testimonial you wrote.")
    t.delete()
    request.session["my_testimonials"] = [n for n in request.session.get("my_testimonials", []) if n != pk]
    request.session["testimonial_notice"] = "The testimonial was removed."
    return redirect("testimonial")


@require_POST
def comment_delete(request, pk):
    c = get_object_or_404(TestimonialComment, pk=pk)
    if not _can_delete_comment(request, c):
        return HttpResponseForbidden("You can only remove a comment you wrote.")
    testimonial_pk = c.testimonial_id
    c.delete()
    request.session["my_comments"] = [n for n in request.session.get("my_comments", []) if n != pk]
    request.session["testimonial_notice"] = "The comment was removed."
    return redirect("testimonial_detail", pk=testimonial_pk)



# """
# EDEN PARADISE - Testimonials: list, add a testimonial, open one and comment on it.
# Put this file next to views.py (Edenvent/testimonial_flow.py).
# """
# import logging
# import os

# from django import forms
# from django.http import HttpResponseForbidden, Http404
# from django.shortcuts import get_object_or_404, redirect, render
# from django.views.decorators.http import require_POST

# from . import order_flow
# from .models import Testimonial, TestimonialComment

# logger = logging.getLogger(__name__)

# # False = you approve each testimonial / comment in the admin before it shows (recommended, stops spam)
# # True  = they show on the website immediately
# AUTO_APPROVE = True


# class TestimonialForm(forms.ModelForm):
#     website = forms.CharField(required=False)           # hidden trap for spam bots; must stay empty

#     class Meta:
#         model = Testimonial
#         fields = ["name", "event_type", "message"]
#         labels = {"name": "Your name", "event_type": "Type of event (optional)",
#                   "message": "Your testimonial"}
#         widgets = {"event_type": forms.TextInput(attrs={"placeholder": "Wedding, 140 guests"}),
#                    "message": forms.Textarea(attrs={"rows": 5})}


# class CommentForm(forms.ModelForm):
#     website = forms.CharField(required=False)

#     class Meta:
#         model = TestimonialComment
#         fields = ["name", "message"]
#         labels = {"name": "Your name", "message": "Your comment"}
#         widgets = {"message": forms.Textarea(attrs={"rows": 4})}

# # Adding a delete option

# def _can_delete(request, t):
#     """The person who wrote it (this browser) or a logged-in admin."""
#     if request.user.is_authenticated and request.user.is_staff:
#         return True
#     return t.pk in request.session.get("my_testimonials", [])

# def _can_delete_comment(request, c):
#     if request.user.is_authenticated and request.user.is_staff:
#         return True
#     return c.pk in request.session.get("my_comments", [])

# def _tell_owner(subject, text):
#     owner = os.environ.get("OWNER_EMAIL", order_flow.OWNER_EMAIL)
#     try:
#         order_flow._send_email(owner, subject, text)
#     except Exception:
#         logger.exception("Could not email the owner: %s", subject)


# def testimonials(request):
#     """The list. The Comment icon is switched off here: you have to open a testimonial first."""
#     items = Testimonial.objects.filter(approved=True)
#     return render(request, "Edenvent/testimonial.html",
#                   {"testimonials": items, "can_comment": False,
#                    "notice": request.session.pop("testimonial_notice", "")})


# def testimonial_add(request):
#     if request.method == "POST":
#         form = TestimonialForm(request.POST)
#         if form.is_valid():
#             if not form.cleaned_data.get("website"):
#                 t = form.save(commit=False)
#                 t.approved = AUTO_APPROVE
#                 t.save()
#                 _tell_owner(f"New testimonial from {t.name}",
#                             f"{t.name} ({t.event_type or '-'}) wrote:\n\n{t.message}\n\n"
#                             "Approve it in the admin: Testimonials.")
#             request.session["testimonial_notice"] = (
#                 "Thank you! Your testimonial was posted." if AUTO_APPROVE
#                 else "Thank you! Your testimonial was sent and will appear once we approve it.")
#             return redirect("testimonial")
#     else:
#         form = TestimonialForm()
#     return render(request, "Edenvent/testimonial_add.html", {"form": form, "can_comment": False})


# def testimonial_detail(request, pk):
#     """One testimonial opened. The Comment icon is switched on here."""
#     t = get_object_or_404(Testimonial, pk=pk, approved=True)
#     if request.method == "POST":
#         form = CommentForm(request.POST)
#         if form.is_valid():
#             if not form.cleaned_data.get("website"):
#                 c = form.save(commit=False)
#                 c.testimonial = t
#                 c.approved = AUTO_APPROVE
#                 c.save()
#                 _tell_owner(f"New comment from {c.name}",
#                             f"{c.name} commented on {t.name}'s testimonial:\n\n{c.message}\n\n"
#                             "Approve it in the admin: Testimonial comments.")
#             request.session["testimonial_notice"] = (
#                 "Thank you! Your comment was posted." if AUTO_APPROVE
#                 else "Thank you! Your comment was sent and will appear once we approve it.")
#             return redirect("testimonial_detail", pk=t.pk)
#     else:
#         form = CommentForm()
#     return render(request, "Edenvent/testimonial_detail.html",
#                   {"t": t, "comments": t.comments.filter(approved=True), "form": form,
#                    "can_comment": True, "notice": request.session.pop("testimonial_notice", "")})


# # Adding a required post

# @require_POST
# def testimonial_delete(request, pk):
#     t = get_object_or_404(Testimonial, pk=pk)
#     if not _can_delete(request, t):
#         return HttpResponseForbidden("You can only remove a testimonial you wrote.")
#     t.delete()
#     request.session["my_testimonials"] = [n for n in request.session.get("my_testimonials", []) if n != pk]
#     request.session["testimonial_notice"] = "The testimonial was removed."
#     return redirect("testimonial")


# @require_POST
# def comment_delete(request, pk):
#     c = get_object_or_404(TestimonialComment, pk=pk)
#     if not _can_delete_comment(request, c):
#         return HttpResponseForbidden("You can only remove a comment you wrote.")
#     testimonial_pk = c.testimonial_id
#     c.delete()
#     request.session["my_comments"] = [n for n in request.session.get("my_comments", []) if n != pk]
#     request.session["testimonial_notice"] = "The comment was removed."
#     return redirect("testimonial_detail", pk=testimonial_pk)