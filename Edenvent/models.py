from django.db import models

# Create your models here.
# ADD THIS CLASS TO Edenvent/models.py
# (keep anything already in that file, and make sure it has: from django.db import models)

class Order(models.Model):
    #PAYMENT_CHOICES = [("zelle", "Zelle"), ("cashapp", "Cash App")]
    METHOD_CHOICES = [("pickup", "Customer pick up"), ("delivery", "Delivery")]
    STATUS_CHOICES = [
        # Changing "pending, waiting for payment, paid" to "new, new request, confirmed"
        #("pending", "Waiting for payment"),
        ("new", "New request"),
        #("paid", "Paid"),
        ("confirmed", "Confirmed"),
        ("cancelled", "Cancelled"),
    ]

    reference = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    notes = models.TextField(blank=True, default="")

    start_date = models.DateField(null=True, blank=True)       # the whole order's rental dates
    start_time = models.TimeField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    delivery_method = models.CharField(max_length=10, choices=METHOD_CHOICES, default="pickup")
    event_address = models.CharField(max_length=255, blank=True, default="")  # delivery / shipping address
    delivery_notes = models.TextField(blank=True, default="")
    #miles = models.DecimalField(max_digits=6, decimal_places=1, default=0)   # driving distance

    #payment_method = models.CharField(max_length=10, choices=PAYMENT_CHOICES)
    # Changing "default = pending" to "new"
    #status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="new")
    lines = models.JSONField(default=list)          # the items ordered: name, quantity, price

 # Money (you see these in the admin; customers only if SHOW_PRICES_TO_CUSTOMERS = True)
    items_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    waiver_rate = models.DecimalField(max_digits=6, decimal_places=4, default=0)
    damage_waiver = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)          # items + damage waiver + tax = amount o
    #delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=6, decimal_places=4)
    tax = models.DecimalField(max_digits=10, decimal_places=2)
    #total = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        # Changing "Total" to "Subtotal"
        #return f"{self.reference} - {self.name} - ${self.total}"
        return f"{self.reference} - {self.name} - ${self.subtotal}"
    
    
class VendorRequest(models.Model):
    created = models.DateTimeField(auto_now_add=True)
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    event_date = models.DateField()
    vendor_needed = models.CharField(max_length=120)
    description = models.TextField()
    inspiration_link = models.URLField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.vendor_needed} for {self.event_date} - {self.name}"

# Adding Testimonial

class Testimonial(models.Model):
    created = models.DateTimeField(auto_now_add=True)
    name = models.CharField(max_length=120)
    event_type = models.CharField(max_length=120, blank=True)
    message = models.TextField()
    approved = models.BooleanField(default=False, help_text="Tick to show it on the website.")

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.name} - {self.message[:40]}"


class TestimonialComment(models.Model):
    testimonial = models.ForeignKey(Testimonial, on_delete=models.CASCADE, related_name="comments")
    created = models.DateTimeField(auto_now_add=True)
    name = models.CharField(max_length=120)
    message = models.TextField()
    approved = models.BooleanField(default=False, help_text="Tick to show it on the website.")

    class Meta:
        ordering = ["created"]

    def __str__(self):
        return f"{self.name} on #{self.testimonial_id}: {self.message[:40]}"


# REPLACE the Order class in Edenvent/models.py with this one, then in Terminal:
#     python3 manage.py makemigrations
#     python3 manage.py migrate
# The price, tax, total, miles and payment fields are removed. Orders you made while testing
# lose those numbers (nothing else). Django may ask nothing; if it asks about a default, choose 2
# and enter "new".

# class Order(models.Model):
#     METHOD_CHOICES = [("pickup", "Customer pick up"), ("delivery", "Delivery"), ("ship", "Ship")]
#     STATUS_CHOICES = [
#         ("new", "New request"),
#         ("confirmed", "Confirmed"),
#         ("cancelled", "Cancelled"),
#     ]

#     reference = models.CharField(max_length=20, unique=True)
#     name = models.CharField(max_length=100)
#     email = models.EmailField()
#     phone = models.CharField(max_length=30, blank=True)
#     notes = models.TextField(blank=True, default="")

#     start_date = models.DateField(null=True, blank=True)       # the whole order's dates
#     start_time = models.TimeField(null=True, blank=True)
#     end_date = models.DateField(null=True, blank=True)
#     end_time = models.TimeField(null=True, blank=True)

#     delivery_method = models.CharField(max_length=10, choices=METHOD_CHOICES, default="pickup")
#     event_address = models.CharField(max_length=255, blank=True, default="")   # delivery / shipping address
#     delivery_notes = models.TextField(blank=True, default="")

#     status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="new")
#     lines = models.JSONField(default=list)          # the items ordered: name and quantity
#     created_at = models.DateTimeField(auto_now_add=True)

#     class Meta:
#         ordering = ["-created_at"]

#     def __str__(self):
#         return f"{self.reference} - {self.name}"

