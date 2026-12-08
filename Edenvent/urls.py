# from django.urls import path

# from . import views

# urlpatterns = [
#     path("", views.home, name="home"),
#     path("services/", views.services, name="services"),
#     path("services/category/<slug:slug>/", views.category, name="category"),
#     path("services/item/<slug:slug>/", views.item_detail, name="item"),
#     path("cart/", views.cart, name="cart"),
#     path("checkout/delivery/", views.delivery, name="delivery"),
#     path("checkout/distance/", views.distance, name="distance"),
#     path("checkout/", views.checkout, name="checkout"),
#     path("order/<slug:reference>/", views.order_detail, name="order"),
#     path("pricing/", views.pricing, name="pricing"),
#     path("testimonial/", views.testimonial, name="testimonial"),
#     path("about/", views.about, name="about"),
#     path("contact/", views.contact, name="contact"),
#     path("faqs/", views.faqs, name="faqs"),
#     path("builders/", views.builders, name="builders"),
# ]

from django.urls import path

from . import views, order_flow, vendor_flow, testimonial_flow

urlpatterns = [
    path("", views.home, name="home"),
    path("services/", views.services, name="services"),
    
    # Changing "VIEWS.py" for cat, item_detail, cart, deliverr, checkout, and order_detail to "ORDER_FLOW.py"
    path("services/category/<slug:slug>/", order_flow.category, name="category"),
    path("services/item/<slug:slug>/", order_flow.item_detail, name="item"),
    path("cart/share/<str:token>/", order_flow.shared_cart, name="shared_cart"),
    path("cart/", order_flow.cart, name="cart"),
    path("checkout/delivery/", order_flow.delivery, name="delivery"),
    path("checkout/", order_flow.checkout, name="checkout"),
    path("order/<slug:reference>/", order_flow.order_detail, name="order"),
    
    # Services & Packages (the old Pricing tab)
    
    path("pricing/", vendor_flow.packages, name="pricing"),
    path("pricing/planning/", views.pricing, name="planning"),
    path("pricing/vendors/", vendor_flow.vendors, name="vendors"),
    
    # Adding to Testimonial 
     
    path("testimonial/", testimonial_flow.testimonials, name="testimonial"),
    path("testimonial/add/", testimonial_flow.testimonial_add, name="testimonial_add"),
    path("testimonial/<int:pk>/", testimonial_flow.testimonial_detail, name="testimonial_detail"),
    path("comment/<int:pk>/delete/", testimonial_flow.comment_delete, name="comment_delete"),
    path("testimonial/<int:pk>/delete/", testimonial_flow.testimonial_delete, name="testimonial_delete"),
    
    # Leaving the rest as "VIEWS.py"
    
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("faqs/", views.faqs, name="faqs"),
    path("builders/", views.builders, name="builders"),
]

