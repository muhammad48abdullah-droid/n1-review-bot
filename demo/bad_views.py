def totals(request):
    for u in User.objects.all():
        n = Post.objects.filter(author=u).count()
