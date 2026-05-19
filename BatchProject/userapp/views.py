from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from .models import Profile, Note

def send_otp_email(user, otp, subject):
    html_content = render_to_string('userapp/email_otp.html', {
        'username': user.username,
        'otp': otp
    })
    text_content = strip_tags(html_content)
    
    email_msg = EmailMultiAlternatives(
        subject=subject,
        body=text_content,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email]
    )
    email_msg.attach_alternative(html_content, "text/html")
    email_msg.send(fail_silently=False)

def send_note_status_email(note):
    subject = f"Note Review Status Update - {note.title}"
    html_content = render_to_string('userapp/email_note_status.html', {
        'username': note.user.username,
        'note_title': note.title,
        'category': note.category,
        'created_at': note.created_at,
        'status': note.status
    })
    text_content = strip_tags(html_content)
    
    email_msg = EmailMultiAlternatives(
        subject=subject,
        body=text_content,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[note.user.email]
    )
    email_msg.attach_alternative(html_content, "text/html")
    email_msg.send(fail_silently=True)



def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        first_name = request.POST.get('first_name', '')
        last_name = request.POST.get('last_name', '')

        # Input validations
        if not username or not email or not password:
            messages.error(request, 'Please fill in all required fields.')
            return render(request, 'userapp/register.html')
            
        if password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'userapp/register.html')

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username is already taken.')
            return render(request, 'userapp/register.html')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email is already registered.')
            return render(request, 'userapp/register.html')

        try:
            # Create user
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name
            )
            # Profile is automatically created by signal. Let's get it.
            profile = user.profile
            otp = profile.generate_otp()

            # Send OTP email
            send_otp_email(user, otp, 'Verify your Account - OTP Code')

            # Store user ID in session for verification
            request.session['otp_user_id'] = user.id
            messages.success(request, 'Registration successful! Please enter the OTP sent to your email.')
            return redirect('verify_otp')
            
        except Exception as e:
            messages.error(request, f'An error occurred: {str(e)}')
            return render(request, 'userapp/register.html')

    return render(request, 'userapp/register.html')

def verify_otp_view(request):
    user_id = request.session.get('otp_user_id')
    if not user_id:
        messages.error(request, 'No active verification session. Please register or login.')
        return redirect('register')

    try:
        user = User.objects.get(id=user_id)
        profile = user.profile
    except User.DoesNotExist:
        messages.error(request, 'User not found.')
        return redirect('register')

    if request.method == 'POST':
        otp_code = request.POST.get('otp_code')
        if not otp_code:
            messages.error(request, 'Please enter the OTP.')
            return render(request, 'userapp/verify_otp.html', {'email': user.email})

        if profile.is_otp_valid(otp_code):
            profile.is_verified = True
            profile.save()
            # Clear session
            del request.session['otp_user_id']
            messages.success(request, 'Email verified successfully! You can now log in.')
            return redirect('user_login')
        else:
            messages.error(request, 'Invalid or expired OTP. Please try again.')

    return render(request, 'userapp/verify_otp.html', {'email': user.email})

def resend_otp_view(request):
    user_id = request.session.get('otp_user_id')
    if not user_id:
        messages.error(request, 'No active verification session.')
        return redirect('register')

    try:
        user = User.objects.get(id=user_id)
        profile = user.profile
        otp = profile.generate_otp()

        # Send email
        send_otp_email(user, otp, 'Verify your Account - New OTP Code')
        messages.success(request, 'A new OTP has been sent to your email.')
    except Exception as e:
        messages.error(request, f'Failed to resend OTP: {str(e)}')

    return redirect('verify_otp')

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        if not username or not password:
            messages.error(request, 'Please fill in all fields.')
            return render(request, 'userapp/login.html')

        # Check if user is blocked first
        check_user = User.objects.filter(username=username).first()
        if check_user and not check_user.is_active:
            messages.error(request, 'Your account has been blocked by the administrator.')
            return render(request, 'userapp/login.html')

        user = authenticate(request, username=username, password=password)

        if user is not None:

            # Check email verification status
            profile, created = Profile.objects.get_or_create(user=user)
            if not profile.is_verified:
                # Generate new OTP and redirect to verification
                otp = profile.generate_otp()
                send_otp_email(user, otp, 'Verify your Account - OTP Code')
                
                request.session['otp_user_id'] = user.id
                messages.info(request, 'Please verify your email address. A verification OTP has been sent.')
                return redirect('verify_otp')

            # Log user in
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')

    return render(request, 'userapp/login.html')

@login_required(login_url='user_login')
def dashboard_view(request):
    # Just in case a blocked or unverified user reaches here
    if not request.user.is_active:
        logout(request)
        messages.error(request, 'Your account has been blocked.')
        return redirect('user_login')
        
    profile = getattr(request.user, 'profile', None)
    if not profile or not profile.is_verified:
        logout(request)
        messages.error(request, 'Please verify your account first.')
        return redirect('user_login')

    # Fetch notes belonging to this user
    user_notes = Note.objects.filter(user=request.user).order_by('-created_at')
    
    total_notes = user_notes.count()
    approved_notes = user_notes.filter(status='Approved').count()
    pending_notes = user_notes.filter(status='Pending').count()
    rejected_notes = user_notes.filter(status='Rejected').count()

    return render(request, 'userapp/dashboard.html', {
        'profile': profile,
        'notes': user_notes,
        'categories': [choice[0] for choice in Note.CATEGORY_CHOICES],
        'total_notes': total_notes,
        'approved_notes': approved_notes,
        'pending_notes': pending_notes,
        'rejected_notes': rejected_notes,
    })

@login_required(login_url='user_login')
def submit_note_view(request):
    if not request.user.is_active:
        logout(request)
        messages.error(request, 'Your account has been blocked.')
        return redirect('user_login')
        
    profile = getattr(request.user, 'profile', None)
    if not profile or not profile.is_verified:
        logout(request)
        messages.error(request, 'Please verify your account first.')
        return redirect('user_login')

    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        category = request.POST.get('category', 'Personal')
        uploaded_file = request.FILES.get('file')

        if not title or not description:
            messages.error(request, 'Title and Description are required.')
            return redirect('dashboard')

        try:
            Note.objects.create(
                user=request.user,
                title=title,
                description=description,
                category=category,
                file=uploaded_file,
                status='Pending'
            )
            messages.success(request, 'Note submitted successfully! It is pending administrator approval.')
        except Exception as e:
            messages.error(request, f'Failed to submit note: {str(e)}')

    return redirect('dashboard')

def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out.')
    return redirect('user_login')

from django.http import JsonResponse
def dev_latest_otp(request):
    if not settings.DEBUG:
        return JsonResponse({'error': 'Not allowed'}, status=403)
    latest_profile = Profile.objects.order_by('-otp_created_at').first()
    if latest_profile:
        return JsonResponse({
            'username': latest_profile.user.username,
            'otp_code': latest_profile.otp_code
        })
    return JsonResponse({'error': 'No OTP found'}, status=404)

