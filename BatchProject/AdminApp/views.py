from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from userapp.models import Profile, Note
from userapp.views import send_note_status_email

def staff_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            messages.error(request, "Access denied. Administrative access required.")
            return redirect('admin_login')
        return view_func(request, *args, **kwargs)
    return wrapper

def admin_login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('admin_dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        if not username or not password:
            messages.error(request, "Please enter both username and password.")
            return render(request, 'AdminApp/admin_login.html')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            if user.is_staff:
                login(request, user)
                messages.success(request, f"Welcome Administrator, {user.username}!")
                return redirect('admin_dashboard')
            else:
                messages.error(request, "Access denied. You do not have administrator privileges.")
        else:
            messages.error(request, "Invalid administrator credentials.")

    return render(request, 'AdminApp/admin_login.html')

@staff_required
def admin_dashboard_view(request):
    # Fetch all users except the current logged-in superuser/admin to prevent self-blocking
    users = User.objects.all().order_by('-date_joined')
    notes = Note.objects.all().order_by('-created_at')
    return render(request, 'AdminApp/admin_dashboard.html', {
        'users_list': users,
        'notes_list': notes
    })

@staff_required
def admin_toggle_block_view(request, user_id):
    user_to_toggle = get_object_or_404(User, id=user_id)
    
    # Prevent self-blocking
    if user_to_toggle == request.user:
        messages.error(request, "You cannot block yourself.")
        return redirect('admin_dashboard')

    user_to_toggle.is_active = not user_to_toggle.is_active
    user_to_toggle.save()

    status = "unblocked" if user_to_toggle.is_active else "blocked"
    messages.success(request, f"User {user_to_toggle.username} has been {status} successfully.")
    return redirect('admin_dashboard')

@staff_required
def admin_edit_user_view(request, user_id):
    user_to_edit = get_object_or_404(User, id=user_id)
    profile = get_object_or_404(Profile, user=user_to_edit)

    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name', '')
        last_name = request.POST.get('last_name', '')
        is_active = request.POST.get('is_active') == 'on'

        # Basic validation
        if not username or not email:
            messages.error(request, "Username and Email are required.")
            return render(request, 'AdminApp/admin_edit_user.html', {'edit_user': user_to_edit, 'profile': profile})

        # Check unique constraint
        if User.objects.filter(username=username).exclude(id=user_id).exists():
            messages.error(request, "Username is already taken by another user.")
            return render(request, 'AdminApp/admin_edit_user.html', {'edit_user': user_to_edit, 'profile': profile})

        if User.objects.filter(email=email).exclude(id=user_id).exists():
            messages.error(request, "Email is already registered to another user.")
            return render(request, 'AdminApp/admin_edit_user.html', {'edit_user': user_to_edit, 'profile': profile})

        try:
            user_to_edit.username = username
            user_to_edit.email = email
            user_to_edit.first_name = first_name
            user_to_edit.last_name = last_name
            
            # Don't let an admin accidentally block themselves from here
            if user_to_edit != request.user:
                user_to_edit.is_active = is_active
                
            user_to_edit.save()

            messages.success(request, f"User {user_to_edit.username} info updated successfully.")
            return redirect('admin_dashboard')
        except Exception as e:
            messages.error(request, f"Failed to update user: {str(e)}")

    return render(request, 'AdminApp/admin_edit_user.html', {'edit_user': user_to_edit, 'profile': profile})

@staff_required
def admin_logout_view(request):
    logout(request)
    messages.success(request, "Logged out of admin panel.")
    return redirect('admin_login')

@staff_required
def admin_approve_note_view(request, note_id):
    note = get_object_or_404(Note, id=note_id)
    note.status = 'Approved'
    note.save()
    send_note_status_email(note)
    messages.success(request, f"Note '{note.title}' has been Approved.")
    return redirect('admin_dashboard')

@staff_required
def admin_reject_note_view(request, note_id):
    note = get_object_or_404(Note, id=note_id)
    note.status = 'Rejected'
    note.save()
    send_note_status_email(note)
    messages.success(request, f"Note '{note.title}' has been Rejected.")
    return redirect('admin_dashboard')
