from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q, Exists, OuterRef
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from billing.access import has_access
from .community import progress_summary
from .mentorship import can_mentor
from .models import CommunityPost, CommunityComment, CommunityReaction, CommunityReport


class PostForm(forms.ModelForm):
    consent = forms.BooleanField(label="Acepto compartir este contenido con los miembros registrados del piloto, tras revisión del mentor.")
    class Meta:
        model = CommunityPost
        fields = ["alias", "kind", "title", "body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 5})}


class CommentForm(forms.ModelForm):
    consent = forms.BooleanField(label="Acepto compartir este comentario después de la revisión.")
    class Meta:
        model = CommunityComment
        fields = ["alias", "body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 3})}


class ReportForm(forms.ModelForm):
    class Meta:
        model = CommunityReport
        fields = ["reason"]
        widgets = {"reason": forms.Textarea(attrs={"rows": 2})}


@login_required
@require_http_methods(["GET", "POST"])
def community_home(request):
    if not has_access(request.user):
        return redirect("dashboard")
    form = PostForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        if CommunityPost.objects.filter(user=request.user, created_at__date=timezone.localdate()).count() >= 5:
            form.add_error(None, "Máximo de cinco publicaciones al día.")
        else:
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, "Publicación enviada a revisión. Aún no es visible para otros miembros.")
            return redirect("community_home")
    category = request.GET.get("kind", "")
    feed = CommunityPost.objects.filter(status=CommunityPost.Status.PUBLISHED).annotate(
        reaction_count=Count("reactions", distinct=True),
        comment_count=Count("comments", filter=Q(comments__status=CommunityPost.Status.PUBLISHED), distinct=True),
        reacted=Exists(CommunityReaction.objects.filter(post=OuterRef("pk"), user=request.user))
    ).order_by("-published_at", "-pk")
    if category in CommunityPost.Kind.values:
        feed = feed.filter(kind=category)
    page = Paginator(feed, 12).get_page(request.GET.get("page"))
    return render(request, "core/community.html", {
        "form": form, "page": page, "category": category, "categories": CommunityPost.Kind.choices,
        "my_posts": CommunityPost.objects.filter(user=request.user)[:10], "progress": progress_summary(request.user),
        "mentor": can_mentor(request.user),
    })


@login_required
@require_http_methods(["GET", "POST"])
def community_detail(request, post_id):
    if not has_access(request.user):
        return redirect("dashboard")
    post = get_object_or_404(CommunityPost, pk=post_id, status=CommunityPost.Status.PUBLISHED)
    form = CommentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        if CommunityComment.objects.filter(user=request.user, created_at__date=timezone.localdate()).count() >= 15:
            form.add_error(None, "Máximo de quince comentarios al día.")
        else:
            comment = form.save(commit=False)
            comment.post = post
            comment.user = request.user
            comment.save()
            messages.success(request, "Comentario enviado a revisión.")
            return redirect("community_detail", post_id=post.pk)
    comments = post.comments.filter(Q(status=CommunityPost.Status.PUBLISHED) | Q(user=request.user, status=CommunityPost.Status.PENDING))
    page = Paginator(comments, 20).get_page(request.GET.get("page"))
    return render(request, "core/community_detail.html", {"post": post, "form": form, "page": page,
        "report_form": ReportForm(), "reacted": post.reactions.filter(user=request.user).exists(),
        "reaction_count": post.reactions.count()})


@login_required
@require_POST
def community_react(request, post_id):
    if not has_access(request.user):
        return redirect("dashboard")
    post = get_object_or_404(CommunityPost, pk=post_id, status=CommunityPost.Status.PUBLISHED)
    if post.user_id != request.user.pk:
        if request.POST.get("state") == "add":
            CommunityReaction.objects.get_or_create(post=post, user=request.user)
        elif request.POST.get("state") == "remove":
            CommunityReaction.objects.filter(post=post, user=request.user).delete()
    return redirect("community_detail", post_id=post.pk)


@login_required
@require_POST
def community_report(request, post_id):
    if not has_access(request.user):
        return redirect("dashboard")
    post = get_object_or_404(CommunityPost, pk=post_id, status=CommunityPost.Status.PUBLISHED)
    form = ReportForm(request.POST)
    if form.is_valid():
        CommunityReport.objects.update_or_create(post=post, reporter=request.user, defaults={"reason": form.cleaned_data["reason"], "resolved": False})
        messages.success(request, "Reporte privado enviado al moderador.")
    else:
        messages.error(request, "Indica un motivo válido de hasta 400 caracteres.")
    return redirect("community_detail", post_id=post.pk)


@login_required
@require_POST
def community_withdraw(request, post_id):
    if not has_access(request.user):
        return redirect("dashboard")
    post = get_object_or_404(CommunityPost, pk=post_id, user=request.user)
    post.status = CommunityPost.Status.HIDDEN
    post.save(update_fields=["status"])
    return redirect("community_home")


@login_required
@require_POST
def community_withdraw_comment(request, comment_id):
    if not has_access(request.user):
        return redirect("dashboard")
    comment = get_object_or_404(CommunityComment, pk=comment_id, user=request.user, post__status=CommunityPost.Status.PUBLISHED)
    comment.status = CommunityPost.Status.HIDDEN
    comment.save(update_fields=["status"])
    return redirect("community_detail", post_id=comment.post_id)


@login_required
@require_http_methods(["GET", "POST"])
def community_moderation(request):
    if not can_mentor(request.user):
        raise PermissionDenied
    if request.method == "POST":
        action = request.POST.get("action")
        target = request.POST.get("target")
        pk = request.POST.get("id", "")
        if not pk.isdigit():
            messages.error(request, "Elemento inválido.")
        elif target == "post" and action in ("publish", "hide"):
            post = get_object_or_404(CommunityPost, pk=int(pk))
            # Hidden posts include author withdrawals: they are never republished by a mentor.
            if action == "publish" and post.status == CommunityPost.Status.PENDING:
                CommunityPost.objects.filter(pk=post.pk, status=CommunityPost.Status.PENDING).update(status=CommunityPost.Status.PUBLISHED, published_at=timezone.now())
            elif action == "hide":
                post.status = CommunityPost.Status.HIDDEN
                post.save(update_fields=["status"])
                CommunityReport.objects.filter(post=post, resolved=False).update(resolved=True)
        elif target == "comment" and action in ("publish", "hide"):
            comment = get_object_or_404(CommunityComment, pk=int(pk), post__status=CommunityPost.Status.PUBLISHED)
            if action == "publish":
                CommunityComment.objects.filter(pk=comment.pk, status=CommunityPost.Status.PENDING).update(status=CommunityPost.Status.PUBLISHED)
            else:
                comment.status = CommunityPost.Status.HIDDEN
                comment.save(update_fields=["status"])
        elif target == "report" and action == "resolve":
            CommunityReport.objects.filter(pk=int(pk), resolved=False).update(resolved=True)
        return redirect("community_moderation")
    pending = Paginator(CommunityPost.objects.filter(status=CommunityPost.Status.PENDING), 20).get_page(request.GET.get("posts"))
    comments = Paginator(CommunityComment.objects.filter(status=CommunityPost.Status.PENDING, post__status=CommunityPost.Status.PUBLISHED).select_related("post"), 20).get_page(request.GET.get("comments"))
    reports = Paginator(CommunityReport.objects.filter(resolved=False).select_related("post"), 20).get_page(request.GET.get("reports"))
    published = Paginator(CommunityPost.objects.filter(status=CommunityPost.Status.PUBLISHED), 20).get_page(request.GET.get("published"))
    published_comments = Paginator(CommunityComment.objects.filter(status=CommunityPost.Status.PUBLISHED, post__status=CommunityPost.Status.PUBLISHED).select_related("post"), 20).get_page(request.GET.get("published_comments"))
    return render(request, "core/community_moderation.html", {"pending":pending, "comments":comments, "reports":reports, "published":published, "published_comments":published_comments})
