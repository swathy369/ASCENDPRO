from flask import Blueprint, render_template

common_bp = Blueprint('common', __name__)

@common_bp.route('/home')
def home():
    return render_template('D:\ASCENDPRO\templates\common\home.html')

@common_bp.route('/login')
def login():
    return render_template('D:\ASCENDPRO\templates\common\login.html')

@common_bp.route('/register/applicant')
def register_applicant():
    return render_template('D:\ASCENDPRO\templates\common\register_application.html')

@common_bp.route('/register/company')
def register_company():
    return render_template('D:\ASCENDPRO\templates\common\register_company.html')

@common_bp.route('/register/admin')
def register_admin():
    return render_template('D:\ASCENDPRO\templates\common\register_admin.html')
