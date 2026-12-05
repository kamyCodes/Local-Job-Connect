from models import User, JobPosting

def test_user_password_hashing(app):
    """Test that passwords are hashed and can be checked correctly."""
    with app.app_context():
        u = User(email='hash_test@example.com', role='seeker', full_name='Hash Test', zip_code=11111)
        u.set_password('supersecret')
        
        assert getattr(u, 'password', None) is None
        assert u.password_hash is not None
        assert u.check_password('supersecret') is True
        assert u.check_password('wrongpassword') is False

def test_user_creation(app, test_user):
    """Test basic user creation and attribute access."""
    with app.app_context():
        user = User.query.filter_by(email='test@example.com').first()
        assert user is not None
        assert user.role == 'job_seeker'
        assert user.full_name == 'Test User'

def test_job_posting_relationship(app, test_user):
    """Test creating a job posting linked to a user (employer)."""
    from extensions import db
    
    with app.app_context():
        # Change role to employer for this test logic
        user = User.query.filter_by(email='test@example.com').first()
        user.role = 'employer'
        
        job = JobPosting(
            employer_id=user.id,
            title='Software Engineer',
            description='Test Job Description',
            category='IT',
            street_address='123 Tech Lane',
            city='Techville',
            zip_code=99999,
            latitude=0.0,
            longitude=0.0
        )
        db.session.add(job)
        db.session.commit()
        
        assert job.id is not None
        assert job.employer.email == 'test@example.com'
        assert len(user.job_postings) == 1
        assert user.job_postings[0].title == 'Software Engineer'
