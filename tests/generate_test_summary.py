from docx import Document
from docx.shared import Pt, Inches

def create_document():
    doc = Document()
    
    # Title
    title = doc.add_heading('Local Job Connect - Testing Framework Summary', 0)
    title.alignment = 1  # Center
    
    # Introduction
    doc.add_heading('1. Overview', level=1)
    doc.add_paragraph(
        "This document outlines the testing framework that has been set up for the Local Job Connect application. "
        "The application uses Pytest and Pytest-Flask to run unit and integration tests against a Flask backend "
        "and SQLAlchemy database."
    )
    
    # Structure
    doc.add_heading('2. Test Directory Structure', level=1)
    doc.add_paragraph(
        "A new 'tests/' directory has been added to the root of the repository. "
        "It includes the following files:"
    )
    doc.add_paragraph("conftest.py: Contains reusable pytest fixtures (e.g., test app client, in-memory database setup).", style='List Bullet')
    doc.add_paragraph("test_models.py: Contains unit tests for the database models.", style='List Bullet')
    doc.add_paragraph("test_auth.py: Contains integration tests for the authentication flows.", style='List Bullet')
    
    # Summaries
    doc.add_heading('3. Test Summaries', level=1)
    
    doc.add_heading('3.1 Model Tests (test_models.py)', level=2)
    doc.add_paragraph("test_user_password_hashing:", style='List Bullet')
    p1 = doc.add_paragraph("Ensures that user passwords are automatically hashed when set, and that verification correctly checks the hashed value. It also validates that incorrect passwords fail verification.")
    p1.paragraph_format.left_indent = Inches(0.5)
    
    doc.add_paragraph("test_user_creation:", style='List Bullet')
    p2 = doc.add_paragraph("Tests basic model instantiation to ensure user objects are created and saved successfully in the database with the correct attributes.")
    p2.paragraph_format.left_indent = Inches(0.5)

    doc.add_paragraph("test_job_posting_relationship:", style='List Bullet')
    p3 = doc.add_paragraph("Verifies the SQLAlchemy relationship between a User (Employer) and a JobPosting, ensuring that job postings are correctly linked to an employer's ID.")
    p3.paragraph_format.left_indent = Inches(0.5)
    
    doc.add_heading('3.2 Authentication Tests (test_auth.py)', level=2)
    doc.add_paragraph("test_login_page_loads & test_signup_page_loads:", style='List Bullet')
    p4 = doc.add_paragraph("Checks that the /auth/login and /auth/signup GET endpoints successfully return HTTP 200 OK and render the expected HTML content.")
    p4.paragraph_format.left_indent = Inches(0.5)

    doc.add_paragraph("test_successful_login:", style='List Bullet')
    p5 = doc.add_paragraph("Simulates a POST request to /auth/login with valid credentials, verifying that the user is logged in and redirected successfully.")
    p5.paragraph_format.left_indent = Inches(0.5)
    
    doc.add_paragraph("test_invalid_login:", style='List Bullet')
    p6 = doc.add_paragraph("Simulates a POST request to /auth/login with invalid credentials to verify that login is rejected and an appropriate error or redirect is returned.")
    p6.paragraph_format.left_indent = Inches(0.5)

    doc.add_heading('4. How to Run Tests', level=1)
    doc.add_paragraph(
        "To run the test suite, ensure your virtual environment is active and all requirements are installed. "
        "Then run the following command from the root directory:"
    )
    doc.add_paragraph("python -m pytest tests/", style='Intense Quote')
    
    doc.save('Test_Framework_Summary.docx')
    print("Document successfully created at Test_Framework_Summary.docx")

if __name__ == '__main__':
    create_document()
