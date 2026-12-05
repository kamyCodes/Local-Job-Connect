def test_login_page_loads(client):
    """Test that the login page renders successfully."""
    response = client.get('/login')
    assert response.status_code == 200
    assert b'Login' in response.data

def test_signup_page_loads(client):
    """Test that the signup page renders successfully."""
    response = client.get('/register')
    assert response.status_code == 200
    assert b'Create Account' in response.data

def test_successful_login(client, test_user):
    """Test that a registered user can log in."""
    response = client.post('/login', data={
        'email': 'test@example.com',
        'password': 'password123'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    # On successful login for a seeker, they should be redirected to the seeker dashboard
    # The dashboard might have specific text. We'll check for the URL or common text.
    assert b'Dashboard' in response.data or response.request.path == '/seeker/dashboard'

def test_invalid_login(client, test_user):
    """Test login fails with incorrect password."""
    response = client.post('/login', data={
        'email': 'test@example.com',
        'password': 'wrongpassword'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    # Depending on flash messages, it should say invalid email or password
    assert b'Incorrect password' in response.data or b'Login' in response.data
