from flask import Blueprint, render_template, request, jsonify, redirect, url_for
from flask_login import login_user, logout_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from database.database import db
from models import User
from models.applicant import Applicant
from models.company import Company
from models.admin import Admin

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            data = request.get_json()
            email = data.get('email')
            password = data.get('password')
            role = data.get('role')
            
            if not email or not password or not role:
                return jsonify({'success': False, 'message': 'All fields required'}), 400
            
            user = User.query.filter_by(email=email).first()
            
            if user and check_password_hash(user.password, password) and user.role == role:
                login_user(user)
                return jsonify({'success': True, 'message': 'Login successful', 'redirect': url_for(f'{role}_dashboard')})
            else:
                return jsonify({'success': False, 'message': 'Invalid credentials or role'}), 401
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500
    
    return render_template('common/login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home'))

@auth_bp.route('/register/applicant', methods=['GET', 'POST'])
def register_applicant():
    if request.method == 'POST':
        try:
            data = request.get_json()
            email = data.get('email')
            password = data.get('password')
            full_name = data.get('full_name')
            phone = data.get('phone')
            
            if not email or not password or not full_name:
                return jsonify({'success': False, 'message': 'Email, password, and full name are required'}), 400
            
            if User.query.filter_by(email=email).first():
                return jsonify({'success': False, 'message': 'Email already registered'}), 400

            hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
            new_user = User(email=email, password=hashed_password, role='applicant')
            db.session.add(new_user)
            db.session.commit()

            # Create an applicant record
            applicant = Applicant(user_id=new_user.id, full_name=full_name, phone=phone)
            db.session.add(applicant)
            db.session.commit()
            
            login_user(new_user)
            
            return jsonify({'success': True, 'message': 'Applicant registered successfully', 'redirect': url_for('applicant_dashboard')})
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500
            
    return render_template('common/register_application.html')

@auth_bp.route('/register/company', methods=['GET', 'POST'])
def register_company():
    if request.method == 'POST':
        try:
            data = request.get_json()
            email = data.get('email')
            password = data.get('password')
            company_name = data.get('company_name')
            website = data.get('website')

            if not email or not password or not company_name:
                return jsonify({'success': False, 'message': 'Email, password, and company name are required'}), 400

            if User.query.filter_by(email=email).first():
                return jsonify({'success': False, 'message': 'Email already registered'}), 400

            hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
            new_user = User(email=email, password=hashed_password, role='company')
            db.session.add(new_user)
            db.session.commit()

            # Create a company record
            company = Company(user_id=new_user.id, company_name=company_name, website=website)
            db.session.add(company)
            db.session.commit()

            login_user(new_user)

            return jsonify({'success': True, 'message': 'Company registered successfully', 'redirect': url_for('company_dashboard')})
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500

    return render_template('common/register_company.html')

@auth_bp.route('/register/admin', methods=['GET', 'POST'])
def register_admin():
    if request.method == 'POST':
        try:
            data = request.get_json()
            email = data.get('email')
            password = data.get('password')
            name = data.get('name')

            if not email or not password or not name:
                return jsonify({'success': False, 'message': 'Email, password, and name are required'}), 400

            if User.query.filter_by(email=email).first():
                return jsonify({'success': False, 'message': 'Email already registered'}), 400

            hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
            new_user = User(email=email, password=hashed_password, role='admin')
            db.session.add(new_user)
            db.session.commit()

            # Create an admin record
            admin = Admin(user_id=new_user.id, name=name)
            db.session.add(admin)
            db.session.commit()

            login_user(new_user)

            return jsonify({'success': True, 'message': 'Admin registered successfully', 'redirect': url_for('admin_dashboard')})
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': str(e)}), 500

    return render_template('common/register_admin.html')
