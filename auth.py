from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Вход в систему."""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        print(f"Попытка входа: {username}")
        print(f"Введенный пароль: {password}")
        
        user = User.query.filter_by(username=username).first()
        
        if user:
            print(f"Пользователь найден: {user.username}")
            print(f"Пароль в базе: {user.password_hash}")
            
            
            if user.password_hash == password:
                print("Пароль верный!")
                session['user_id'] = user.id
                session['username'] = user.username
                session['full_name'] = user.full_name
                flash(f'Добро пожаловать, {user.full_name}!', 'success')
                return redirect(url_for('index'))
            else:
                print("Пароль неверный!")
        else:
            print("Пользователь не найден!")
        
        flash('Неверный логин или пароль', 'error')
        return render_template('login.html', username=username)
    
    return render_template('login.html')

@auth_bp.route('/logout')
def logout():
    """Выход из системы."""
    session.clear()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('auth.login'))

def login_required(f):
    """Декоратор для проверки авторизации."""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def get_current_user():
    """Получить текущего пользователя."""
    from models import User
    if 'user_id' in session:
        return User.query.get(session['user_id'])
    return None