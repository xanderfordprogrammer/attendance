from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date
import qrcode
import json
import os
import io
import csv
import secrets
import hashlib

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(32)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///attendance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = 3600  # 1 hour auto logout

db = SQLAlchemy(app)

# ── Models ────────────────────────────────────────────────────────────────────

class User(db.Model):
    id          = db.Column(db.Integer, primary_key=True)
    name        = db.Column(db.String(120), nullable=False)
    user_id     = db.Column(db.String(50), unique=True, nullable=False)  # student/employee ID
    email       = db.Column(db.String(120), unique=True, nullable=False)
    password    = db.Column(db.String(256), nullable=False)
    role        = db.Column(db.String(20), default='user')  # 'user' or 'admin'
    qr_token    = db.Column(db.String(64), unique=True, nullable=False)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    attendances = db.relationship('Attendance', backref='user', lazy=True)

class Attendance(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    session_id = db.Column(db.String(64), nullable=False)
    time_in    = db.Column(db.DateTime, default=datetime.utcnow)
    date       = db.Column(db.Date, default=date.today)
    status     = db.Column(db.String(20), default='present')

class AttendanceSession(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(64), unique=True, nullable=False)
    name       = db.Column(db.String(120), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active  = db.Column(db.Boolean, default=True)

# ── Helpers ───────────────────────────────────────────────────────────────────

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        user = User.query.get(session['user_id'])
        if not user or user.role != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated

def generate_qr_token(user_id, email):
    raw = f"{user_id}:{email}:{secrets.token_hex(16)}"
    return hashlib.sha256(raw.encode()).hexdigest()

def make_qr_image(user):
    payload = json.dumps({
        'token': user.qr_token,
        'uid':   user.user_id,
        'name':  user.name,
        'ts':    datetime.utcnow().isoformat()
    })
    qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=4)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return buf

# ── Page Routes ───────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/')
    return render_template('dashboard.html')

@app.route('/admin')
def admin():
    if 'user_id' not in session:
        return redirect('/')
    user = User.query.get(session['user_id'])
    if not user or user.role != 'admin':
        return redirect('/dashboard')
    return render_template('admin.html')

@app.route('/scanner')
def scanner():
    if 'user_id' not in session:
        return redirect('/')
    user = User.query.get(session['user_id'])
    if not user or user.role != 'admin':
        return redirect('/dashboard')
    return render_template('scanner.html')

# ── Auth API ──────────────────────────────────────────────────────────────────

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    name     = data.get('name', '').strip()
    user_id  = data.get('user_id', '').strip()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')
    role     = data.get('role', 'user')

    if not all([name, user_id, email, password]):
        return jsonify({'error': 'All fields are required'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered'}), 409
    if User.query.filter_by(user_id=user_id).first():
        return jsonify({'error': 'ID already registered'}), 409

    hashed   = generate_password_hash(password)
    token    = generate_qr_token(user_id, email)
    new_user = User(name=name, user_id=user_id, email=email,
                    password=hashed, role=role, qr_token=token)
    db.session.add(new_user)
    db.session.commit()
    return jsonify({'message': 'Registration successful'}), 201

@app.route('/api/login', methods=['POST'])
def login():
    data     = request.get_json()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')
    user     = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password, password):
        return jsonify({'error': 'Invalid credentials'}), 401
    session.permanent = True
    session['user_id'] = user.id
    return jsonify({'message': 'Login successful', 'role': user.role, 'name': user.name})

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out'})

@app.route('/api/me')
@login_required
def me():
    user = User.query.get(session['user_id'])
    return jsonify({
        'id':        user.id,
        'name':      user.name,
        'user_id':   user.user_id,
        'email':     user.email,
        'role':      user.role,
        'joined':    user.created_at.strftime('%B %d, %Y')
    })

# ── QR API ────────────────────────────────────────────────────────────────────

@app.route('/api/qr/generate')
@login_required
def generate_qr():
    user = User.query.get(session['user_id'])
    import base64
    buf = make_qr_image(user)
    b64 = base64.b64encode(buf.read()).decode()
    return jsonify({'qr': f'data:image/png;base64,{b64}', 'name': user.name, 'uid': user.user_id})

@app.route('/api/qr/download')
@login_required
def download_qr():
    user = User.query.get(session['user_id'])
    buf  = make_qr_image(user)
    return send_file(buf, mimetype='image/png',
                     as_attachment=True,
                     download_name=f'qr_{user.user_id}.png')

# ── Session API ───────────────────────────────────────────────────────────────

@app.route('/api/sessions', methods=['GET'])
@admin_required
def get_sessions():
    sessions = AttendanceSession.query.order_by(AttendanceSession.created_at.desc()).all()
    return jsonify([{
        'id':         s.id,
        'session_id': s.session_id,
        'name':       s.name,
        'created_at': s.created_at.strftime('%b %d, %Y %I:%M %p'),
        'is_active':  s.is_active
    } for s in sessions])

@app.route('/api/sessions', methods=['POST'])
@admin_required
def create_session():
    data = request.get_json()
    name = data.get('name', '').strip()
    if not name:
        return jsonify({'error': 'Session name required'}), 400
    # Deactivate old sessions
    AttendanceSession.query.filter_by(is_active=True).update({'is_active': False})
    sid = secrets.token_hex(16)
    s   = AttendanceSession(session_id=sid, name=name, created_by=session['user_id'])
    db.session.add(s)
    db.session.commit()
    return jsonify({'session_id': sid, 'name': name}), 201

@app.route('/api/sessions/<sid>/close', methods=['POST'])
@admin_required
def close_session(sid):
    s = AttendanceSession.query.filter_by(session_id=sid).first_or_404()
    s.is_active = False
    db.session.commit()
    return jsonify({'message': 'Session closed'})

# ── Scan / Attendance API ─────────────────────────────────────────────────────

@app.route('/api/scan', methods=['POST'])
@admin_required
def scan_qr():
    data       = request.get_json()
    qr_data    = data.get('qr_data', '')
    session_id = data.get('session_id', '')

    try:
        payload = json.loads(qr_data)
        token   = payload.get('token')
    except Exception:
        return jsonify({'error': 'Invalid QR code format'}), 400

    user = User.query.filter_by(qr_token=token).first()
    if not user:
        return jsonify({'error': 'QR code not recognized'}), 404

    active = AttendanceSession.query.filter_by(session_id=session_id, is_active=True).first()
    if not active:
        return jsonify({'error': 'No active session found'}), 400

    # Duplicate check
    existing = Attendance.query.filter_by(user_id=user.id, session_id=session_id).first()
    if existing:
        return jsonify({
            'error':    'duplicate',
            'message':  f'{user.name} already marked present',
            'time_in':  existing.time_in.strftime('%I:%M %p')
        }), 409

    record = Attendance(user_id=user.id, session_id=session_id)
    db.session.add(record)
    db.session.commit()
    return jsonify({
        'success': True,
        'name':    user.name,
        'uid':     user.user_id,
        'time_in': record.time_in.strftime('%I:%M %p'),
        'date':    record.date.strftime('%b %d, %Y')
    })

# ── Attendance Records API ────────────────────────────────────────────────────

@app.route('/api/attendance')
@admin_required
def get_attendance():
    date_str    = request.args.get('date', '')
    session_flt = request.args.get('session', '')
    search      = request.args.get('search', '').strip().lower()

    query = db.session.query(Attendance, User, AttendanceSession)\
        .join(User, Attendance.user_id == User.id)\
        .join(AttendanceSession, Attendance.session_id == AttendanceSession.session_id)

    if date_str:
        try:
            d = datetime.strptime(date_str, '%Y-%m-%d').date()
            query = query.filter(Attendance.date == d)
        except ValueError:
            pass
    if session_flt:
        query = query.filter(Attendance.session_id == session_flt)
    if search:
        query = query.filter(
            db.or_(
                User.name.ilike(f'%{search}%'),
                User.user_id.ilike(f'%{search}%')
            )
        )

    records = query.order_by(Attendance.time_in.desc()).all()
    return jsonify([{
        'id':           a.id,
        'name':         u.name,
        'user_id':      u.user_id,
        'email':        u.email,
        'session':      s.name,
        'time_in':      a.time_in.strftime('%I:%M %p'),
        'date':         a.date.strftime('%b %d, %Y'),
        'date_raw':     a.date.isoformat()
    } for a, u, s in records])

@app.route('/api/attendance/export')
@admin_required
def export_attendance():
    date_str = request.args.get('date', '')
    query = db.session.query(Attendance, User, AttendanceSession)\
        .join(User, Attendance.user_id == User.id)\
        .join(AttendanceSession, Attendance.session_id == AttendanceSession.session_id)
    if date_str:
        try:
            d = datetime.strptime(date_str, '%Y-%m-%d').date()
            query = query.filter(Attendance.date == d)
        except ValueError:
            pass
    records = query.order_by(Attendance.date.desc(), Attendance.time_in.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['Name', 'Student/Employee ID', 'Email', 'Session', 'Date', 'Time In'])
    for a, u, s in records:
        writer.writerow([u.name, u.user_id, u.email, s.name,
                         a.date.strftime('%Y-%m-%d'), a.time_in.strftime('%H:%M:%S')])
    buf.seek(0)
    return send_file(io.BytesIO(buf.read().encode()), mimetype='text/csv',
                     as_attachment=True, download_name='attendance.csv')

@app.route('/api/users')
@admin_required
def get_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return jsonify([{
        'id':         u.id,
        'name':       u.name,
        'user_id':    u.user_id,
        'email':      u.email,
        'role':       u.role,
        'joined':     u.created_at.strftime('%b %d, %Y'),
        'attendance': len(u.attendances)
    } for u in users])

@app.route('/api/stats')
@admin_required
def get_stats():
    total_users    = User.query.filter_by(role='user').count()
    today_count    = Attendance.query.filter_by(date=date.today()).count()
    total_sessions = AttendanceSession.query.count()
    active_session = AttendanceSession.query.filter_by(is_active=True).first()
    return jsonify({
        'total_users':    total_users,
        'today_count':    today_count,
        'total_sessions': total_sessions,
        'active_session': {'name': active_session.name, 'id': active_session.session_id} if active_session else None
    })

@app.route('/api/my-attendance')
@login_required
def my_attendance():
    uid     = session['user_id']
    records = db.session.query(Attendance, AttendanceSession)\
        .join(AttendanceSession, Attendance.session_id == AttendanceSession.session_id)\
        .filter(Attendance.user_id == uid)\
        .order_by(Attendance.time_in.desc()).limit(20).all()
    return jsonify([{
        'session': s.name,
        'date':    a.date.strftime('%b %d, %Y'),
        'time_in': a.time_in.strftime('%I:%M %p')
    } for a, s in records])

# ── Init ──────────────────────────────────────────────────────────────────────

def create_default_admin():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(email='admin@school.edu').first():
            token = generate_qr_token('ADMIN001', 'admin@school.edu')
            admin = User(
                name='Administrator',
                user_id='ADMIN001',
                email='admin@school.edu',
                password=generate_password_hash('admin123'),
                role='admin',
                qr_token=token
            )
            db.session.add(admin)
            db.session.commit()
            print("✓ Default admin created: admin@school.edu / admin123")

create_default_admin()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
