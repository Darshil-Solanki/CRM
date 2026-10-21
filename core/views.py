from django.shortcuts import render, redirect
from .models import Customer, Order, Product
from .forms import OrderForm
from .filters import OrderFilter

# Create your views here.

def dashboard(request):
    orders = Order.objects.all().order_by('-status')[0:5]
    customers = Customer.objects.all()

    total_customers = customers.count()

    total_orders = Order.objects.all().count()
    delivered = Order.objects.filter(status=Order.STATUS.DELIVERED).count()
    pending = Order.objects.filter(status=Order.STATUS.PENDING).count()

    context = {
        'orders': orders, 'customers' : customers, 
        'total_customers':total_customers, 'total_orders':total_orders,
        'delivered':delivered, 'pending':pending
    }

    return render(request, 'core/dashboard.html', context)


def products(request):
	products = Product.objects.all()
	context = {'products':products}
	return render(request, 'core/products.html', context)


def customer(request, pk):
	customer = Customer.objects.get(id=pk)
	orders = customer.order_set.all()
	total_orders = orders.count()

	order_filter = OrderFilter(request.GET, queryset=orders) 
	orders = order_filter.qs

	context = {'customer':customer, 'orders':orders,
			'total_orders':total_orders, 'filter':order_filter
	}
	return render(request, 'core/customer.html', context)



def create_order(request):
	action = 'create'
	form = OrderForm()
	if request.method == 'POST':
		form = OrderForm(request.POST)
		if form.is_valid():
			form.save()
			return redirect('/')

	context =  {'action':action, 'form':form}
	return render(request, 'core/order_form.html', context)


def update_order(request, pk):
	action = 'update'
	order = Order.objects.get(id=pk)
	form = OrderForm(instance=order)

	if request.method == 'POST':
		form = OrderForm(request.POST, instance=order)
		if form.is_valid():
			form.save()
			return redirect('/customer/' + str(order.customer.pk))

	context =  {'action':action, 'form':form}
	return render(request, 'core/order_form.html', context)


def delete_order(request, pk):
	order = Order.objects.get(id=pk)
	if request.method == 'POST':
		customer_id = order.customer.pk
		customer_url = '/customer/' + str(customer_id)
		order.delete()
		return redirect(customer_url)
		
	return render(request, 'core/delete_item.html', {'item':order})
