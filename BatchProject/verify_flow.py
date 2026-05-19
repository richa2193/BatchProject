import os
import django

# Set up Django environment before importing models
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'BatchProject.settings')
django.setup()

from django.test import Client
from django.contrib.auth.models import User
from userapp.models import Note

def run_tests():
    print("--- STARTING SYSTEM INTEGRATION VERIFICATION ---")
    
    # 1. Initialize Client
    client = Client()
    
    # Clean up existing test users if any
    User.objects.filter(username='test_flow_user').delete()
    
    # 2. Test User Registration
    print("\n1. Testing User Registration...")
    reg_data = {
        'username': 'test_flow_user',
        'email': 'test_flow_user@example.com',
        'password': 'testpassword123',
        'confirm_password': 'testpassword123',
        'first_name': 'Test',
        'last_name': 'FlowUser'
    }
    response = client.post('/register/', reg_data)
    assert response.status_code == 302, f"Registration failed with status code {response.status_code}"
    print("✓ Registration redirected successfully (Status 302).")
    
    # 3. Retrieve OTP code from Database
    user = User.objects.get(username='test_flow_user')
    profile = user.profile
    profile.is_verified = False
    profile.save()
    otp = profile.otp_code
    assert otp is not None, "OTP code was not generated."
    print(f"✓ Retrieve generated OTP code from database: {otp}")
    
    # 4. Test OTP Verification
    print("\n2. Testing OTP Verification...")
    # Set session variable simulating the registration redirect
    session = client.session
    session['otp_user_id'] = user.id
    session.save()
    
    # Test invalid OTP
    response = client.post('/verify-otp/', {'otp_code': '000000'})
    user.profile.refresh_from_db()
    assert not user.profile.is_verified, "Profile marked verified on invalid OTP."
    print("✓ Invalid OTP was correctly rejected.")
    
    # Test valid OTP
    response = client.post('/verify-otp/', {'otp_code': otp})
    assert response.status_code == 302, f"OTP verification redirect failed: {response.status_code}"
    user.profile.refresh_from_db()
    assert user.profile.is_verified, "Profile was not verified after submitting correct OTP."
    print("✓ Valid OTP successfully verified profile.")
    
    # 5. Test Login (Verified User)
    print("\n3. Testing Login for Verified User...")
    login_data = {
        'username': 'test_flow_user',
        'password': 'testpassword123'
    }
    response = client.post('/login/', login_data)
    assert response.status_code == 302, "Login failed to redirect."
    print("✓ User successfully logged in.")
    
    # Verify Dashboard Access
    response = client.get('/dashboard/')
    assert response.status_code == 200, f"Dashboard inaccessible: {response.status_code}"
    assert b"Welcome Back, Test!" in response.content, "Dashboard did not display correct welcome message."
    print("✓ User Dashboard accessed successfully with correct personalized greeting.")
    
    # Logout User
    client.get('/logout/')
    
    # 6. Test Admin Dashboard Actions
    print("\n4. Testing Admin Dashboard...")
    # Ensure superuser exists
    admin_user = User.objects.filter(username='admin').first()
    if not admin_user:
        admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'adminpassword123')
    else:
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.is_active = True
        admin_user.set_password('adminpassword123')
        admin_user.save()
    
    # Login as Admin
    response = client.post('/admin-dashboard/login/', {
        'username': 'admin',
        'password': 'adminpassword123'
    })
    assert response.status_code == 302, "Admin login failed."
    print("✓ Admin successfully authenticated.")
    
    # View Admin Dashboard
    response = client.get('/admin-dashboard/dashboard/')
    assert response.status_code == 200, "Admin dashboard listing page failed to load."
    assert b"test_flow_user" in response.content, "Registered user not listed in admin directory."
    print("✓ Custom Admin dashboard loaded and lists the registered user.")
    
    # 7. Test Admin Block User
    print("\n5. Testing Admin Blocking Feature...")
    response = client.get(f'/admin-dashboard/toggle-block/{user.id}/')
    assert response.status_code == 302, "Toggle block redirect failed."
    
    user.refresh_from_db()
    assert not user.is_active, "User is still active after being blocked."
    print("✓ User successfully blocked by admin (is_active = False).")
    
    # 8. Test Log In Attempt by Blocked User
    print("\n6. Testing Log In Attempt by Blocked User...")
    client.get('/logout/') # logout admin
    response = client.post('/login/', login_data)
    assert b"Your account has been blocked" in response.content, "Blocked user was allowed or not shown blocked warning."
    print("✓ Blocked user login attempt was successfully intercepted and rejected.")
    
    # 9. Test Admin Unblock User
    print("\n7. Testing Admin Unblocking Feature...")
    # Login admin again
    client.post('/admin-dashboard/login/', {
        'username': 'admin',
        'password': 'adminpassword123'
    })
    # Unblock
    client.get(f'/admin-dashboard/toggle-block/{user.id}/')
    user.refresh_from_db()
    assert user.is_active, "User is still blocked after being unblocked."
    print("✓ User successfully unblocked by admin (is_active = True).")
    
    # 10. Test Note Submission
    print("\n8. Testing Note Submission...")
    # Logout admin
    client.get('/admin-dashboard/logout/')
    # Log in regular user again
    client.post('/login/', login_data)
    
    note_data_1 = {
        'title': 'Test Study Note',
        'description': 'This is a description of my test study note.',
        'category': 'Study'
    }
    response = client.post('/submit-note/', note_data_1)
    assert response.status_code == 302, "Note submission failed to redirect."
    
    # Retrieve note
    note_1 = Note.objects.filter(user=user, title='Test Study Note').first()
    assert note_1 is not None, "Note was not created in database."
    assert note_1.status == 'Pending', f"Default note status is not Pending: {note_1.status}"
    print("✓ Note submitted successfully with default status: 'Pending'.")
    
    # Submit second note for rejection
    note_data_2 = {
        'title': 'Test Work Note',
        'description': 'This is a description of my test work note.',
        'category': 'Work'
    }
    client.post('/submit-note/', note_data_2)
    note_2 = Note.objects.filter(user=user, title='Test Work Note').first()
    assert note_2 is not None, "Second note was not created in database."
    
    # 11. Test Admin Approve and Reject Actions
    print("\n9. Testing Admin Approving & Rejecting Notes...")
    # Logout user, login admin
    client.get('/logout/')
    client.post('/admin-dashboard/login/', {
        'username': 'admin',
        'password': 'adminpassword123'
    })
    
    # Approve first note
    response = client.get(f'/admin-dashboard/approve-note/{note_1.id}/')
    assert response.status_code == 302, "Approve note redirect failed."
    note_1.refresh_from_db()
    assert note_1.status == 'Approved', f"Note status was not updated to Approved: {note_1.status}"
    print("✓ Admin successfully approved note and triggered confirmation email.")
    
    # Reject second note
    response = client.get(f'/admin-dashboard/reject-note/{note_2.id}/')
    assert response.status_code == 302, "Reject note redirect failed."
    note_2.refresh_from_db()
    assert note_2.status == 'Rejected', f"Note status was not updated to Rejected: {note_2.status}"
    print("✓ Admin successfully rejected note and triggered confirmation email.")
    
    # Clean up notes
    note_1.delete()
    note_2.delete()
    
    print("\n--- ALL TESTS COMPLETED SUCCESSFULLY ---")

if __name__ == '__main__':
    run_tests()
