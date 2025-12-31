from datetime import datetime, timedelta
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from flask_jwt_extended import (
    create_access_token,
    get_jwt, 
    jwt_required, 
    get_jwt_identity,
    set_access_cookies,
    unset_jwt_cookies
)
from models import User, db
from werkzeug.security import check_password_hash, generate_password_hash
from forms import LoginForm
from flask_wtf.csrf import generate_csrf

auth_bp = Blueprint('auth', __name__)



@auth_bp.route('/.well-known/appspecific/com.chrome.devtools.json')
def ignore_chrome_devtools_request():
    return jsonify({}), 404

@auth_bp.route('/get-csrf', methods=['GET'])
def get_csrf():
    return jsonify({
        'success': True,
        'csrf_token': generate_csrf(),
        'csrf_header_name': 'X-CSRFToken'
    })

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        
        user = User.query.filter_by(user_name=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            # Flask-Login session
            login_user(user)
            
            # JWT Token creation
            access_token = create_access_token(
                identity=username,
                additional_claims={
                    'role': user.role,
                    'ip': request.remote_addr
                },
                expires_delta=timedelta(minutes=30))
            
            response_data = {
                'success': True,
                'message': 'Logged in successfully!',
                'user': {
                    'username': user.user_name,
                    'role': user.role
                },
                'access_token': access_token
            }
            
            # For API requests
            if request.is_json:
                response = jsonify(response_data)
                set_access_cookies(response, access_token)
                return response
            
            # For web requests
            flash('Logged in successfully!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or 'http://127.0.0.1:5000/')
        
        # Authentication failed
        if request.is_json:
            return jsonify({
                'success': False,
                'message': 'Invalid username or password'
            }), 401
            
        flash('Invalid username or password', 'danger')
    
    # For API requests
    if request.is_json:
        return jsonify({'form_errors': form.errors}), 400
    
    # For web requests
    return render_template('login.html', form=form)

@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    # Flask-Login logout
    logout_user()
    
    # JWT cleanup
    response = jsonify({'success': True, 'message': 'Logged out successfully'})
    unset_jwt_cookies(response)
    
    if request.is_json:
        return response
    
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/validate-token', methods=['GET'])
@jwt_required()
def validate_token():
    current_user = get_jwt_identity()
    claims = get_jwt()
    return jsonify({
        'valid': True,
        'user': current_user,
        'role': claims.get('role'),
        'ip': claims.get('ip')
    })

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        ip_address = request.remote_addr  # Get actual IP instead of form input
        
        if User.query.filter_by(user_name=username).first():
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': 'Username already exists'
                }), 400
            flash('Username already exists', 'danger')
            return redirect(url_for('auth.register'))
        
        new_user = User(
            user_name=username,
            user_ip=ip_address,
            password_hash=generate_password_hash(password),
            role='user',
            created_at=datetime.utcnow()
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        if request.is_json:
            return jsonify({
                'success': True,
                'message': 'Registration successful!'
            })
            
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('auth.login'))
    
    if request.is_json:
        return jsonify({'message': 'Use POST method to register'})
    
    return render_template('register.html')

@auth_bp.route('/protected-route')
@jwt_required()
def protected():
    current_user = get_jwt_identity()
    return jsonify(logged_in_as=current_user), 200

@auth_bp.route('/admin-route')
@jwt_required()
def admin_route():
    claims = get_jwt()
    if claims.get('role') != 'admin':
        return jsonify({"msg": "Admins only!"}), 403
    return jsonify(message="Welcome admin!"), 200


