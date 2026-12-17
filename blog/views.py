from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify

from .forms import PostForm
from .models import Post


def post_list(request):
    posts = Post.objects.filter(is_published=True).order_by('-created_at', '-pk')
    paginator = Paginator(posts, per_page=2)
    page_obj = paginator.get_page(request.GET.get('page', 1))
    context = {
        'page_obj': page_obj,
        'page_title': 'Записи',
        'current_page': 'posts',
    }
    return render(request, 'blog/post_list.html', context)


def post_detail(request, slug):
    post = get_object_or_404(Post, slug=slug, is_published=True)
    context = {'post': post, 'current_page': 'posts'}
    return render(request, 'blog/post_detail.html', context)


def _unique_slug(title):
    base = slugify(title)[:180] or 'post'
    slug = base
    counter = 2
    while Post.objects.filter(slug=slug).exists():
        slug = f'{base}-{counter}'
        counter += 1
    return slug


@login_required
def post_create(request):
    if request.method == 'POST':
        form = PostForm(request.POST)
        if form.is_valid():
            post = form.save(commit=False)
            post.slug = _unique_slug(post.title)
            post.is_published = False
            post.author = request.user
            post.save()
            messages.success(request, 'Черновик сохранён. Он появится на сайте после публикации в админке.')
            return redirect('blog:my_posts')
    else:
        form = PostForm()
    context = {'form': form, 'page_title': 'Новая запись', 'current_page': 'posts'}
    return render(request, 'blog/post_form.html', context)


@login_required
def my_posts(request):
    posts = Post.objects.filter(author=request.user).order_by('-created_at', '-pk')
    return render(request, 'blog/my_posts.html', {'posts': posts, 'current_page': 'my_posts'})


@login_required
def post_edit(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user, is_published=False)
    if request.method == 'POST':
        form = PostForm(request.POST, instance=post)
        if form.is_valid():
            form.save()
            messages.success(request, 'Черновик обновлён.')
            return redirect('blog:my_posts')
    else:
        form = PostForm(instance=post)
    context = {
        'form': form,
        'post': post,
        'page_title': 'Редактирование черновика',
        'current_page': 'my_posts',
    }
    return render(request, 'blog/post_form.html', context)
