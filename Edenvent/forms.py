from django import forms

EVENT_TYPES = [
    ("", "Select..."),
    ("Wedding", "Wedding"),
    ("Corporate", "Corporate"),
    ("Birthday / Milestone", "Birthday / Milestone"),
    ("Shower", "Shower"),
    ("Gala / Fundraiser", "Gala / Fundraiser"),
    ("Other", "Other"),
]


class ContactForm(forms.Form):
    name = forms.CharField(
        min_length=2, max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
        error_messages={"required": "Please enter your name.", "min_length": "Please enter your name."},
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
        error_messages={"required": "Please enter your email.", "invalid": "Please enter a valid email."},
    )
    phone = forms.CharField(
        required=False, max_length=30,
        widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
    )
    event_type = forms.ChoiceField(
        choices=EVENT_TYPES,
        error_messages={"required": "Please choose an event type.", "invalid_choice": "Please choose an event type."},
    )
    event_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    message = forms.CharField(
        min_length=10, max_length=2000,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Guest count, budget, ideas..."}),
        error_messages={"required": "Please write a message.", "min_length": "Please write at least 10 characters."},
    )
