from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
from datetime import datetime, timedelta
import os
import pandas as pd
from io import BytesIO
from flask import send_file
from functools import wraps
from fpdf import FPDF
from werkzeug.security import generate_password_hash, check_password_hash
from flask.json.provider import DefaultJSONProvider
from datetime import datetime, timedelta, date

class UpdatedJSONProvider(DefaultJSONProvider):
    def default(self, obj):
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        if isinstance(obj, timedelta):
            total_seconds = int(obj.total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            return f"{hours:02d}:{minutes:02d}"
        return super().default(obj)

app = Flask(__name__)
app.json = UpdatedJSONProvider(app)
app.secret_key = 'agenda_guru_secret_key_2024'

@app.context_processor
def inject_now():
    return {'now': datetime.now()}



# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'db_agenda_guru',
    'port': 3306
}

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

# Login required decorator
def login_required(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrap

# Admin required decorator
def admin_required(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if session.get('role') != 'admin':
            flash('Akses Ditolak: Hanya Admin yang dapat melakukan tindakan ini.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return wrap

@app.template_filter('format_time')
def format_time(time_obj):
    if not time_obj:
        return ""
    
    # Handle timedelta (common for MySQL TIME columns)
    if hasattr(time_obj, 'total_seconds'):
        total_seconds = int(time_obj.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"
    
    # Handle string/bytes
    if isinstance(time_obj, (str, bytes)):
        if isinstance(time_obj, bytes):
            time_obj = time_obj.decode('utf-8')
        # Ensure it's HH:MM
        parts = str(time_obj).split(':')
        if len(parts) >= 2:
            try:
                return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
            except:
                pass
        return str(time_obj)[:5]
        
    # Handle time/datetime objects
    if hasattr(time_obj, 'strftime'):
        return time_obj.strftime('%H:%M')
        
    return str(time_obj)[:5]

@app.template_filter('format_date')
def format_date(date_val):
    if not date_val:
        return "-"
    if isinstance(date_val, str):
        try:
            date_val = datetime.strptime(date_val, '%Y-%m-%d')
        except:
            return date_val
    
    months = [
        'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
        'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'
    ]
    return f"{date_val.day} {months[date_val.month-1]} {date_val.year}"

@app.template_filter('format_day_name')
def format_day_name(date_val):
    if not date_val:
        return ""
    
    if isinstance(date_val, str):
        try:
            from datetime import datetime
            date_val = datetime.strptime(date_val, '%Y-%m-%d')
        except:
            return date_val

    day_names = {
        'Monday': 'Senin', 'Tuesday': 'Selasa', 'Wednesday': 'Rabu',
        'Thursday': 'Kamis', 'Friday': 'Jumat', 'Saturday': 'Sabtu', 'Sunday': 'Minggu'
    }
    return day_names.get(date_val.strftime('%A'), 'Senin')
    
@app.template_filter('singkat_mapel')
def singkat_mapel(mapel):
    if not mapel:
        return ""
    
    mapping = {
        'Sejarah': 'SJR',
        'Matematika': 'MTK',
        'Bahasa Indonesia': 'B.IND',
        'Bahasa Inggris': 'B.ING',
        'Fisika': 'FIS',
        'Kimia': 'KIM',
        'Biologi': 'BIO',
        'Bahasa Jepang': 'B.JPN',
        'Pendidikan Agama Islam': 'PAI',
        'Pendidikan Pancasila': 'PPKN',
        'Pendidikan Kewarganegaraan': 'PKN',
        'Penjasorkes': 'PJOK',
        'Olahraga': 'PJOK',
        'Seni Budaya': 'SBK',
        'Informatika': 'INF',
        'Bimbingan Konseling': 'BK',
        'Produk Kreatif dan Kewirausahaan': 'PKK',
        'Kejuruan': 'KJR'
    }
    
    # Try exact match
    if mapel in mapping:
        return mapping[mapel]
    
    # Try partial match
    for key, val in mapping.items():
        if key.lower() in mapel.lower():
            return val
            
    # Default: first 3 consonants
    import re
    consonants = re.sub(r'[aeiouAEIOU\s]', '', mapel)
    if len(consonants) >= 3:
        return consonants[:3].upper()
    
    return mapel[:3].upper()

# Guru required decorator
def guru_required(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if session.get('role') != 'guru':
            flash('Akses Ditolak: Hanya Guru yang dapat mengakses fitur ini.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return wrap

# Siswa required decorator
def siswa_required(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if session.get('role') != 'siswa':
            flash('Akses Ditolak: Hanya KM yang dapat mengakses fitur ini.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return wrap

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM guru WHERE username = %s", (username,))
        user = cursor.fetchone()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id_guru']
            session['username'] = user['nama']
            session['role'] = user['role']
            conn.close()
            return redirect(url_for('dashboard'))
        
        # Check siswa (KM)
        cursor.execute("SELECT s.*, k.nama_kelas FROM siswa s JOIN kelas k ON s.id_kelas = k.id_kelas WHERE s.username = %s AND s.is_km = 1", (username,))
        user = cursor.fetchone()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id_siswa']
            session['username'] = user['nama']
            session['role'] = 'siswa'
            session['id_kelas'] = user['id_kelas']
            session['nama_kelas'] = user['nama_kelas']
            conn.close()
            return redirect(url_for('dashboard'))
        
        conn.close()
        flash('Username atau password salah', 'error')
    
    return render_template('login.html')

@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Filter Date handling
    filter_date_str = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    try:
        filter_date_dt = datetime.strptime(filter_date_str, '%Y-%m-%d')
        filter_date = filter_date_dt.date()
    except:
        filter_date_dt = datetime.now()
        filter_date = filter_date_dt.date()
        filter_date_str = filter_date.strftime('%Y-%m-%d')

    # Adjust filter_date based on day filter if provided
    target_day = request.args.get('hari')
    day_to_weekday = {
        'Senin': 0, 'Selasa': 1, 'Rabu': 2, 'Kamis': 3, 'Jumat': 4, 'Sabtu': 5, 'Minggu': 6
    }
    if target_day in day_to_weekday:
        target_weekday = day_to_weekday[target_day]
        current_weekday = filter_date_dt.weekday()
        day_diff = target_weekday - current_weekday
        filter_date_dt = filter_date_dt + timedelta(days=day_diff)
        filter_date = filter_date_dt.date()
        filter_date_str = filter_date.strftime('%Y-%m-%d')
        
    today = datetime.now().date()
    is_past_date = filter_date < today

    # Dashboard stats (respecting filter_date)
    cursor.execute("SELECT COUNT(*) as total FROM guru WHERE role = 'guru'")
    total_guru = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM siswa")
    total_siswa = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM agenda WHERE tanggal = %s", (filter_date,))
    today_agenda = cursor.fetchone()['total']
    
    cursor.execute("""
        SELECT COUNT(*) as absent 
        FROM absensi a 
        WHERE a.tanggal = %s AND a.status IN ('izin', 'sakit', 'alpa')
    """, (filter_date,))
    absent = cursor.fetchone()['absent']
    
    # Recent activities (Agendas for filtered date)
    cursor.execute("""
        SELECT g.nama as guru, k.nama_kelas as kelas, m.nama_mapel as mapel, 
               ag.jam_mulai, ag.jam_selesai, 'hadir' as status
        FROM agenda ag
        JOIN guru g ON ag.id_guru = g.id_guru
        JOIN kelas k ON ag.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON ag.id_mapel = m.id_mapel
        WHERE ag.tanggal = %s
        GROUP BY ag.id_agenda
        ORDER BY ag.jam_mulai DESC LIMIT 10
    """, (filter_date,))
    recent_activities = cursor.fetchall()
    
    # Notifications (sample data)
    notifications = [
        {'title': 'Rapat Guru Wajib', 'time': 'Hari ini, 14:00', 'priority': 'high'},
        {'title': 'Update Kurikulum', 'time': '2 jam lalu'},
        {'title': 'Ujian Tengah Semester', 'time': 'Besok 08:00'}
    ]
    
    # Chart data - monthly attendance
    chart_kelas_id = request.args.get('chart_kelas')
    chart_where = "WHERE ag.tanggal >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)"
    chart_params = []
    if chart_kelas_id:
        chart_where += " AND ag.id_kelas = %s"
        chart_params.append(chart_kelas_id)

    cursor.execute(f"""
        SELECT DATE_FORMAT(ag.tanggal, '%Y-%m') as bulan, 
               COUNT(DISTINCT ag.id_agenda) as total_agenda,
               SUM(CASE WHEN a.status = 'hadir' THEN 1 ELSE 0 END) as hadir
        FROM agenda ag 
        LEFT JOIN absensi a ON ag.id_agenda = a.id_agenda 
        {chart_where}
        GROUP BY DATE_FORMAT(ag.tanggal, '%Y-%m')
        ORDER BY bulan ASC
    """, chart_params)
    chart_data = cursor.fetchall()
    
    # Current month attendance %
    cursor.execute("""
        SELECT 
            CASE 
                WHEN COUNT(a.id_absensi) > 0 
                THEN ROUND((SUM(CASE WHEN a.status = 'hadir' THEN 1 ELSE 0 END) / COUNT(a.id_absensi)) * 100, 1)
                ELSE 0 
            END as attendance_pct
        FROM agenda ag 
        JOIN absensi a ON ag.id_agenda = a.id_agenda 
        WHERE MONTH(ag.tanggal) = MONTH(%s) AND YEAR(ag.tanggal) = YEAR(%s)
    """, (filter_date, filter_date))
    result = cursor.fetchone()
    attendance_pct = result['attendance_pct'] if result and result['attendance_pct'] is not None else 0.0
    
    # Teacher's own attendance %
    teacher_attendance_pct = 0.0
    if session.get('role') == 'guru':
        cursor.execute("""
            SELECT 
                CASE 
                    WHEN COUNT(ak.id_agenda_km) > 0 
                    THEN ROUND((SUM(CASE WHEN ak.kehadiran_guru != 'tidak_hadir' THEN 1 ELSE 0 END) / COUNT(ak.id_agenda_km)) * 100, 1)
                    ELSE 100.0 
                END as attendance_pct
            FROM agenda_km ak
            JOIN jadwal j ON ak.id_kelas = j.id_kelas 
                         AND ak.id_mapel = j.id_mapel 
                         AND ak.jam_mulai = j.jam_mulai
            WHERE j.id_guru = %s AND MONTH(ak.tanggal) = MONTH(CURDATE()) AND YEAR(ak.tanggal) = YEAR(CURDATE())
        """, (session.get('user_id'),))
        result = cursor.fetchone()
        teacher_attendance_pct = result['attendance_pct'] if result and result['attendance_pct'] is not None else 100.0

    # Get agendas for filtered date
    cursor.execute("""
        SELECT ag.*, k.nama_kelas as kelas, m.nama_mapel as mapel
        FROM agenda ag
        JOIN kelas k ON ag.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON ag.id_mapel = m.id_mapel
        WHERE ag.tanggal = %s
        ORDER BY ag.jam_mulai DESC LIMIT 10
    """, (filter_date,))
    all_agendas = cursor.fetchall()
    
    cursor.execute("SELECT * FROM kelas ORDER BY nama_kelas")
    kelas_list = cursor.fetchall()

    # Indonesian Day Names
    day_names = {
        'Monday': 'Senin', 'Tuesday': 'Selasa', 'Wednesday': 'Rabu',
        'Thursday': 'Kamis', 'Friday': 'Jumat', 'Saturday': 'Sabtu', 'Sunday': 'Minggu'
    }
    filter_day_name = day_names.get(filter_date_dt.strftime('%A'), 'Senin')

    # Get teacher's schedule for filtered date
    today_schedules = []
    if session.get('role') == 'guru':
        cursor.execute("""
            SELECT j.*, k.nama_kelas as kelas, m.nama_mapel as mapel
            FROM jadwal j
            JOIN kelas k ON j.id_kelas = k.id_kelas
            LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
            WHERE j.id_guru = %s AND j.hari = %s
            ORDER BY j.jam_mulai
        """, (session.get('user_id'), filter_day_name))
        today_schedules = cursor.fetchall()
        
        # Completion status
        is_all_filled = (today_agenda >= len(today_schedules)) if today_schedules else True
        next_schedule = None
        if filter_date == today:
            now_time = datetime.now().time()
            for s in today_schedules:
                s_time = s['jam_mulai']
                if hasattr(s_time, 'total_seconds'):
                    s_time = (datetime.min + s_time).time()
                if s_time > now_time:
                    next_schedule = s
                    break
    else:
        next_schedule = None
        is_all_filled = True
    
    # KM specific data
    km_agendas = []
    if session.get('role') == 'siswa':
        cursor.execute("""
            SELECT ak.*, m.nama_mapel as mapel
            FROM agenda_km ak
            LEFT JOIN mapel m ON ak.id_mapel = m.id_mapel
            WHERE ak.id_siswa = %s AND ak.tanggal = %s
            ORDER BY ak.jam_mulai DESC LIMIT 10
        """, (session.get('user_id'), filter_date))
        km_agendas = cursor.fetchall()
        
        cursor.execute("""
            SELECT j.*, k.nama_kelas as kelas, m.nama_mapel as mapel, g.nama as guru,
                   (SELECT COUNT(*) FROM agenda_km ak 
                    WHERE ak.id_mapel = j.id_mapel 
                    AND ak.id_kelas = j.id_kelas 
                    AND ak.tanggal = %s
                    AND ak.jam_mulai = j.jam_mulai) as is_reported,
                   (SELECT COUNT(*) FROM agenda a 
                    WHERE a.id_mapel = j.id_mapel 
                    AND a.id_kelas = j.id_kelas 
                    AND a.tanggal = %s
                    AND a.jam_mulai = j.jam_mulai) as is_filled_by_guru
            FROM jadwal j
            JOIN kelas k ON j.id_kelas = k.id_kelas
            LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
            LEFT JOIN guru g ON j.id_guru = g.id_guru
            WHERE j.id_kelas = %s AND j.hari = %s
            ORDER BY j.jam_mulai
        """, (filter_date, filter_date, session.get('id_kelas'), filter_day_name))
        today_schedules = cursor.fetchall()
        
        # Check if KM has filled
        cursor.execute("SELECT COUNT(*) as total FROM agenda_km WHERE id_siswa = %s AND tanggal = %s", (session.get('user_id'), filter_date))
        today_agenda_km_count = cursor.fetchone()['total']
        is_all_filled = (today_agenda_km_count >= len(today_schedules)) if today_schedules else True

    # Detailed Admin Stats for Modal
    detailed_stats = {
        'teachers_filled': [],
        'teachers_not_filled': [],
        'teachers_absent': [],
        'students_absent': []
    }
    
    if session.get('role') == 'admin':
        # 1. Teachers who filled agenda
        cursor.execute("""
            SELECT g.nama as guru, m.nama_mapel as mapel, k.nama_kelas as kelas, 
                   ag.jam_mulai, ag.jam_selesai, ag.created_at as waktu_input, ag.tanggal
            FROM agenda ag
            JOIN guru g ON ag.id_guru = g.id_guru
            JOIN kelas k ON ag.id_kelas = k.id_kelas
            LEFT JOIN mapel m ON ag.id_mapel = m.id_mapel
            WHERE ag.tanggal = %s
            ORDER BY ag.jam_mulai
        """, (filter_date,))
        detailed_stats['teachers_filled'] = cursor.fetchall()

        # 2. Kelas Sudah Mengisi (KM Filled)
        cursor.execute("""
            SELECT k.nama_kelas as kelas, m.nama_mapel as mapel, g.nama as guru,
                   ak.jam_mulai, ak.jam_selesai, ak.created_at as waktu_input, ak.tanggal,
                   IF(ag.id_agenda IS NOT NULL, 'hadir', ak.kehadiran_guru) as kehadiran_guru
            FROM agenda_km ak
            JOIN kelas k ON ak.id_kelas = k.id_kelas
            LEFT JOIN mapel m ON ak.id_mapel = m.id_mapel
            JOIN jadwal j ON ak.id_kelas = j.id_kelas 
                         AND ak.id_mapel = j.id_mapel 
                         AND ak.jam_mulai = j.jam_mulai
                         AND j.hari = %s
            JOIN guru g ON j.id_guru = g.id_guru
            LEFT JOIN agenda ag ON ag.id_kelas = ak.id_kelas 
                               AND ag.id_mapel = ak.id_mapel 
                               AND ag.jam_mulai = ak.jam_mulai 
                               AND ag.tanggal = ak.tanggal
            WHERE ak.tanggal = %s
            ORDER BY ak.jam_mulai
        """, (filter_day_name, filter_date))
        detailed_stats['km_filled'] = cursor.fetchall()

        # 3. Belum Mengisi (Schedules missing Guru or KM agenda)
        cursor.execute(f"""
            SELECT g.nama as guru, m.nama_mapel as mapel, k.nama_kelas as kelas, j.jam_mulai, j.jam_selesai,
                   IF(ag.id_agenda IS NULL, 0, 1) as is_filled_guru,
                   IF(ak.id_agenda_km IS NULL, 0, 1) as is_filled_km,
                   ak.kehadiran_guru as status_guru_dari_km,
                   (SELECT ak2.kehadiran_guru FROM agenda_km ak2
                    WHERE ak2.id_kelas = j.id_kelas AND ak2.id_mapel = j.id_mapel AND ak2.tanggal = %s
                    ORDER BY ak2.created_at DESC LIMIT 1) as ref_kehadiran_guru,
                   '{filter_date}' as tanggal
            FROM jadwal j
            JOIN guru g ON j.id_guru = g.id_guru
            JOIN kelas k ON j.id_kelas = k.id_kelas
            LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
            LEFT JOIN agenda ag ON ag.id_kelas = j.id_kelas AND ag.id_mapel = j.id_mapel AND ag.jam_mulai = j.jam_mulai AND ag.tanggal = %s
            LEFT JOIN agenda_km ak ON ak.id_kelas = j.id_kelas AND ak.id_mapel = j.id_mapel AND ak.jam_mulai = j.jam_mulai AND ak.tanggal = %s
            WHERE j.hari = %s AND (ag.id_agenda IS NULL OR ak.id_agenda_km IS NULL)
            ORDER BY j.jam_mulai, k.nama_kelas
        """, (filter_date, filter_date, filter_date, filter_day_name))
        not_filled = cursor.fetchall()
        
        # Determine "Belum Diisi Oleh" dan "Keterangan Guru"
        # ref_kehadiran_guru = status dari slot LAIN di hari yang sama (jika ada)
        for nf in not_filled:
            if nf['is_filled_guru'] == 0 and nf['is_filled_km'] == 0:
                nf['belum_diisi_oleh'] = 'Guru & KM'
                # Gunakan ref dari slot lain jika ada
                if nf.get('ref_kehadiran_guru'):
                    nf['keterangan_guru'] = nf['ref_kehadiran_guru'].replace('_', ' ').title()
                    nf['keterangan_from_ref'] = True
                else:
                    nf['keterangan_guru'] = 'Belum Diketahui'
                    nf['keterangan_from_ref'] = False
            elif nf['is_filled_guru'] == 0 and nf['is_filled_km'] == 1:
                nf['belum_diisi_oleh'] = 'Guru'
                nf['keterangan_guru'] = nf['status_guru_dari_km'].replace('_', ' ').title() if nf['status_guru_dari_km'] else 'Belum Diketahui'
                nf['keterangan_from_ref'] = False
            elif nf['is_filled_guru'] == 1 and nf['is_filled_km'] == 0:
                nf['belum_diisi_oleh'] = 'KM'
                nf['keterangan_guru'] = 'Hadir'
                nf['keterangan_from_ref'] = False
                
        detailed_stats['teachers_not_filled'] = not_filled

        # 4. Students who are absent
        cursor.execute("""
            SELECT s.id_siswa, s.nama as siswa, k.nama_kelas as kelas, m.nama_mapel as mapel, abs.tanggal,
                   MAX(abs.status) as status,
                   MAX(COALESCE(ag.created_at, ak.created_at)) as waktu_input, 
                   IF(MAX(abs.id_agenda) IS NULL, 'Ketua Murid', 'Guru') as diinput_oleh
            FROM absensi abs
            JOIN siswa s ON abs.id_siswa = s.id_siswa
            JOIN kelas k ON s.id_kelas = k.id_kelas
            LEFT JOIN mapel m ON abs.id_mapel = m.id_mapel
            LEFT JOIN agenda ag ON abs.id_agenda = ag.id_agenda
            LEFT JOIN agenda_km ak ON abs.id_kelas = ak.id_kelas 
                                  AND abs.id_mapel = ak.id_mapel 
                                  AND abs.tanggal = ak.tanggal 
                                  AND abs.jam_mulai = ak.jam_mulai
            WHERE abs.tanggal = %s AND abs.status != 'hadir'
            GROUP BY s.id_siswa, s.nama, k.nama_kelas, m.nama_mapel, abs.tanggal
            ORDER BY k.nama_kelas, s.nama
        """, (filter_date,))
        detailed_stats['students_absent'] = cursor.fetchall()
        cursor.execute("SELECT COUNT(*) as c FROM jadwal WHERE hari = %s", (filter_day_name,))
        total_jadwal_hari_ini = cursor.fetchone()['c']
        
        cursor.execute("SELECT COUNT(*) as c FROM agenda WHERE tanggal = %s", (filter_date,))
        sudah_isi_guru = cursor.fetchone()['c']
        
        cursor.execute("SELECT COUNT(*) as c FROM agenda_km WHERE tanggal = %s", (filter_date,))
        sudah_isi_km = cursor.fetchone()['c']
        
        cursor.execute("""
            SELECT COUNT(*) as c 
            FROM agenda_km ak
            LEFT JOIN agenda ag ON ak.id_kelas = ag.id_kelas 
                               AND ak.id_mapel = ag.id_mapel 
                               AND ak.jam_mulai = ag.jam_mulai 
                               AND ak.tanggal = ag.tanggal
            WHERE ak.tanggal = %s AND ak.kehadiran_guru != 'hadir' AND ag.id_agenda IS NULL
        """, (filter_date,))
        guru_tidak_hadir_km = cursor.fetchone()['c']
        
        detailed_stats['summary'] = {
            'sudah_isi_guru': sudah_isi_guru,
            'sudah_isi_km': sudah_isi_km,
            'belum_isi_guru': max(0, total_jadwal_hari_ini - sudah_isi_guru),
            'belum_isi_km': max(0, total_jadwal_hari_ini - sudah_isi_km),
            'guru_tidak_hadir_km': guru_tidak_hadir_km
        }

        # Query jadwal semua guru per hari (Senin-Jumat) untuk modal Total Guru
        cursor.execute("""
            SELECT g.id_guru, g.nama as guru, m.nama_mapel as mapel,
                   k.nama_kelas as kelas, j.jam_mulai, j.jam_selesai, j.hari
            FROM jadwal j
            JOIN guru g ON j.id_guru = g.id_guru
            JOIN kelas k ON j.id_kelas = k.id_kelas
            LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
            WHERE g.role = 'guru'
            ORDER BY j.hari, g.nama, j.jam_mulai
        """)
        teachers_schedule_all = cursor.fetchall()
        detailed_stats['teachers_schedule_all'] = teachers_schedule_all

    conn.close()
    if session.get('role') == 'admin':
        template = 'dashboard_admin.html'
    elif session.get('role') == 'guru':
        template = 'dashboard_guru.html'
    else:
        template = 'dashboard_siswa.html'
    
    return render_template(template, 
                         stats={
                             'guru': total_guru,
                             'siswa': total_siswa,
                             'agenda': today_agenda,
                             'absent': absent
                         },
                         detailed_stats=detailed_stats,
                         activities=recent_activities,
                         agendas=all_agendas,
                         km_agendas=km_agendas,
                         notifications=notifications,
                         kelas_list=kelas_list,
                         chart_data=chart_data,
                         attendance_pct=attendance_pct,
                         teacher_attendance_pct=teacher_attendance_pct,
                         today_schedules=today_schedules,
                         next_schedule=next_schedule,
                         is_all_filled=is_all_filled,
                         filter_date_str=filter_date_str,
                         today_date=today.strftime('%Y-%m-%d'),
                         today=datetime.now())

@app.route('/data-guru')
@login_required
def data_guru():
    if session.get('role') != 'admin':
        flash('Akses ditolak. Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    selected_mapel = request.args.get('id_mapel')
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Fetch mapel list for filter dropdown
    cursor.execute("SELECT * FROM mapel ORDER BY nama_mapel")
    mapel_list = cursor.fetchall()
    
    query = """
        SELECT g.*, m.nama_mapel,
               COALESCE((
                   SELECT 
                       CASE 
                           WHEN COUNT(ak.id_agenda_km) > 0 
                           THEN ROUND((SUM(CASE WHEN ak.kehadiran_guru != 'tidak_hadir' THEN 1 ELSE 0 END) / COUNT(ak.id_agenda_km)) * 100, 1)
                           ELSE 100.0 
                       END
                   FROM agenda_km ak
                   JOIN jadwal j ON ak.id_kelas = j.id_kelas 
                                AND ak.id_mapel = j.id_mapel 
                                AND ak.jam_mulai = j.jam_mulai
                   WHERE j.id_guru = g.id_guru 
                   AND MONTH(ak.tanggal) = MONTH(CURDATE()) 
                   AND YEAR(ak.tanggal) = YEAR(CURDATE())
               ), 100.0) as attendance_rate
        FROM guru g 
        LEFT JOIN mapel m ON g.id_mapel = m.id_mapel 
        WHERE g.role = 'guru'
    """
    params = []
    if selected_mapel:
        query += " AND g.id_mapel = %s"
        params.append(selected_mapel)
    
    query += " ORDER BY g.nama"
    cursor.execute(query, params)
    gurus = cursor.fetchall()
    conn.close()
    return render_template('data_guru.html', gurus=gurus, mapel_list=mapel_list, selected_mapel=selected_mapel)

@app.route('/data-admin')
@login_required
@admin_required
def data_admin():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM guru WHERE role = 'admin' ORDER BY nama")
    admins = cursor.fetchall()
    conn.close()
    return render_template('data_admin.html', admins=admins)

@app.route('/add-admin', methods=['GET', 'POST'])
@login_required
@admin_required
def add_admin():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'new':
            nama = request.form['nama']
            nip = request.form['nip']
            username = request.form['username']
            password = request.form['password']
            hashed_password = generate_password_hash(password)
            
            cursor.execute("INSERT INTO guru (nama, nip, username, password, role) VALUES (%s, %s, %s, %s, 'admin')", 
                          (nama, nip, username, hashed_password))
            conn.commit()
            flash('Admin baru berhasil ditambahkan!', 'success')
        
        elif action == 'promote':
            id_guru = request.form['id_guru']
            cursor.execute("UPDATE guru SET role = 'admin' WHERE id_guru = %s", (id_guru,))
            conn.commit()
            flash('Guru berhasil dipromosikan menjadi Admin!', 'success')
            
        conn.close()
        return redirect(url_for('data_admin'))
    
    # Get gurus who are not admins yet
    cursor.execute("SELECT * FROM guru WHERE role = 'guru' ORDER BY nama")
    guru_list = cursor.fetchall()
    conn.close()
    return render_template('add_admin.html', guru_list=guru_list)

@app.route('/add-guru', methods=['GET', 'POST'])
@login_required
def add_guru():
    if session.get('role') != 'admin':
        flash('Akses ditolak. Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        nama = request.form['nama']
        nip = request.form['nip']
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        id_mapel = request.form.get('id_mapel')
        if not id_mapel: id_mapel = None
        
        hashed_password = generate_password_hash(password)
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO guru (nama, nip, username, password, role, id_mapel) VALUES (%s, %s, %s, %s, %s, %s)", 
                      (nama, nip, username, hashed_password, role, id_mapel))
        conn.commit()
        conn.close()
        flash('Guru berhasil ditambahkan!', 'success')
        return redirect(url_for('data_admin' if role == 'admin' else 'data_guru'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM mapel ORDER BY nama_mapel")
    mapel_list = cursor.fetchall()
    conn.close()
    return render_template('add_guru.html', mapel_list=mapel_list)

@app.route('/edit-guru/<int:id_guru>', methods=['GET', 'POST'])
@login_required
def edit_guru(id_guru):
    if session.get('role') != 'admin':
        flash('Akses ditolak. Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        nama = request.form['nama']
        nip = request.form['nip']
        username = request.form['username']
        role = request.form['role']
        id_mapel = request.form.get('id_mapel')
        if not id_mapel: id_mapel = None
        password = request.form.get('password', '')
        
        if password:
            hashed_password = generate_password_hash(password)
            cursor.execute("UPDATE guru SET nama=%s, nip=%s, username=%s, password=%s, role=%s, id_mapel=%s WHERE id_guru=%s",
                          (nama, nip, username, hashed_password, role, id_mapel, id_guru))
        else:
            cursor.execute("UPDATE guru SET nama=%s, nip=%s, username=%s, role=%s, id_mapel=%s WHERE id_guru=%s",
                          (nama, nip, username, role, id_mapel, id_guru))
        conn.commit()
        conn.close()
        flash('Guru berhasil diupdate!', 'success')
        return redirect(url_for('data_admin' if role == 'admin' else 'data_guru'))
    
    cursor.execute("SELECT * FROM mapel ORDER BY nama_mapel")
    mapel_list = cursor.fetchall()
    
    cursor.execute("SELECT * FROM guru WHERE id_guru = %s", (id_guru,))
    guru = cursor.fetchone()
    conn.close()
    
    if not guru:
        flash('Guru tidak ditemukan.', 'error')
        return redirect(url_for('data_guru'))
    
    return render_template('edit_guru.html', guru=guru, mapel_list=mapel_list)

@app.route('/delete-guru/<int:id_guru>', methods=['POST'])
@login_required
def delete_guru(id_guru):
    if session.get('role') != 'admin':
        flash('Akses ditolak. Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM guru WHERE id_guru = %s", (id_guru,))
    guru = cursor.fetchone()
    
    if guru:
        if guru['username'] == 'admin':
            flash('Gagal: Super Admin tidak dapat dihapus!', 'error')
            conn.close()
            return redirect(url_for('data_admin'))
            
        role = guru['role']
        cursor.execute("DELETE FROM guru WHERE id_guru = %s", (id_guru,))
        conn.commit()
        flash(f'Data {guru["nama"]} berhasil dihapus!', 'success')
        conn.close()
        return redirect(url_for('data_admin' if role == 'admin' else 'data_guru'))
    
    conn.close()
    return redirect(url_for('data_guru'))

@app.route('/data-siswa')
@login_required
def data_siswa():
    if session.get('role') != 'admin':
        flash('Akses ditolak. Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM kelas ORDER BY nama_kelas")
    kelas_list = cursor.fetchall()
    
    selected_kelas = request.args.get('id_kelas')
    query = """
        SELECT s.*, k.nama_kelas 
        FROM siswa s 
        JOIN kelas k ON s.id_kelas = k.id_kelas 
    """
    params = []
    if selected_kelas:
        query += " WHERE s.id_kelas = %s"
        params.append(selected_kelas)
        
    query += " ORDER BY s.nama"
    cursor.execute(query, params)
    siswa = cursor.fetchall()
    conn.close()
    return render_template('data_siswa.html', siswa=siswa, kelas_list=kelas_list, selected_kelas=selected_kelas)

@app.route('/add-siswa', methods=['POST'])
@login_required
def add_siswa():
    if session.get('role') != 'admin':
        flash('Akses ditolak. Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    nama = request.form['nama']
    nis = request.form['nis']
    id_kelas = request.form['id_kelas']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO siswa (nama, nis, id_kelas) VALUES (%s, %s, %s)", (nama, nis, id_kelas))
    conn.commit()
    conn.close()
    flash('Siswa berhasil ditambahkan!', 'success')
    return redirect(url_for('data_siswa'))

@app.route('/edit-siswa/<int:id_siswa>', methods=['POST'])
@login_required
def edit_siswa(id_siswa):
    if session.get('role') != 'admin':
        flash('Akses ditolak. Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    nama = request.form['nama']
    nis = request.form['nis']
    id_kelas = request.form['id_kelas']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE siswa SET nama=%s, nis=%s, id_kelas=%s WHERE id_siswa=%s", (nama, nis, id_kelas, id_siswa))
    conn.commit()
    conn.close()
    flash('Siswa berhasil diupdate!', 'success')
    return redirect(url_for('data_siswa'))

@app.route('/delete-siswa/<int:id_siswa>', methods=['POST'])
@login_required
def delete_siswa(id_siswa):
    if session.get('role') != 'admin':
        flash('Akses ditolak. Admin only.', 'error')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT nama FROM siswa WHERE id_siswa = %s", (id_siswa,))
    siswa = cursor.fetchone()
    
    if siswa:
        cursor.execute("DELETE FROM siswa WHERE id_siswa = %s", (id_siswa,))
        conn.commit()
        flash(f'Siswa {siswa["nama"]} berhasil dihapus!', 'success')
    
    conn.close()
    return redirect(url_for('data_siswa'))

@app.route('/jadwal')
@login_required
def jadwal():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM guru WHERE role != 'admin' ORDER BY nama")
    guru_list = cursor.fetchall()
    
    days = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat']
    
    cursor.execute("SELECT * FROM kelas ORDER BY nama_kelas")
    kelas_list = cursor.fetchall()
    
    cursor.execute("SELECT * FROM mapel ORDER BY nama_mapel")
    mapel_list = cursor.fetchall()
    
    selected_mapel = request.args.get('id_mapel')
    
    query = """
        SELECT j.*, g.nama as guru, k.nama_kelas as kelas, m.nama_mapel as mapel
        FROM jadwal j
        JOIN guru g ON j.id_guru = g.id_guru
        JOIN kelas k ON j.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
    """
    params = []
    where_clauses = []
    
    if session.get('role') == 'guru':
        where_clauses.append("j.id_guru = %s")
        params.append(session.get('user_id'))
    elif session.get('role') == 'admin' and selected_mapel:
        where_clauses.append("j.id_mapel = %s")
        params.append(selected_mapel)
        
    if where_clauses:
        query += " WHERE " + " AND ".join(where_clauses)
    
    query += " ORDER BY j.hari, j.jam_mulai"
    cursor.execute(query, params)
    jadwal = cursor.fetchall()
    conn.close()
    return render_template('jadwal.html', jadwal=jadwal, guru_list=guru_list, kelas_list=kelas_list, mapel_list=mapel_list, days=days, selected_mapel=selected_mapel)

@app.route('/cetak-jadwal')
@login_required
def cetak_jadwal():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # If guru, always use their own id. If admin, get from query parameter.
    id_guru = session.get('user_id') if session.get('role') == 'guru' else request.args.get('id_guru')
    
    if not id_guru:
        flash('Silakan pilih Guru terlebih dahulu.', 'error')
        conn.close()
        return redirect(url_for('jadwal'))
        
    query = """
        SELECT j.*, g.nama as guru, k.nama_kelas as kelas, m.nama_mapel as mapel
        FROM jadwal j
        JOIN guru g ON j.id_guru = g.id_guru
        JOIN kelas k ON j.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
        WHERE j.id_guru = %s
        ORDER BY j.hari, j.jam_mulai
    """
    cursor.execute(query, (id_guru,))
    jadwal_raw = cursor.fetchall()
    
    guru_name = "N/A"
    cursor.execute("SELECT nama FROM guru WHERE id_guru = %s", (id_guru,))
    g = cursor.fetchone()
    if g:
        guru_name = g['nama']
            
    # Fetch teacher list for the search feature (for admin)
    cursor.execute("SELECT id_guru, nama FROM guru WHERE role != 'admin' ORDER BY nama")
    guru_list = cursor.fetchall()
    
    conn.close()
    
    # Process jadwal to be mapped into the specific grid periods
    days = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat']
    periods = [
        {"id": 1, "start": "06:30", "end": "07:15"},
        {"id": 2, "start": "07:15", "end": "08:00"},
        {"id": 3, "start": "08:00", "end": "08:45"},
        {"id": 4, "start": "08:45", "end": "09:30"},
        {"id": "break1", "is_break": True, "label": "Break", "time": "9:30 - 9:45"},
        {"id": 5, "start": "09:45", "end": "10:30"},
        {"id": 6, "start": "10:30", "end": "11:15"},
        {"id": 7, "start": "11:15", "end": "12:00"},
        {"id": "break2", "is_break": True, "label": "ISTIRAHAT", "time": "12:00 - 13:00"},
        {"id": 8, "start": "13:00", "end": "13:35"},
        {"id": 9, "start": "13:35", "end": "14:10"},
        {"id": 10, "start": "14:10", "end": "14:40"},
        {"id": 11, "start": "14:40", "end": "15:10"},
        {"id": 12, "start": "15:10", "end": "15:35"},
    ]
    
    def time_to_minutes(t):
        if not t: return 0
        if isinstance(t, str):
            parts = t.split(':')
            if len(parts) >= 2:
                return int(parts[0]) * 60 + int(parts[1])
        if hasattr(t, 'total_seconds'):
            return int(t.total_seconds()) // 60
        return 0

    # Map schedules into the grid
    schedule_grid = {day: {} for day in days}
    
    for j in jadwal_raw:
        j_start = time_to_minutes(j['jam_mulai'])
        j_end = time_to_minutes(j['jam_selesai'])
        
        # 1. Find all candidate periods for this schedule
        candidate_periods = []
        for i, p in enumerate(periods):
            if p.get('is_break'): continue
            p_start = time_to_minutes(p['start'])
            p_end = time_to_minutes(p['end'])
            
            overlap_duration = min(j_end, p_end) - max(j_start, p_start)
            if overlap_duration > 0:
                p_duration = p_end - p_start
                if overlap_duration >= p_duration / 2 or overlap_duration >= 20:
                    candidate_periods.append(i)
        
        if not candidate_periods: continue
        
        # 2. Filter out periods that are ALREADY taken by a previous schedule
        available_periods = []
        for i in candidate_periods:
            p_id = periods[i]['id']
            if p_id not in schedule_grid[j['hari']]:
                available_periods.append(i)
        
        if not available_periods: continue
            
        # 3. Group remaining periods into contiguous blocks (split at breaks OR gaps)
        blocks = []
        if available_periods:
            current_block = [available_periods[0]]
            for i in range(1, len(available_periods)):
                # Must be consecutive in the original periods list to be in one block
                if available_periods[i] == available_periods[i-1] + 1:
                    current_block.append(available_periods[i])
                else:
                    blocks.append(current_block)
                    current_block = [available_periods[i]]
            blocks.append(current_block)
            
        # 4. Place blocks into the grid
        for block in blocks:
            start_p_idx = block[0]
            span = len(block)
            
            j_data = j.copy()
            j_data['rowspan'] = span
            j_data['block_time'] = f"{periods[start_p_idx]['start']} - {periods[block[-1]]['end']}"
            
            schedule_grid[j['hari']][periods[start_p_idx]['id']] = j_data
            for p_idx in block[1:]:
                schedule_grid[j['hari']][periods[p_idx]['id']] = 'skip'
                    
    return render_template('cetak_jadwal.html', 
                         schedule_grid=schedule_grid, 
                         periods=periods, 
                         days=days, 
                         guru_name=guru_name, 
                         jadwal_raw=jadwal_raw,
                         guru_list=guru_list,
                         id_guru=int(id_guru))

@app.route('/add-jadwal', methods=['POST'])
@login_required
@admin_required
def add_jadwal():
    try:
        id_guru = request.form['id_guru']
        hari = request.form['hari']
        id_kelas = request.form['id_kelas']
        id_mapel = request.form['id_mapel']
        jam_mulai = request.form['jam_mulai']
        jam_selesai = request.form['jam_selesai']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO jadwal (id_guru, hari, id_kelas, id_mapel, jam_mulai, jam_selesai) VALUES (%s, %s, %s, %s, %s, %s)", 
                      (id_guru, hari, id_kelas, id_mapel, jam_mulai, jam_selesai))
        conn.commit()
        conn.close()
        flash('Jadwal berhasil ditambahkan!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
    return redirect(url_for('jadwal'))

@app.route('/edit-jadwal/<int:id_jadwal>', methods=['POST'])
@login_required
@admin_required
def edit_jadwal(id_jadwal):
    id_guru = request.form['id_guru']
    hari = request.form['hari']
    id_kelas = request.form['id_kelas']
    id_mapel = request.form['id_mapel']
    jam_mulai = request.form['jam_mulai']
    jam_selesai = request.form['jam_selesai']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE jadwal SET id_guru=%s, hari=%s, id_kelas=%s, id_mapel=%s, jam_mulai=%s, jam_selesai=%s WHERE id_jadwal=%s",
                  (id_guru, hari, id_kelas, id_mapel, jam_mulai, jam_selesai, id_jadwal))
    conn.commit()
    conn.close()
    flash('Jadwal berhasil diupdate!', 'success')
    return redirect(url_for('jadwal'))

@app.route('/delete-jadwal/<int:id_jadwal>', methods=['POST'])
@login_required
@admin_required
def delete_jadwal(id_jadwal):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT g.nama as guru FROM jadwal j JOIN guru g ON j.id_guru = g.id_guru WHERE j.id_jadwal = %s", (id_jadwal,))
    jadwal = cursor.fetchone()
    
    if jadwal:
        cursor.execute("DELETE FROM jadwal WHERE id_jadwal = %s", (id_jadwal,))
        conn.commit()
        flash(f'Jadwal {jadwal["guru"]} berhasil dihapus!', 'success')
    
    conn.close()
    return redirect(url_for('jadwal'))

@app.route('/agenda')
@login_required
@guru_required
def agenda():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get teacher's own info
    cursor.execute("SELECT * FROM guru WHERE id_guru = %s", (session.get('user_id'),))
    guru_list = cursor.fetchall()
    
    # Get all classes for the edit modal
    cursor.execute("SELECT * FROM kelas ORDER BY nama_kelas")
    kelas_list = cursor.fetchall()
    
    # Get all subjects for the edit modal
    cursor.execute("SELECT * FROM mapel ORDER BY nama_mapel")
    mapel_list = cursor.fetchall()
    
    cursor.execute("""
        SELECT ag.*, g.nama as guru, k.nama_kelas as kelas, COALESCE(m.nama_mapel, 'Tidak ditentukan') as mapel
        FROM agenda ag
        JOIN guru g ON ag.id_guru = g.id_guru
        JOIN kelas k ON ag.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON ag.id_mapel = m.id_mapel
        WHERE ag.id_guru = %s
        ORDER BY ag.tanggal DESC, ag.jam_mulai DESC
        LIMIT 50
    """, (session.get('user_id'),))
    agendas = cursor.fetchall()
    
    # Format time for edit modal
    for a in agendas:
        if hasattr(a['jam_mulai'], 'total_seconds'):
            ts = int(a['jam_mulai'].total_seconds())
            a['jam_mulai'] = f"{ts // 3600:02d}:{(ts % 3600) // 60:02d}"
        if hasattr(a['jam_selesai'], 'total_seconds'):
            ts = int(a['jam_selesai'].total_seconds())
            a['jam_selesai'] = f"{ts // 3600:02d}:{(ts % 3600) // 60:02d}"

    # Fetch full schedule for dynamic UI
    cursor.execute("""
        SELECT j.id_jadwal, j.hari, j.jam_mulai, j.jam_selesai, 
               k.id_kelas, k.nama_kelas, 
               m.id_mapel, m.nama_mapel
        FROM jadwal j
        JOIN kelas k ON j.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
        WHERE j.id_guru = %s
    """, (session.get('user_id'),))
    
    full_jadwal = cursor.fetchall()
    for j in full_jadwal:
        if hasattr(j['jam_mulai'], 'total_seconds'):
            ts = int(j['jam_mulai'].total_seconds())
            j['jam_mulai'] = f"{ts // 3600:02d}:{(ts % 3600) // 60:02d}"
        if hasattr(j['jam_selesai'], 'total_seconds'):
            ts = int(j['jam_selesai'].total_seconds())
            j['jam_selesai'] = f"{ts // 3600:02d}:{(ts % 3600) // 60:02d}"

    # Fetch already filled agendas for this teacher
    cursor.execute("""
        SELECT tanggal, id_kelas, id_mapel, jam_mulai 
        FROM agenda 
        WHERE id_guru = %s
    """, (session.get('user_id'),))
    filled_agendas = cursor.fetchall()
    for fa in filled_agendas:
        if hasattr(fa['tanggal'], 'strftime'):
            fa['tanggal'] = fa['tanggal'].strftime('%Y-%m-%d')
        else:
            fa['tanggal'] = str(fa['tanggal'])
        if hasattr(fa['jam_mulai'], 'total_seconds'):
            ts = int(fa['jam_mulai'].total_seconds())
            fa['jam_mulai'] = f"{ts // 3600:02d}:{(ts % 3600) // 60:02d}"

    # Fetch all students for absensi (to ensure edit works for all classes)
    cursor.execute("""
        SELECT s.id_siswa, s.nama, s.nis, s.id_kelas
        FROM siswa s
        ORDER BY s.nama
    """)
    siswa_list = cursor.fetchall()

    # Fetch attendance for each agenda to allow editing
    agenda_ids = [a['id_agenda'] for a in agendas]
    attendance_data = {}
    if agenda_ids:
        placeholders = ', '.join(['%s'] * len(agenda_ids))
        cursor.execute(f"""
            SELECT id_agenda, id_siswa, status
            FROM absensi
            WHERE id_agenda IN ({placeholders})
        """, agenda_ids)
        rows = cursor.fetchall()
        for row in rows:
            aid = row['id_agenda']
            if aid not in attendance_data:
                attendance_data[aid] = {}
            attendance_data[aid][row['id_siswa']] = row['status']

    # Pre-process students and attendance for each agenda to ensure robust rendering
    for a in agendas:
        a['siswa_agenda'] = []
        for s in siswa_list:
            if s.get('id_kelas') is not None and a.get('id_kelas') is not None and int(s['id_kelas']) == int(a['id_kelas']):
                # Create a copy of student data to add status
                s_copy = s.copy()
                s_copy['status'] = attendance_data.get(a['id_agenda'], {}).get(s['id_siswa'], 'hadir')
                a['siswa_agenda'].append(s_copy)

    conn.close()
    return render_template('agenda.html', agendas=agendas, guru_list=guru_list, 
                           kelas_list=kelas_list, mapel_list=mapel_list, 
                           full_jadwal=full_jadwal, siswa_list=siswa_list, 
                           attendance_data=attendance_data,
                           filled_agendas=filled_agendas,
                           today=datetime.now().strftime('%Y-%m-%d'))

@app.route('/laporan', methods=['GET', 'POST'])
@login_required
@admin_required
def laporan():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get kelas list
    cursor.execute("SELECT * FROM kelas ORDER BY nama_kelas")
    kelas_list = cursor.fetchall()
    
    # Parse query params
    report_type = request.args.get('type', 'kehadiran')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    kelas_id = request.args.get('kelas')
    
    # Base query conditions
    where_conditions = "WHERE 1=1"
    params = []
    
    if start_date:
        where_conditions += " AND ag.tanggal >= %s"
        params.append(start_date)
    
    if end_date:
        where_conditions += " AND ag.tanggal <= %s"
        params.append(end_date)
    
    if kelas_id:
        where_conditions += " AND ag.id_kelas = %s"
        params.append(kelas_id)
    
    # Stats based on type
    stats = {'total_agenda': 0, 'hadir': 0, 'izin': 0, 'alpa': 0, 'sakit': 0}
    
    # Base WHERE for agenda
    ag_where = where_conditions
    # Base WHERE for absensi (standalone)
    ab_where = where_conditions.replace('ag.tanggal', 'a.tanggal').replace('ag.id_kelas', 's.id_kelas').replace('ag.', 'a.')

    if report_type == 'kehadiran':
        # Total sessions (agendas)
        cursor.execute(f"SELECT COUNT(*) as total FROM agenda ag {ag_where}", params)
        stats['total_agenda'] = cursor.fetchone()['total']
        
        # Status counts (from absensi table)
        cursor.execute(f"""
            SELECT a.status, COUNT(*) as count
            FROM absensi a
            {ab_where}
            GROUP BY a.status
        """, params)
        for row in cursor.fetchall():
            if row['status'] in stats:
                stats[row['status']] = row['count']
    
    elif report_type == 'agenda':
        cursor.execute(f"SELECT COUNT(*) as total FROM agenda ag {ag_where}", params)
        stats['total_agenda'] = cursor.fetchone()['total']
    
    # Report data for table (Overview - Agendas)
    cursor.execute(f"""
        SELECT ag.id_agenda, ag.tanggal, g.nama as guru, k.nama_kelas as kelas, m.nama_mapel as mapel, 
               ag.jam_mulai, ag.jam_selesai, ag.materi, ag.keterangan, ag.jam_ke
        FROM agenda ag
        JOIN guru g ON ag.id_guru = g.id_guru
        JOIN kelas k ON ag.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON ag.id_mapel = m.id_mapel
        {ag_where}
        ORDER BY ag.tanggal DESC, ag.jam_mulai
        LIMIT 50
    """, params)
    report_data = cursor.fetchall()

    # Detailed absent students (Standalone and Agenda-linked)
    cursor.execute(f"""
        SELECT s.nama as nama_siswa, s.nis, a.status, a.tanggal, k.nama_kelas as kelas, g.nama as guru,
               COALESCE(ag.created_at, a.created_at) as waktu_input
        FROM absensi a
        JOIN siswa s ON a.id_siswa = s.id_siswa
        JOIN kelas k ON s.id_kelas = k.id_kelas
        JOIN guru g ON a.id_guru = g.id_guru
        LEFT JOIN agenda ag ON a.id_agenda = ag.id_agenda
        {ab_where} AND a.status IN ('izin', 'sakit', 'alpa')
        ORDER BY a.tanggal DESC
    """, params)
    absent_students = cursor.fetchall()

    # KM Reports for verification
    ak_where = where_conditions.replace('ag.', 'ak.')
    cursor.execute(f"""
        SELECT ak.*, s.nama as nama_km, k.nama_kelas, m.nama_mapel,
        (
            SELECT g.nama 
            FROM jadwal j 
            JOIN guru g ON j.id_guru = g.id_guru
            WHERE j.id_kelas = ak.id_kelas 
              AND j.jam_mulai = ak.jam_mulai
              AND j.hari = CASE DAYOFWEEK(ak.tanggal)
                  WHEN 1 THEN 'Minggu'
                  WHEN 2 THEN 'Senin'
                  WHEN 3 THEN 'Selasa'
                  WHEN 4 THEN 'Rabu'
                  WHEN 5 THEN 'Kamis'
                  WHEN 6 THEN 'Jumat'
                  WHEN 7 THEN 'Sabtu'
              END
            LIMIT 1
        ) as nama_guru
        FROM agenda_km ak
        JOIN siswa s ON ak.id_siswa = s.id_siswa
        JOIN kelas k ON ak.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON ak.id_mapel = m.id_mapel
        {ak_where}
        ORDER BY ak.tanggal DESC, ak.jam_mulai DESC
    """, params)
    km_reports = cursor.fetchall()
    
    conn.close()
    
    return render_template('laporan.html', 
                         stats=stats,
                         report_data=report_data,
                         absent_students=absent_students,
                         km_reports=km_reports,
                         kelas_list=kelas_list,
                         request=request)

@app.route('/api/agenda-detail/<int:id_agenda>')
@login_required
def api_agenda_detail(id_agenda):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT s.nama, s.nis, a.status
        FROM absensi a
        JOIN siswa s ON a.id_siswa = s.id_siswa
        WHERE a.id_agenda = %s
        ORDER BY s.nama
    """, (id_agenda,))
    students = cursor.fetchall()
    conn.close()
    return jsonify({'students': students})

@app.route('/laporan/export-excel')
@login_required
@admin_required
def export_excel():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    start_date = request.args.get('start_date'); end_date = request.args.get('end_date'); kelas_id = request.args.get('kelas')
    ag_where = "WHERE 1=1"; ab_where = "WHERE 1=1"; params = []
    if start_date: ag_where += " AND ag.tanggal >= %s"; ab_where += " AND a.tanggal >= %s"; params.append(start_date)
    if end_date: ag_where += " AND ag.tanggal <= %s"; ab_where += " AND a.tanggal <= %s"; params.append(end_date)
    if kelas_id: ag_where += " AND ag.id_kelas = %s"; ab_where += " AND s.id_kelas = %s"; params.append(kelas_id)
    cursor.execute(f"SELECT ag.tanggal, g.nama as guru, k.nama_kelas as kelas, m.nama_mapel as mapel, ag.jam_ke FROM agenda ag JOIN guru g ON ag.id_guru = g.id_guru JOIN kelas k ON ag.id_kelas = k.id_kelas LEFT JOIN mapel m ON ag.id_mapel = m.id_mapel {ag_where} ORDER BY ag.tanggal DESC", params)
    agenda_data = cursor.fetchall()
    cursor.execute(f"SELECT s.nama as nama_siswa, s.nis, a.status, a.tanggal, k.nama_kelas as kelas, g.nama as guru, COALESCE(ag.created_at, a.created_at) as waktu_input FROM absensi a JOIN siswa s ON a.id_siswa = s.id_siswa JOIN kelas k ON s.id_kelas = k.id_kelas JOIN guru g ON a.id_guru = g.id_guru LEFT JOIN agenda ag ON a.id_agenda = ag.id_agenda {ab_where} AND a.status IN ('izin', 'sakit', 'alpa') ORDER BY a.tanggal DESC", params)
    absensi_data = cursor.fetchall()
    conn.close()
    
    if not agenda_data and not absensi_data:
        flash('Tidak ada data untuk periode/filter ini.', 'error')
        return redirect(request.referrer or url_for('laporan'))
        
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        if agenda_data: pd.DataFrame(agenda_data).to_excel(writer, sheet_name='Agenda', index=False)
        if absensi_data: pd.DataFrame(absensi_data).to_excel(writer, sheet_name='Absensi', index=False)
    output.seek(0)
    return send_file(output, download_name=f"laporan_{datetime.now().strftime('%Y%m%d')}.xlsx", as_attachment=True)

@app.route('/laporan/export-pdf')
@login_required
@admin_required
def export_pdf():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    start_date = request.args.get('start_date'); end_date = request.args.get('end_date'); kelas_id = request.args.get('kelas')
    ab_where = "WHERE 1=1"; params = []
    if start_date: ab_where += " AND a.tanggal >= %s"; params.append(start_date)
    if end_date: ab_where += " AND a.tanggal <= %s"; params.append(end_date)
    if kelas_id: ab_where += " AND s.id_kelas = %s"; params.append(kelas_id)
    cursor.execute(f"SELECT s.nama as nama_siswa, s.nis, a.status, a.tanggal, k.nama_kelas as kelas, g.nama as guru, COALESCE(ag.created_at, a.created_at) as waktu_input FROM absensi a JOIN siswa s ON a.id_siswa = s.id_siswa JOIN kelas k ON s.id_kelas = k.id_kelas JOIN guru g ON a.id_guru = g.id_guru LEFT JOIN agenda ag ON a.id_agenda = ag.id_agenda {ab_where} AND a.status IN ('izin', 'sakit', 'alpa') ORDER BY a.tanggal DESC", params)
    absensi_data = cursor.fetchall(); conn.close()
    
    if not absensi_data:
        flash('Tidak ada data ketidakhadiran untuk periode/filter ini.', 'error')
        return redirect(request.referrer or url_for('laporan'))
        
    pdf = FPDF(); pdf.add_page(); pdf.set_font("Helvetica", 'B', 16)
    pdf.cell(190, 10, "LAPORAN KETIDAKHADIRAN SISWA", ln=True, align='C')
    pdf.set_font("Helvetica", '', 10); pdf.cell(190, 10, f"Dicetak pada: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ln=True, align='C'); pdf.ln(5)
    pdf.set_fill_color(240, 240, 240); pdf.set_font("Helvetica", 'B', 10)
    pdf.cell(60, 10, "Nama", 1, 0, 'C', True); pdf.cell(30, 10, "Kelas", 1, 0, 'C', True); pdf.cell(30, 10, "Tanggal", 1, 0, 'C', True); pdf.cell(25, 10, "Status", 1, 0, 'C', True); pdf.cell(45, 10, "Guru", 1, 1, 'C', True)
    pdf.set_font("Helvetica", '', 9)
    for row in absensi_data:
        pdf.cell(60, 8, str(row['nama_siswa'])[:30], 1); pdf.cell(30, 8, str(row['kelas']), 1, 0, 'C'); pdf.cell(30, 8, row['tanggal'].strftime('%d/%m/%Y'), 1, 0, 'C'); pdf.cell(25, 8, str(row['status']).upper(), 1, 0, 'C'); pdf.cell(45, 8, str(row['guru'])[:22], 1, 1)
    return send_file(BytesIO(pdf.output(dest='S').encode('latin1')), download_name=f"laporan_absen_{datetime.now().strftime('%Y%m%d')}.pdf", as_attachment=True)
@app.route('/add-agenda', methods=['POST'])
@login_required
@guru_required
def add_agenda():
    try:
        tanggal = request.form['tanggal']
        id_guru = request.form['id_guru']
        id_kelas = request.form['id_kelas']
        id_mapel = request.form.get('id_mapel')
        if not id_mapel: id_mapel = None
        jam_mulai = request.form['jam_mulai']
        jam_selesai = request.form['jam_selesai']
        materi = request.form['materi']
        keterangan = request.form.get('keterangan', '')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO agenda (id_guru, id_kelas, id_mapel, tanggal, jam_mulai, jam_selesai, materi, keterangan) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (id_guru, id_kelas, id_mapel, tanggal, jam_mulai, jam_selesai, materi, keterangan))
        
        agenda_id = cursor.lastrowid
        
        # Since the teacher is adding their own agenda, they are present today. 
        # Update any previous KM reports of absence to present for this teacher today.
        cursor.execute("""
            UPDATE agenda_km 
            SET kehadiran_guru = 'hadir'
            WHERE tanggal = %s AND id_kelas = %s AND id_mapel = %s AND jam_mulai = %s
        """, (tanggal, id_kelas, id_mapel, jam_mulai))
        
        # Save Absensi
        student_ids = request.form.getlist('id_siswa')
        if student_ids:
            for sid in student_ids:
                status = request.form.get(f'status_{sid}', 'hadir')
                cursor.execute("""
                    INSERT INTO absensi (id_agenda, id_guru, id_kelas, id_mapel, tanggal, id_siswa, status) 
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (agenda_id, id_guru, id_kelas, id_mapel, tanggal, sid, status))

        conn.commit()
        conn.close()
        flash('Agenda dan absensi berhasil disimpan!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
    return redirect(url_for('agenda'))

@app.route('/edit-agenda/<int:id_agenda>', methods=['POST'])
@login_required
@guru_required
def edit_agenda(id_agenda):
    try:
        id_guru = session.get('user_id')
        tanggal = request.form['tanggal']
        id_kelas = request.form['id_kelas']
        id_mapel = request.form.get('id_mapel') or None
        jam_mulai = request.form['jam_mulai']
        jam_selesai = request.form['jam_selesai']
        materi = request.form['materi']
        keterangan = request.form.get('keterangan', '')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Update Agenda
        cursor.execute("""
            UPDATE agenda 
            SET id_kelas=%s, id_mapel=%s, tanggal=%s, jam_mulai=%s, jam_selesai=%s, materi=%s, keterangan=%s 
            WHERE id_agenda=%s AND id_guru=%s
        """, (id_kelas, id_mapel, tanggal, jam_mulai, jam_selesai, materi, keterangan, id_agenda, id_guru))
        
        # Update Absensi
        student_ids = request.form.getlist('id_siswa')
        if student_ids:
            for sid in student_ids:
                status = request.form.get(f'status_{sid}')
                if status:
                    # Check if absensi already exists
                    cursor.execute("SELECT id_absensi FROM absensi WHERE id_agenda = %s AND id_siswa = %s", (id_agenda, sid))
                    existing = cursor.fetchone()
                    if existing:
                        cursor.execute("UPDATE absensi SET status=%s, tanggal=%s WHERE id_agenda=%s AND id_siswa=%s", (status, tanggal, id_agenda, sid))
                    else:
                        cursor.execute("""
                            INSERT INTO absensi (id_agenda, id_guru, id_kelas, id_mapel, tanggal, id_siswa, status) 
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """, (id_agenda, id_guru, id_kelas, id_mapel, tanggal, sid, status))

        # Update any previous KM reports of absence to present for this teacher today.
        cursor.execute("""
            UPDATE agenda_km 
            SET kehadiran_guru = 'hadir'
            WHERE tanggal = %s AND id_kelas = %s AND id_mapel = %s AND jam_mulai = %s
        """, (tanggal, id_kelas, id_mapel, jam_mulai))

        conn.commit()
        conn.close()
        flash('Agenda dan absensi berhasil diperbarui!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
    return redirect(url_for('agenda'))

@app.route('/delete-agenda/<int:id_agenda>', methods=['POST'])
@login_required
@guru_required
def delete_agenda(id_agenda):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM agenda WHERE id_agenda=%s AND id_guru=%s", (id_agenda, session.get('user_id')))
        conn.commit()
        conn.close()
        flash('Agenda berhasil dihapus!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
    return redirect(url_for('agenda'))

@app.route('/kelola-km')
@login_required
@admin_required
def kelola_km():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get current KMs
    cursor.execute("""
        SELECT s.*, k.nama_kelas 
        FROM siswa s 
        JOIN kelas k ON s.id_kelas = k.id_kelas 
        WHERE s.is_km = 1
        ORDER BY k.nama_kelas
    """)
    km_list = cursor.fetchall()
    
    # Get classes that DON'T have a KM yet
    cursor.execute("""
        SELECT * FROM kelas 
        WHERE id_kelas NOT IN (SELECT id_kelas FROM siswa WHERE is_km = 1)
        ORDER BY nama_kelas
    """)
    available_classes = cursor.fetchall()
    
    # Get all students for the dropdown (to assign as KM)
    cursor.execute("SELECT s.*, k.nama_kelas FROM siswa s JOIN kelas k ON s.id_kelas = k.id_kelas ORDER BY k.nama_kelas, s.nama")
    all_siswa = cursor.fetchall()
    
    conn.close()
    return render_template('kelola_km.html', km_list=km_list, available_classes=available_classes, all_siswa=all_siswa)

@app.route('/add-km', methods=['GET', 'POST'])
@login_required
@admin_required
def add_km():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        id_siswa = request.form['id_siswa']
        username = request.form['username']
        password = request.form['password']
        hashed_password = generate_password_hash(password)
        
        # Get class of this student
        cursor.execute("SELECT id_kelas FROM siswa WHERE id_siswa = %s", (id_siswa,))
        res = cursor.fetchone()
        if not res:
            flash('Siswa tidak ditemukan', 'error')
            conn.close()
            return redirect(url_for('kelola_km'))
            
        id_kelas = res['id_kelas']
        
        # Remove existing KM for this class
        cursor.execute("UPDATE siswa SET is_km = 0, username = NULL, password = NULL WHERE id_kelas = %s", (id_kelas,))
        
        # Set new KM
        cursor.execute("UPDATE siswa SET is_km = 1, username = %s, password = %s WHERE id_siswa = %s", 
                      (username, hashed_password, id_siswa))
        
        conn.commit()
        conn.close()
        flash('Ketua Murid (KM) berhasil ditetapkan!', 'success')
        return redirect(url_for('kelola_km'))

    # GET method: Show form
    cursor.execute("""
        SELECT * FROM kelas 
        WHERE id_kelas NOT IN (SELECT id_kelas FROM siswa WHERE is_km = 1)
        ORDER BY nama_kelas
    """)
    available_classes = cursor.fetchall()
    
    cursor.execute("SELECT s.*, k.nama_kelas FROM siswa s JOIN kelas k ON s.id_kelas = k.id_kelas ORDER BY k.nama_kelas, s.nama")
    all_siswa = cursor.fetchall()
    
    conn.close()
    return render_template('add_km.html', available_classes=available_classes, all_siswa=all_siswa)

@app.route('/delete-km/<int:id_siswa>', methods=['POST'])
@login_required
@admin_required
def delete_km(id_siswa):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE siswa SET is_km = 0, username = NULL, password = NULL WHERE id_siswa = %s", (id_siswa,))
    conn.commit()
    conn.close()
    flash('Akses KM berhasil dihapus.', 'success')
    return redirect(url_for('kelola_km'))

@app.route('/lapor-agenda')
@login_required
@siswa_required
def lapor_agenda():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get KM's class schedules for today
    day_names = {
        'Monday': 'Senin', 'Tuesday': 'Selasa', 'Wednesday': 'Rabu',
        'Thursday': 'Kamis', 'Friday': 'Jumat', 'Saturday': 'Sabtu', 'Sunday': 'Minggu'
    }
    today_name = day_names.get(datetime.now().strftime('%A'), 'Senin')
    
    cursor.execute("""
        SELECT j.*, k.nama_kelas as kelas, m.nama_mapel as mapel, g.nama as guru
        FROM jadwal j
        JOIN kelas k ON j.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
        LEFT JOIN guru g ON j.id_guru = g.id_guru
        WHERE j.id_kelas = %s AND j.hari = %s
        AND NOT EXISTS (
            SELECT 1 FROM agenda_km ak 
            WHERE ak.id_mapel = j.id_mapel 
            AND ak.id_kelas = j.id_kelas
            AND ak.tanggal = %s
            AND ak.jam_mulai = j.jam_mulai
        )
        ORDER BY j.jam_mulai
    """, (session.get('id_kelas'), today_name, datetime.now().strftime('%Y-%m-%d')))
    today_schedules = cursor.fetchall()
    
    # Get history
    cursor.execute("""
        SELECT ak.*, m.nama_mapel as mapel
        FROM agenda_km ak
        LEFT JOIN mapel m ON ak.id_mapel = m.id_mapel
        WHERE ak.id_siswa = %s
        ORDER BY ak.tanggal DESC, ak.jam_mulai DESC LIMIT 20
    """, (session.get('user_id'),))
    km_agendas = cursor.fetchall()

    # Get students in this class
    cursor.execute("SELECT id_siswa, nama FROM siswa WHERE id_kelas = %s ORDER BY nama", (session.get('id_kelas'),))
    students = cursor.fetchall()
    
    conn.close()
    return render_template('lapor_agenda_km.html', 
                         today_schedules=today_schedules, 
                         km_agendas=km_agendas, 
                         students=students,
                         today=datetime.now())

@app.route('/add-agenda-km', methods=['POST'])
@login_required
@siswa_required
def add_agenda_km():
    try:
        id_siswa = session.get('user_id')
        id_kelas = session.get('id_kelas')
        id_mapel = request.form.get('id_mapel')
        id_guru = request.form.get('id_guru')
        tanggal = datetime.now().strftime('%Y-%m-%d')
        jam_mulai = request.form['jam_mulai']
        jam_selesai = request.form['jam_selesai']
        kehadiran_guru = request.form['kehadiran_guru']
        materi = request.form['materi']
        keterangan = request.form.get('keterangan', '')
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Override kehadiran_guru if teacher has already filled agenda
        cursor.execute("""
            SELECT id_agenda FROM agenda 
            WHERE id_kelas = %s AND id_mapel = %s AND tanggal = %s AND jam_mulai = %s
        """, (id_kelas, id_mapel, tanggal, jam_mulai))
        if cursor.fetchone():
            kehadiran_guru = 'hadir'
        cursor.execute("""
            INSERT INTO agenda_km (id_siswa, id_kelas, id_mapel, tanggal, jam_mulai, jam_selesai, kehadiran_guru, materi, keterangan) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (id_siswa, id_kelas, id_mapel, tanggal, jam_mulai, jam_selesai, kehadiran_guru, materi, keterangan))
        
        # Handle student attendance if teacher is absent
        if kehadiran_guru == 'tidak_hadir':
            student_ids = request.form.getlist('student_ids[]')
            for student_id in student_ids:
                status = request.form.get(f'status_{student_id}')
                if status and status != 'hadir':
                    cursor.execute("""
                        INSERT INTO absensi (id_siswa, status, id_guru, id_kelas, tanggal, id_mapel, jam_mulai, jam_selesai)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, (student_id, status, id_guru, id_kelas, tanggal, id_mapel, jam_mulai, jam_selesai))
        elif kehadiran_guru == 'hadir':
            # Get the id_guru for this schedule to update previous absence reports
            day_names = {'Monday': 'Senin', 'Tuesday': 'Selasa', 'Wednesday': 'Rabu', 'Thursday': 'Kamis', 'Friday': 'Jumat', 'Saturday': 'Sabtu', 'Sunday': 'Minggu'}
            day_name_val = day_names.get(datetime.strptime(tanggal, '%Y-%m-%d').strftime('%A'), 'Senin')
            cursor.execute("SELECT id_guru FROM jadwal WHERE id_kelas=%s AND id_mapel=%s AND hari=%s AND jam_mulai=%s", (id_kelas, id_mapel, day_name_val, jam_mulai))
            jadwal_res = cursor.fetchone()
            if jadwal_res and jadwal_res.get('id_guru'):
                # Update any previous KM reports of absence to present for this teacher today
                cursor.execute("""
                    UPDATE agenda_km ak
                    JOIN jadwal j ON ak.id_mapel = j.id_mapel AND ak.id_kelas = j.id_kelas
                    SET ak.kehadiran_guru = 'hadir'
                    WHERE ak.tanggal = %s AND j.id_guru = %s AND ak.kehadiran_guru = 'tidak_hadir'
                """, (tanggal, jadwal_res['id_guru']))
        
        conn.commit()
        conn.close()
        flash('Laporan agenda kelas berhasil dikirim!', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
    return redirect(url_for('lapor_agenda'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
