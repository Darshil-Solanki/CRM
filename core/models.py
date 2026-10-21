from django.db import models

# Create your models here.
class Customer(models.Model):
    name = models.CharField(max_length=200, null=True)
    phone = models.CharField(max_length=200, null=True)
    email = models.CharField(max_length=200, null=True)
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name or f"Customer: {self.pk}"

    @property
    def orders(self):
        order_count = self.order_set.all().count()
        return str(order_count)


class Product(models.Model):
    class CATEGORY(models.TextChoices):
        INDOOR = ("Indoor", "Indoor")
        OUTDOOR = ("Outdoor", "Out Door")

    name = models.CharField(max_length=100)
    price = models.FloatField()
    category = models.CharField(max_length=50, choices=CATEGORY.choices)
    description = models.TextField()
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name or f"Product: {self.pk}"


class Order(models.Model):
    class STATUS(models.TextChoices):
        PENDING = ("Pending", "Pending")
        OUT_FOR_DELIVERY = ("Out for delivery", "Out for delivery")
        DELIVERED = ("Delivered", "Delivered")

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    status = models.CharField(max_length=30, choices=STATUS.choices)
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product} ordered by {self.customer}"