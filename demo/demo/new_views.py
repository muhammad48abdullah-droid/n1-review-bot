def report(request):
    for author in Author.objects.all():
        total = Book.objects.filter(author=author).count()
        print(author.name, total)
