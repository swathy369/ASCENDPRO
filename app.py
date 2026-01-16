"""
AscendPro - Job Portal Application
Main Flask application with routes for authentication, dashboards, and resource management
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for, current_app
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
from datetime import datetime
import os
from database.database import db
from models import User
from models.applicant import Applicant
from models.company import Company
from models.admin import Admin
from models.vacancy import Vacancy
from models.resume import Resume
from models.application import Application
from models.feedback import Feedback
from models.complaint import Complaint
from models.notification import Notification
from utils.validators import validate_email, validate_password, validate_phone
from utils.file_handler import allowed_file, save_resume
from flask_wtf.csrf import CSRFProtect

# Optional dependencies (lazy imports to avoid import errors)
try:
    import pdfplumber  # type: ignore
except ImportError:
    pass

try:
    import spacy  # type: ignore
except ImportError:
    pass

# ============================================================================
# FLASK APPLICATION CONFIGURATION
# ============================================================================

app = Flask(__name__, static_folder='static', static_url_path='/static')

# Database Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ascendpro.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# File Upload Configuration
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
app.secret_key = 'ascendpro_secret'

csrf = CSRFProtect(app)

# Create upload folders
try:
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'resumes'), exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'company_logos'), exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'profile_pics'), exist_ok=True)
except Exception as e:
    print(f"Warning: Could not create upload directories: {e}")

# Initialize Database and Login Manager
db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    """Load user by ID from database for session management"""
    return User.query.get(int(user_id))

# Create all database tables
with app.app_context():
    db.create_all()

# ============================================================================
# ROLE-BASED ACCESS CONTROL DECORATOR
# ============================================================================

def role_required(*roles):
    """
    Decorator to enforce role-based access control.
    
    Usage:
        @role_required('admin', 'company')
        def some_route():
            ...
    
    Checks:
    - User must be authenticated
    - User role must be in the allowed roles
    
    Returns: 403 Forbidden if access denied
    """
    def decorator(func):
        @wraps(func)
        def decorated_function(*args, **kwargs):
            # Redirect to login if not authenticated
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            
            # Check if user has required role
            if current_user.role not in roles:
                return jsonify({'success': False, 'message': 'Access denied. Insufficient permissions'}), 403
            
            return func(*args, **kwargs)
        return decorated_function
    return decorator

# ============================================================================
# PUBLIC ROUTES - No Authentication Required
# ============================================================================

@app.route('/')
def home():
    """
    Home Page
    Displays landing page with overview of AscendPro
    Template: common/home.html
    """
    return render_template('common/home.html')

@app.route('/about')
def about():
    """
    About Page
    Displays information about AscendPro platform
    Template: common/about.html
    """
    return render_template('common/about.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    """
    Contact Form
    Allows users to send contact messages
    
    GET: Renders contact form
    POST: Processes contact submission
    
    Template: common/contact.html
    """
    if request.method == 'POST':
        try:
            data = request.get_json()
            name = data.get('name', '').strip()
            email = data.get('email', '').strip()
            message = data.get('message', '').strip()
            
            # Validation
            if not name or not email or not message:
                return jsonify({'success': False, 'message': 'All fields are required'}), 400
            
            if not validate_email(email):
                return jsonify({'success': False, 'message': 'Invalid email format'}), 400
            
            # TODO: Save to database or send email notification
            return jsonify({'success': True, 'message': 'Message sent successfully'}), 200
        except Exception as e:
            return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500
    
    return render_template('common/contact.html')

# ============================================================================
# AUTHENTICATION ROUTES - Login, Logout, Registration
# ============================================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """
    Unified Login Page for All Roles
    
    GET: Renders login form with role selector
    POST: Authenticates user credentials and role
    
    Validates:
    - Email format
    - Password is provided
    - Role is valid (applicant, company, admin)
    - Credentials match database
    
    Redirects to appropriate dashboard on success
    Template: common/login.html
    """
    if request.method == 'POST':
        try:
            data = request.get_json()
            email = data.get('email', '').strip()
            password = data.get('password', '')
            role = data.get('role', '').strip()
            
            # ===== VALIDATION =====
            if not email or not password or not role:
                return jsonify({'success': False, 'message': 'All fields required'}), 400
            
            if not validate_email(email):
                return jsonify({'success': False, 'message': 'Invalid email format'}), 400
            
            if role not in ['applicant', 'company', 'admin']:
                return jsonify({'success': False, 'message': 'Invalid role'}), 400
            
            # ===== AUTHENTICATION =====
            user = User.query.filter_by(email=email).first()
            
            if user and check_password_hash(user.password, password) and user.role == role:
                login_user(user)
                return jsonify({
                    'success': True, 
                    'message': 'Login successful', 
                    'redirect': url_for(f'{role}_dashboard')
                }), 200
            else:
                return jsonify({'success': False, 'message': 'Invalid credentials or role'}), 401
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500
    
    return render_template('common/login.html', csrf_token=request.cookies.get('csrf_token'))

@app.route('/logout')
@login_required
def logout():
    """
    Logout Route
    Clears user session and redirects to home
    
    Requires: User must be logged in
    """
    logout_user()
    return redirect(url_for('home'))

# ============================================================================
# APPLICANT REGISTRATION ROUTE
# ============================================================================

@app.route('/register/applicant', methods=['GET', 'POST'])
def register_applicant():
    """
    Applicant Registration
    Creates new applicant user account with profile
    
    GET: Renders applicant registration form
    POST: Validates and creates new applicant account
    
    Fields Required:
    - email (unique, valid format)
    - password (min 6 characters)
    - full_name (required)
    - phone (optional, 10-15 digits)
    
    Creates:
    - User record in users table
    - Applicant record in applicants table
    
    Auto-logs in user on success
    Template: common/register_application.html
    """
    if request.method == 'POST':
        try:
            data = request.get_json()
            email = data.get('email', '').strip()
            password = data.get('password', '')
            full_name = data.get('full_name', '').strip()
            phone = data.get('phone', '').strip()
            
            # ===== VALIDATION =====
            if not email or not password or not full_name:
                return jsonify({'success': False, 'message': 'Email, password, and full name are required'}), 400
            
            if not validate_email(email):
                return jsonify({'success': False, 'message': 'Invalid email format'}), 400
            
            if not validate_password(password):
                return jsonify({'success': False, 'message': 'Password must be at least 6 characters'}), 400
            
            if phone and not validate_phone(phone):
                return jsonify({'success': False, 'message': 'Invalid phone format'}), 400
            
            if User.query.filter_by(email=email).first():
                return jsonify({'success': False, 'message': 'Email already registered'}), 400

            # ===== CREATE USER AND APPLICANT RECORDS =====
            hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
            new_user = User(email=email, password=hashed_password, role='applicant')
            db.session.add(new_user)
            db.session.commit()

            # Create applicant profile linked to user
            applicant = Applicant(user_id=new_user.id, full_name=full_name, phone=phone)
            db.session.add(applicant)
            db.session.commit()
            
            # Auto-login and redirect to dashboard
            login_user(new_user)
            
            return jsonify({
                'success': True, 
                'message': 'Applicant registered successfully', 
                'redirect': url_for('applicant_dashboard')
            }), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500
            
    return render_template('common/register_application.html')

# ============================================================================
# COMPANY REGISTRATION ROUTE
# ============================================================================

@app.route('/register/company', methods=['GET', 'POST'])
def register_company():
    """
    Company Registration
    Creates new company user account with profile
    
    GET: Renders company registration form
    POST: Validates and creates new company account
    
    Fields Required:
    - email (unique, valid format)
    - password (min 6 characters)
    - company_name (required)
    - website (optional)
    
    Creates:
    - User record in users table
    - Company record in companies table
    
    Auto-logs in user on success
    Template: common/register_company.html
    """
    if request.method == 'POST':
        try:
            data = request.get_json()
            email = data.get('email', '').strip()
            password = data.get('password', '')
            company_name = data.get('company_name', '').strip()
            website = data.get('website', '').strip()

            # ===== VALIDATION =====
            if not email or not password or not company_name:
                return jsonify({'success': False, 'message': 'Email, password, and company name are required'}), 400

            if not validate_email(email):
                return jsonify({'success': False, 'message': 'Invalid email format'}), 400
            
            if not validate_password(password):
                return jsonify({'success': False, 'message': 'Password must be at least 6 characters'}), 400

            if User.query.filter_by(email=email).first():
                return jsonify({'success': False, 'message': 'Email already registered'}), 400

            # ===== CREATE USER AND COMPANY RECORDS =====
            hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
            new_user = User(email=email, password=hashed_password, role='company')
            db.session.add(new_user)
            db.session.commit()

            # Create company profile linked to user
            company = Company(user_id=new_user.id, company_name=company_name, website=website)
            db.session.add(company)
            db.session.commit()

            # Auto-login and redirect to dashboard
            login_user(new_user)

            return jsonify({
                'success': True, 
                'message': 'Company registered successfully', 
                'redirect': url_for('company_dashboard')
            }), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500

    return render_template('common/register_company.html')

# ============================================================================
# ADMIN REGISTRATION ROUTE
# ============================================================================

@app.route('/register/admin', methods=['GET', 'POST'])
def register_admin():
    """
    Admin Registration
    Creates new admin user account with profile
    
    GET: Renders admin registration form
    POST: Validates and creates new admin account
    
    Fields Required:
    - email (unique, valid format)
    - password (min 6 characters)
    - name (full name, required)
    
    Creates:
    - User record in users table
    - Admin record in admins table
    
    Auto-logs in user on success
    Template: common/register_admin.html
    """
    if request.method == 'POST':
        try:
            data = request.get_json()
            email = data.get('email', '').strip()
            password = data.get('password', '')
            name = data.get('name', '').strip()

            # ===== VALIDATION =====
            if not email or not password or not name:
                return jsonify({'success': False, 'message': 'Email, password, and name are required'}), 400

            if not validate_email(email):
                return jsonify({'success': False, 'message': 'Invalid email format'}), 400
            
            if not validate_password(password):
                return jsonify({'success': False, 'message': 'Password must be at least 6 characters'}), 400

            if User.query.filter_by(email=email).first():
                return jsonify({'success': False, 'message': 'Email already registered'}), 400

            # ===== CREATE USER AND ADMIN RECORDS =====
            hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
            new_user = User(email=email, password=hashed_password, role='admin')
            db.session.add(new_user)
            db.session.commit()

            # Create admin profile linked to user
            admin = Admin(user_id=new_user.id, name=name)
            db.session.add(admin)
            db.session.commit()

            # Auto-login and redirect to dashboard
            login_user(new_user)

            return jsonify({
                'success': True, 
                'message': 'Admin registered successfully', 
                'redirect': url_for('admin_dashboard')
            }), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500

    return render_template('common/register_admin.html')

# ============================================================================
# ADMIN DASHBOARD & ROUTES - Admin Only Routes
# ============================================================================

@app.route('/admin/dashboard')
@login_required
@role_required('admin')
def admin_dashboard():
    """
    Admin Dashboard - Main Control Panel
    
    Access: Admin only (@role_required('admin'))
    Displays:
    - Total applicants count
    - Total companies count
    - Total vacancies count
    - Total applications count
    - Pending complaints count
    
    Template: admin/dashboard.html
    """
    admin_user = Admin.query.filter_by(user_id=current_user.id).first()
    stats = {
        'total_applicants': Applicant.query.count(),
        'total_companies': Company.query.count(),
        'total_vacancies': Vacancy.query.count(),
        'total_applications': Application.query.count(),
        'pending_complaints': Complaint.query.filter_by(status='Open').count()
    }
    return render_template('admin/dashboard.html', admin=admin_user, stats=stats)

@app.route('/admin/applicant-approvals')
@login_required
@role_required('admin')
def applicant_approvals():
    """
    Applicant Approvals Page
    Lists all registered applicants for admin review
    
    Access: Admin only (@role_required('admin'))
    Template: admin/applicant-approvals.html
    """
    applicants = Applicant.query.all()
    return render_template('admin/applicant-approvals.html', applicants=applicants)

@app.route('/admin/company-approvals')
@login_required
@role_required('admin')
def company_approvals():
    """
    Company Approvals Page
    Lists all registered companies for admin review
    
    Access: Admin only (@role_required('admin'))
    Template: admin/company-approvals.html
    """
    companies = Company.query.all()
    return render_template('admin/company-approvals.html', companies=companies)

@app.route('/admin/manage-vacancies')
@login_required
@role_required('admin')
def manage_vacancies():
    """
    Manage Vacancies Page
    View and manage all job vacancies posted by companies
    
    Access: Admin only (@role_required('admin'))
    Template: admin/manage_vacancies.html
    """
    vacancies = Vacancy.query.all()
    return render_template('admin/manage_vacancies.html', vacancies=vacancies)

@app.route('/admin/monitor-resumes')
@login_required
@role_required('admin')
def monitor_resumes():
    """
    Monitor Resumes Page
    View and monitor all resumes uploaded by applicants
    
    Access: Admin only (@role_required('admin'))
    Template: admin/monitor_resumes.html
    """
    resumes = Resume.query.all()
    return render_template('admin/monitor_resumes.html', resumes=resumes)

@app.route('/admin/resume-report')
@login_required
@role_required('admin')
def resume_report():
    """
    Resume Analytics Report
    Display analytics and statistics about resumes
    
    Access: Admin only (@role_required('admin'))
    Template: admin/resume_report.html
    """
    resume_count = Resume.query.count()
    applicant_count = Applicant.query.count()
    return render_template('admin/resume_report.html', 
                         resume_count=resume_count, 
                         applicant_count=applicant_count)

@app.route('/admin/complaint')
@login_required
@role_required('admin')
def view_complaints():
    """
    Complaints/Issues Page
    View and manage complaints from applicants and companies
    
    Access: Admin only (@role_required('admin'))
    Template: admin/complaint.html
    """
    complaints = Complaint.query.all()
    return render_template('admin/complaint.html', complaints=complaints)

@app.route('/admin/complaint/<int:complaint_id>', methods=['POST'])
@login_required
@role_required('admin')
def resolve_complaint(complaint_id):
    """
    Resolve Complaint
    Update complaint status and add admin notes
    
    Access: Admin only (@role_required('admin'))
    POST Parameters:
    - status: In Progress, Resolved, Closed
    - notes: Admin notes/response
    
    Returns: JSON response
    """
    try:
        data = request.get_json()
        complaint = Complaint.query.get_or_404(complaint_id)
        complaint.status = data.get('status', 'In Progress')
        complaint.admin_notes = data.get('notes', '')
        if data.get('status') == 'Resolved':
            complaint.resolved_date = datetime.utcnow()
        db.session.commit()
        return jsonify({'success': True, 'message': 'Complaint updated'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/admin/setting')
@login_required
@role_required('admin')
def admin_settings():
    """
    Admin Settings Page
    Configure system settings and preferences
    
    Access: Admin only (@role_required('admin'))
    Template: admin/setting.html
    """
    return render_template('admin/setting.html')

# ============================================================================
# APPLICANT DASHBOARD & ROUTES - Applicant Only Routes
# ============================================================================

@app.route('/applicant/dashboard')
@login_required
@role_required('applicant')
def applicant_dashboard():
    """
    Applicant Dashboard - Main Profile Page
    
    Access: Applicant only (@role_required('applicant'))
    Displays:
    - Applicant profile information
    - Total applications submitted
    - Total resumes uploaded
    - Shortlist count
    
    Template: applicant/dashboard.html
    """
    applicant = Applicant.query.filter_by(user_id=current_user.id).first()
    stats = {
        'total_applications': Application.query.filter_by(applicant_id=applicant.id).count() if applicant else 0,
        'resumes': Resume.query.filter_by(applicant_id=applicant.id).count() if applicant else 0,
        'shortlisted': Application.query.filter_by(applicant_id=applicant.id, status='Shortlisted').count() if applicant else 0
    }
    return render_template('applicant/dashboard.html', applicant=applicant, stats=stats)

@app.route('/applicant/job-listings')
@login_required
@role_required('applicant')
def job_listings():
    """
    Job Listings Page
    Browse all available job vacancies
    
    Access: Applicant only (@role_required('applicant'))
    Template: applicant/job_listings.html
    """
    vacancies = Vacancy.query.all()
    return render_template('applicant/job_listings.html', vacancies=vacancies)

@app.route('/applicant/job-recommendations')
@login_required
@role_required('applicant')
def job_recommendations():
    """
    Job Recommendations Page
    Get personalized job recommendations based on profile
    
    Access: Applicant only (@role_required('applicant'))
    Template: applicant/job_recommendations.html
    """
    vacancies = Vacancy.query.limit(10).all()
    return render_template('applicant/job_recommendations.html', vacancies=vacancies)

@app.route('/applicant/resume-builder')
@login_required
@role_required('applicant')
def resume_builder():
    """
    Resume Builder
    Interactive tool to create and customize resumes
    
    Access: Applicant only (@role_required('applicant'))
    Template: applicant/resume_builder.html
    """
    return render_template('applicant/resume_builder.html')

@app.route('/applicant/resume-upload', methods=['POST'])
@login_required
@role_required('applicant')
def upload_resume():
    """
    Upload Resume
    Upload PDF resume file for profile
    
    Access: Applicant only (@role_required('applicant'))
    POST Parameters:
    - file: PDF file (max 16MB)
    
    Returns: JSON response with upload status
    """
    try:
        applicant = Applicant.query.filter_by(user_id=current_user.id).first()
        if not applicant:
            return jsonify({'success': False, 'message': 'Applicant profile not found'}), 404
        
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': 'No file part'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'message': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'message': 'Only PDF files are allowed'}), 400
        
        # Save resume file
        filepath = save_resume(file, applicant.id)
        
        # Create resume record in database
        resume = Resume(applicant_id=applicant.id, file_path=filepath)
        db.session.add(resume)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Resume uploaded successfully'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/applicant/apply/<int:vacancy_id>', methods=['POST'])
@login_required
@role_required('applicant')
def apply_job(vacancy_id):
    """
    Apply for Job
    Submit job application for a vacancy
    
    Access: Applicant only (@role_required('applicant'))
    Parameters:
    - vacancy_id: Target job vacancy ID
    
    Creates:
    - Application record
    - Notification for company
    
    Returns: JSON response
    """
    try:
        applicant = Applicant.query.filter_by(user_id=current_user.id).first()
        vacancy = Vacancy.query.get_or_404(vacancy_id)
        
        # Check if already applied
        existing = Application.query.filter_by(applicant_id=applicant.id, vacancy_id=vacancy_id).first()
        if existing:
            return jsonify({'success': False, 'message': 'Already applied for this job'}), 400
        
        # Create application record
        application = Application(applicant_id=applicant.id, vacancy_id=vacancy_id, status='Applied')
        db.session.add(application)
        
        # Create notification for company
        company = Company.query.get(vacancy.company_id)
        notification = Notification(
            user_id=company.user_id,
            title=f'New Application from {applicant.full_name}',
            message=f'{applicant.full_name} applied for {vacancy.job_title}',
            notification_type='application',
            related_id=application.id
        )
        db.session.add(notification)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Application submitted successfully'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/applicant/application-status')
@login_required
@role_required('applicant')
def application_status():
    """
    Application Status
    Track status of all submitted applications
    
    Access: Applicant only (@role_required('applicant'))
    Template: applicant/application_status.html
    """
    applicant = Applicant.query.filter_by(user_id=current_user.id).first()
    applications = Application.query.filter_by(applicant_id=applicant.id).all() if applicant else []
    return render_template('applicant/application_status.html', applications=applications)

@app.route('/applicant/resume-analysis')
@login_required
@role_required('applicant')
def resume_analysis():
    """
    Resume Analysis
    Get AI-powered analysis and recommendations for resume
    
    Access: Applicant only (@role_required('applicant'))
    Template: applicant/resume_analysis.html
    """
    applicant = Applicant.query.filter_by(user_id=current_user.id).first()
    return render_template('applicant/resume_analysis.html', applicant=applicant)

@app.route('/applicant/feedback')
@login_required
@role_required('applicant')
def applicant_feedback():
    """
    Feedback Page
    View feedback received from companies and admins
    
    Access: Applicant only (@role_required('applicant'))
    Template: applicant/feedback.html
    """
    feedback_list = Feedback.query.filter_by(receiver_id=current_user.id).all()
    return render_template('applicant/feedback.html', feedback=feedback_list)

@app.route('/applicant/notifications')
@login_required
@role_required('applicant')
def applicant_notifications():
    """
    Notifications Page
    View all notifications (applications, shortlists, messages)
    
    Access: Applicant only (@role_required('applicant'))
    Template: applicant/notifications.html
    """
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_date.desc()).all()
    return render_template('applicant/notifications.html', notifications=notifications)

# ============================================================================
# COMPANY DASHBOARD & ROUTES - Company Only Routes
# ============================================================================

@app.route('/company/dashboard')
@login_required
@role_required('company')
def company_dashboard():
    """
    Company Dashboard - Main Control Panel
    
    Access: Company only (@role_required('company'))
    Displays:
    - Company profile information
    - Total vacancies posted
    - Total applications received
    - Shortlisted candidates count
    
    Template: company/dashboard.html
    """
    company = Company.query.filter_by(user_id=current_user.id).first()
    stats = {
        'total_vacancies': Vacancy.query.filter_by(company_id=company.id).count() if company else 0,
        'total_applications': Application.query.join(Vacancy).filter(Vacancy.company_id == company.id).count() if company else 0,
        'shortlisted': Application.query.join(Vacancy).filter(Vacancy.company_id == company.id, Application.status == 'Shortlisted').count() if company else 0
    }
    return render_template('company/dashboard.html', company=company, stats=stats)

@app.route('/company/add-vacancy', methods=['GET', 'POST'])
@login_required
@role_required('company')
def add_vacancy():
    """
    Add New Job Vacancy
    Create and post new job opening
    
    Access: Company only (@role_required('company'))
    
    GET: Render form
    POST: Create vacancy
    
    POST Parameters:
    - job_title: Job position name (required)
    - job_description: Full job description (required)
    - required_skills: Required skills (comma-separated)
    - location: Job location
    - salary_range: Salary range (e.g., "50k-70k")
    - closing_date: Application closing date
    
    Template: company/add_vacancy.html
    """
    if request.method == 'POST':
        try:
            company = Company.query.filter_by(user_id=current_user.id).first()
            data = request.get_json()
            
            vacancy = Vacancy(
                company_id=company.id,
                job_title=data.get('job_title'),
                job_description=data.get('job_description'),
                required_skills=data.get('required_skills'),
                location=data.get('location'),
                salary_range=data.get('salary_range'),
                closing_date=data.get('closing_date')
            )
            db.session.add(vacancy)
            db.session.commit()
            
            return jsonify({'success': True, 'message': 'Vacancy created successfully'}), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500
    
    return render_template('company/add_vacancy.html')

@app.route('/company/manage-vacancies')
@login_required
@role_required('company')
def manage_company_vacancies():
    """
    Manage Vacancies Page
    View and edit all posted job vacancies
    
    Access: Company only (@role_required('company'))
    Template: company/manage_vacancies.html
    """
    company = Company.query.filter_by(user_id=current_user.id).first()
    vacancies = Vacancy.query.filter_by(company_id=company.id).all() if company else []
    return render_template('company/manage_vacancies.html', vacancies=vacancies)

@app.route('/company/view-applicants')
@login_required
@role_required('company')
def view_applicants():
    """
    View Applicants Page
    View all applicants for company's job postings
    
    Access: Company only (@role_required('company'))
    Template: company/view_applicants.html
    """
    company = Company.query.filter_by(user_id=current_user.id).first()
    applicants = []
    if company:
        vacancies = Vacancy.query.filter_by(company_id=company.id).all()
        for vacancy in vacancies:
            apps = Application.query.filter_by(vacancy_id=vacancy.id).all()
            for app in apps:
                applicants.append({'application': app, 'vacancy': vacancy})
    
    return render_template('company/view_applicants.html', applicants=applicants)

@app.route('/company/shortlist/<int:application_id>', methods=['POST'])
@login_required
@role_required('company')
def shortlist_candidate(application_id):
    """
    Shortlist Candidate
    Move applicant to shortlist and send notification
    
    Access: Company only (@role_required('company'))
    Parameters:
    - application_id: Target application ID
    
    Creates:
    - Updates application status to 'Shortlisted'
    - Creates notification for applicant
    
    Returns: JSON response
    """
    try:
        application = Application.query.get_or_404(application_id)
        application.status = 'Shortlisted'
        db.session.commit()
        
        # Create notification for applicant
        applicant = Applicant.query.get(application.applicant_id)
        vacancy = Vacancy.query.get(application.vacancy_id)
        company = Company.query.get(vacancy.company_id)
        notification = Notification(
            user_id=applicant.user_id,
            title=f'Shortlisted for {vacancy.job_title}',
            message=f'You have been shortlisted for {vacancy.job_title} at {company.company_name}',
            notification_type='shortlisted',
            related_id=application_id
        )
        db.session.add(notification)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Candidate shortlisted'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/company/shortlist-candidates')
@login_required
@role_required('company')
def shortlist_candidates():
    """
    Shortlist Candidates Page
    View and manage shortlisted candidates
    
    Access: Company only (@role_required('company'))
    Template: company/shortlist_candidates.html
    """
    company = Company.query.filter_by(user_id=current_user.id).first()
    shortlisted = []
    if company:
        vacancies = Vacancy.query.filter_by(company_id=company.id).all()
        for vacancy in vacancies:
            apps = Application.query.filter_by(vacancy_id=vacancy.id, status='Shortlisted').all()
            for app in apps:
                shortlisted.append({'application': app, 'vacancy': vacancy})
    
    return render_template('company/shortlist_candidates.html', candidates=shortlisted)

@app.route('/company/company-approval')
@login_required
@role_required('company')
def company_approval():
    """
    Company Approval Status Page
    Track company registration approval status
    
    Access: Company only (@role_required('company'))
    Template: company/company_approval.html
    """
    company = Company.query.filter_by(user_id=current_user.id).first()
    return render_template('company/company_approval.html', company=company)

@app.route('/company/feedback')
@login_required
@role_required('company')
def company_feedback():
    """
    Feedback Page
    View feedback and ratings from applicants
    
    Access: Company only (@role_required('company'))
    Template: company/feedback.html
    """
    feedback_list = Feedback.query.filter_by(receiver_id=current_user.id).all()
    return render_template('company/feedback.html', feedback=feedback_list)

@app.route('/company/notifications')
@login_required
@role_required('company')
def company_notifications():
    """
    Notifications Page
    View all notifications (new applications, messages)
    
    Access: Company only (@role_required('company'))
    Template: company/notifications.html
    """
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_date.desc()).all()
    return render_template('company/notifications.html', notifications=notifications)

# ============================================================================
# ERROR HANDLERS - Global error handling
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    """Handle 404 Not Found errors"""
    return jsonify({'success': False, 'message': 'Resource not found'}), 404

@app.errorhandler(403)
def forbidden(error):
    """Handle 403 Forbidden errors (access control)"""
    return jsonify({'success': False, 'message': 'Access forbidden'}), 403

@app.errorhandler(500)
def server_error(error):
    """Handle 500 Internal Server errors"""
    return jsonify({'success': False, 'message': 'Internal server error'}), 500

# ============================================================================
# APPLICATION ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    """
    Start the Flask development server
    
    Configuration:
    - Debug mode: ON (auto-reload on code changes)
    - Host: localhost (127.0.0.1)
    - Port: 5000
    
    Access at: http://127.0.0.1:5000/
    """
    app.run(debug=True)
