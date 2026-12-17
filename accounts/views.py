from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import Group, User
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.contrib.auth import update_session_auth_hash
from django.shortcuts import redirect, render


@login_required
def change_password(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed successfully.")
        return redirect("dashboard")
    return render(request, "accounts/change_password.html", {"form": form})


def is_administrator(user):
    return user.is_superuser or user.groups.filter(name="Administrator").exists()


@user_passes_test(is_administrator)
def user_management(request):
    users = User.objects.select_related().all().order_by("username")
    groups = Group.objects.all()
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        role = request.POST.get("role")
        if username and password:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(password)
            user.is_staff = role == "Administrator"
            user.save()
            user.groups.clear()
            group, _ = Group.objects.get_or_create(name=role)
            user.groups.add(group)
            messages.success(request, f"User {username} saved.")
            return redirect("user_management")
    return render(request, "accounts/user_management.html", {"users": users, "groups": groups})

# Create your views here.
