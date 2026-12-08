def show_good(request):
    for o in Order.objects.select_related('customer'):
        print(o.customer.name)
