import os
import re
import sqlite3
import secrets
import shutil
import time
import threading
import subprocess
import mimetypes
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, make_response, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

mimetypes.add_type('video/mp4', '.mp4')
mimetypes.add_type('video/mp4', '.m4v')
mimetypes.add_type('video/webm', '.webm')
mimetypes.add_type('video/quicktime', '.mov')
mimetypes.add_type('video/x-matroska', '.mkv')
mimetypes.add_type('video/x-msvideo', '.avi')
mimetypes.add_type('video/3gpp', '.3gp')
mimetypes.add_type('video/mp2t', '.ts')

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'elite_study_super_secret_gold_key_@2026_v2')
app.permanent_session_lifetime = timedelta(days=365)
app.config['MAX_CONTENT_LENGTH'] = None

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
CHUNK_FOLDER = os.path.join(BASE_DIR, 'uploads_chunks')
for sub in ['banners', 'videos', 'pdfs', 'avatars', 'thumbnails', 'qualities']:
    os.makedirs(os.path.join(UPLOAD_FOLDER, sub), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, 'static', 'images'), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, 'templates'), exist_ok=True)
os.makedirs(CHUNK_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
DB_PATH = os.path.join(BASE_DIR, 'elite_study.db')
KEYS_TXT_PATH = os.path.join(BASE_DIR, '10000_access_keys.txt')
KEY_VALIDITY_SECONDS = 30 * 3600

ASSEMBLE_JOBS = {}
ASSEMBLE_LOCK = threading.Lock()

CATEGORY_LABELS = {
    'class_10': 'Class 10',
    'class_11': 'Class 11',
    'class_12': 'Class 12',
    'jee': 'JEE',
    'neet': 'NEET',
}

SYLLABUS_BY_CATEGORY = {
    'class_10': {
        'Syllabus & Blueprint': [
            'Complete Class 10 Latest Syllabus & Exam Pattern',
            'Deleted Topics & Marking Scheme Guide'
        ],
        'Mathematics': [
            'Ch 1: Real Numbers',
            'Ch 2: Polynomials',
            'Ch 3: Pair of Linear Equations in Two Variables',
            'Ch 4: Quadratic Equations',
            'Ch 5: Arithmetic Progressions',
            'Ch 6: Triangles',
            'Ch 7: Coordinate Geometry',
            'Ch 8: Introduction to Trigonometry',
            'Ch 9: Some Applications of Trigonometry',
            'Ch 10: Circles',
            'Ch 11: Areas Related to Circles',
            'Ch 12: Surface Areas and Volumes',
            'Ch 13: Statistics',
            'Ch 14: Probability'
        ],
        'Science': [
            'Ch 1: Chemical Reactions and Equations',
            'Ch 2: Acids, Bases and Salts',
            'Ch 3: Metals and Non-metals',
            'Ch 4: Carbon and its Compounds',
            'Ch 5: Life Processes',
            'Ch 6: Control and Coordination',
            'Ch 7: How do Organisms Reproduce?',
            'Ch 8: Heredity',
            'Ch 9: Light – Reflection and Refraction',
            'Ch 10: The Human Eye and the Colourful World',
            'Ch 11: Electricity',
            'Ch 12: Magnetic Effects of Electric Current',
            'Ch 13: Our Environment'
        ],
        'Social Science (SST)': [
            'History Ch 1: The Rise of Nationalism in Europe',
            'History Ch 2: Nationalism in India',
            'History Ch 3: The Making of a Global World',
            'History Ch 4: The Age of Industrialisation',
            'History Ch 5: Print Culture and the Modern World',
            'Geography Ch 1: Resources and Development',
            'Geography Ch 2: Forest and Wildlife Resources',
            'Geography Ch 3: Water Resources',
            'Geography Ch 4: Agriculture',
            'Geography Ch 5: Minerals and Energy Resources',
            'Geography Ch 6: Manufacturing Industries',
            'Geography Ch 7: Lifelines of National Economy',
            'Civics Ch 1: Power Sharing',
            'Civics Ch 2: Federalism',
            'Civics Ch 3: Gender, Religion and Caste',
            'Civics Ch 4: Political Parties',
            'Civics Ch 5: Outcomes of Democracy',
            'Economics Ch 1: Development',
            'Economics Ch 2: Sectors of the Indian Economy',
            'Economics Ch 3: Money and Credit',
            'Economics Ch 4: Globalisation and the Indian Economy'
        ],
        'English': [
            'First Flight (Prose): A Letter to God & Nelson Mandela',
            'First Flight (Prose): Two Stories About Flying & Anne Frank',
            'First Flight (Prose): Glimpses of India & Mijbil the Otter',
            'First Flight (Prose): Madam Rides the Bus, Sermon at Benares & Proposal',
            'First Flight (Poetry): Complete Poems Collection',
            'Footprints Without Feet: Complete Supplementary Chapters',
            'English Grammar & Creative Writing Skills'
        ],
        'Hindi': [
            'क्षितिज (गद्य खंड) - सभी अध्याय',
            'क्षितिज (काव्य खंड) - सभी अध्याय',
            'कृतिका - सभी अध्याय',
            'स्पर्श एवं संचयन (Course B)',
            'हिंदी व्याकरण एवं लेखन कौशल'
        ],
        'Information Technology (IT)': [
            'Part A: Employability Skills (Units 1 to 5)',
            'Part B Unit 1: Digital Documentation (Advanced)',
            'Part B Unit 2: Electronic Spreadsheet (Advanced)',
            'Part B Unit 3: Database Management System (DBMS)',
            'Part B Unit 4: Web Applications and Security'
        ]
    },
    'class_11': {
        'Syllabus & Roadmap': [
            'Class 11 Complete Syllabus & Study Plan',
            'Important Formulas & NCERT Highlights'
        ],
        'Physics': [
            'Ch 1: Units and Measurements',
            'Ch 2: Motion in a Straight Line',
            'Ch 3: Motion in a Plane',
            'Ch 4: Laws of Motion',
            'Ch 5: Work, Energy and Power',
            'Ch 6: System of Particles and Rotational Motion',
            'Ch 7: Gravitation',
            'Ch 8: Mechanical Properties of Solids',
            'Ch 9: Mechanical Properties of Fluids',
            'Ch 10: Thermal Properties of Matter & Thermodynamics',
            'Ch 11: Kinetic Theory, Oscillations & Waves'
        ],
        'Chemistry': [
            'Ch 1: Some Basic Concepts of Chemistry',
            'Ch 2: Structure of Atom',
            'Ch 3: Classification of Elements & Periodicity',
            'Ch 4: Chemical Bonding and Molecular Structure',
            'Ch 5: Thermodynamics',
            'Ch 6: Equilibrium',
            'Ch 7: Redox Reactions',
            'Ch 8: Organic Chemistry – Some Basic Principles & Techniques',
            'Ch 9: Hydrocarbons'
        ],
        'Mathematics': [
            'Ch 1: Sets',
            'Ch 2: Relations and Functions',
            'Ch 3: Trigonometric Functions',
            'Ch 4: Complex Numbers and Quadratic Equations',
            'Ch 5: Linear Inequalities',
            'Ch 6: Permutations and Combinations',
            'Ch 7: Binomial Theorem',
            'Ch 8: Sequences and Series',
            'Ch 9: Straight Lines',
            'Ch 10: Conic Sections',
            'Ch 11: Introduction to Three Dimensional Geometry',
            'Ch 12: Limits and Derivatives',
            'Ch 13: Statistics & Probability'
        ],
        'Biology': [
            'Ch 1: The Living World',
            'Ch 2: Biological Classification',
            'Ch 3: Plant Kingdom',
            'Ch 4: Animal Kingdom',
            'Ch 5: Morphology of Flowering Plants',
            'Ch 6: Anatomy of Flowering Plants',
            'Ch 7: Structural Organisation in Animals',
            'Ch 8: Cell: The Unit of Life',
            'Ch 9: Biomolecules',
            'Ch 10: Cell Cycle and Cell Division',
            'Ch 11: Photosynthesis in Higher Plants',
            'Ch 12: Respiration in Plants',
            'Ch 13: Plant Growth and Development',
            'Ch 14: Breathing and Exchange of Gases',
            'Ch 15: Body Fluids and Circulation',
            'Ch 16: Excretory Products and their Elimination',
            'Ch 17: Locomotion and Movement',
            'Ch 18: Neural Control and Coordination',
            'Ch 19: Chemical Coordination and Integration'
        ]
    },
    'class_12': {
        'Syllabus & Board Planner': [
            'Class 12 Board Syllabus, Blueprint & Weightage',
            'Sample Paper & PYQ Strategy'
        ],
        'Physics': [
            'Ch 1: Electric Charges and Fields',
            'Ch 2: Electrostatic Potential and Capacitance',
            'Ch 3: Current Electricity',
            'Ch 4: Moving Charges and Magnetism',
            'Ch 5: Magnetism and Matter',
            'Ch 6: Electromagnetic Induction',
            'Ch 7: Alternating Current',
            'Ch 8: Electromagnetic Waves',
            'Ch 9: Ray Optics and Optical Instruments',
            'Ch 10: Wave Optics',
            'Ch 11: Dual Nature of Radiation and Matter',
            'Ch 12: Atoms',
            'Ch 13: Nuclei',
            'Ch 14: Semiconductor Electronics: Materials, Devices & Simple Circuits'
        ],
        'Chemistry': [
            'Ch 1: Solutions',
            'Ch 2: Electrochemistry',
            'Ch 3: Chemical Kinetics',
            'Ch 4: The d and f Block Elements',
            'Ch 5: Coordination Compounds',
            'Ch 6: Haloalkanes and Haloarenes',
            'Ch 7: Alcohols, Phenols and Ethers',
            'Ch 8: Aldehydes, Ketones and Carboxylic Acids',
            'Ch 9: Amines',
            'Ch 10: Biomolecules'
        ],
        'Mathematics': [
            'Ch 1: Relations and Functions',
            'Ch 2: Inverse Trigonometric Functions',
            'Ch 3: Matrices',
            'Ch 4: Determinants',
            'Ch 5: Continuity and Differentiability',
            'Ch 6: Applications of Derivatives',
            'Ch 7: Integrals',
            'Ch 8: Applications of Integrals',
            'Ch 9: Differential Equations',
            'Ch 10: Vector Algebra',
            'Ch 11: Three Dimensional Geometry',
            'Ch 12: Linear Programming',
            'Ch 13: Probability'
        ],
        'Biology': [
            'Ch 1: Sexual Reproduction in Flowering Plants',
            'Ch 2: Human Reproduction',
            'Ch 3: Reproductive Health',
            'Ch 4: Principles of Inheritance and Variation',
            'Ch 5: Molecular Basis of Inheritance',
            'Ch 6: Evolution',
            'Ch 7: Human Health and Disease',
            'Ch 8: Microbes in Human Welfare',
            'Ch 9: Biotechnology: Principles and Processes',
            'Ch 10: Biotechnology and its Applications',
            'Ch 11: Organisms and Populations',
            'Ch 12: Ecosystem',
            'Ch 13: Biodiversity and Conservation'
        ]
    },
    'jee': {
        'JEE Strategy & PYQs': [
            'JEE Main & Advanced Complete Syllabus & Weightage',
            'Chapter-wise PYQ Practice & Test Series'
        ],
        'Physics (JEE)': [
            'Kinematics & Laws of Motion',
            'Work, Power, Energy & Circular Motion',
            'Center of Mass, Momentum & Rotational Motion',
            'Gravitation, Properties of Matter & Thermodynamics',
            'SHM & Waves',
            'Electrostatics & Current Electricity',
            'Magnetism & EMI / AC',
            'Ray Optics, Wave Optics & Modern Physics'
        ],
        'Chemistry (JEE)': [
            'Mole Concept, Atomic Structure & Chemical Bonding',
            'Thermodynamics, Equilibrium & Electrochemistry',
            'Chemical Kinetics & Solutions',
            'Periodic Table & Coordination Compounds',
            'GOC, Isomerism & Hydrocarbons',
            'Haloalkanes, Alcohols, Carbonyls, Amines & Biomolecules'
        ],
        'Mathematics (JEE)': [
            'Quadratic Equations, Sequences & Complex Numbers',
            'Trigonometry, Straight Lines & Conic Sections',
            'Matrices, Determinants, P&C & Binomial Theorem',
            'Functions, Limits, Continuity & Differentiability',
            'AOD, Indefinite & Definite Integration, Differential Equations',
            'Vectors, 3D Geometry & Probability'
        ]
    },
    'neet': {
        'NEET Strategy & NCERT Line-by-Line': [
            'NEET UG Latest Syllabus & NCERT High-Yield Topics',
            'NCERT Exemplar, Assertion-Reason & Mock Tests'
        ],
        'Biology (Botany & Zoology)': [
            'Diversity in Living World & Structural Organisation',
            'Cell Structure, Biomolecules & Cell Division',
            'Plant Physiology (Photosynthesis, Respiration, Growth)',
            'Human Physiology (All 7 Systems)',
            'Reproduction in Plants & Humans',
            'Genetics & Molecular Basis of Inheritance',
            'Evolution, Human Health & Biotechnology',
            'Ecology & Biodiversity'
        ],
        'Physics (NEET)': [
            'Units, Kinematics & Laws of Motion',
            'Work, Energy, Power & Rotational Motion',
            'Gravitation, Solids, Fluids & Thermal Physics',
            'SHM & Waves',
            'Electrostatics, Current Electricity & Magnetism',
            'EMI, AC, Optics, Dual Nature, Atoms, Nuclei & Semiconductors'
        ],
        'Chemistry (NEET)': [
            'Physical Chemistry: Mole, Equilibrium, Kinetics, Electrochemistry, Solutions, Thermo',
            'Inorganic Chemistry: Bonding, Periodicity, Coordination, d & f Block',
            'Organic Chemistry: GOC, Hydrocarbons, Haloalkanes, Alcohols, Aldehydes/Ketones, Amines, Biomolecules'
        ]
    }
}


def _safe_video_filename(raw_name):
    raw = (raw_name or '').strip()
    _, ext = os.path.splitext(raw)
    clean_ext = re.sub(r'[^A-Za-z0-9.]', '', ext.lower())
    if not clean_ext or len(clean_ext) > 8:
        clean_ext = '.mp4'
    base = secure_filename(os.path.splitext(raw)[0]) or 'lecture_video'
    return f"{base}{clean_ext}"


def _normalize_key_code(raw_code):
    if not raw_code:
        return ''
    s = str(raw_code).strip().upper()
    for ch in ['–', '—', '−', ' ']:
        s = s.replace(ch, '-')
    while '--' in s:
        s = s.replace('--', '-')
    return s.strip('-')


def _normalize_category(raw_cat, title=''):
    val = (raw_cat or '').strip().lower()
    aliases = {
        '10': 'class_10', 'class 10': 'class_10', 'class_10': 'class_10', '10th': 'class_10',
        '11': 'class_11', 'class 11': 'class_11', 'class_11': 'class_11', '11th': 'class_11',
        '12': 'class_12', 'class 12': 'class_12', 'class_12': 'class_12', '12th': 'class_12',
        'jee': 'jee', 'jee main': 'jee', 'jee advanced': 'jee',
        'neet': 'neet', 'neet ug': 'neet',
    }
    if val in aliases:
        return aliases[val]
    t = (title or '').lower()
    if 'neet' in t:
        return 'neet'
    if 'jee' in t:
        return 'jee'
    if '12' in t:
        return 'class_12'
    if '11' in t:
        return 'class_11'
    return 'class_10'


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def _parse_live_stream_url(raw_url):
    raw = (raw_url or '').strip()
    if not raw:
        return {
            'is_live': False,
            'raw_url': '',
            'embed_url': '',
            'is_direct_video': False,
            'is_hls': False
        }

    if raw.startswith('<iframe'):
        m = re.search(r'src=["\']([^"\']+)["\']', raw, flags=re.IGNORECASE)
        if m:
            raw = m.group(1).strip()

    if not re.match(r'^https?://', raw, flags=re.IGNORECASE):
        if raw.startswith('//'):
            raw = 'https:' + raw
        else:
            raw = 'https://' + raw

    parsed = urlparse(raw)
    host = (parsed.netloc or '').lower()
    path = (parsed.path or '').strip()
    qs = parse_qs(parsed.query or '')

    if 'youtube.com' in host or 'youtu.be' in host or 'youtube-nocookie.com' in host:
        video_id = ''
        if 'youtu.be' in host:
            video_id = path.lstrip('/').split('/')[0]
        elif path.startswith('/watch'):
            video_id = (qs.get('v') or [''])[0]
        elif path.startswith('/live/'):
            video_id = path.split('/live/', 1)[1].split('/')[0]
        elif path.startswith('/embed/'):
            video_id = path.split('/embed/', 1)[1].split('/')[0]
        elif path.startswith('/shorts/'):
            video_id = path.split('/shorts/', 1)[1].split('/')[0]
        elif path.startswith('/v/'):
            video_id = path.split('/v/', 1)[1].split('/')[0]

        if video_id:
            clean_vid = re.sub(r'[^A-Za-z0-9_-]', '', video_id)
            return {
                'is_live': True,
                'raw_url': raw,
                'embed_url': f'https://www.youtube.com/embed/{clean_vid}?autoplay=1&rel=0&modestbranding=1',
                'is_direct_video': False,
                'is_hls': False
            }

        if '/live_stream' in path and qs.get('channel'):
            ch_id = re.sub(r'[^A-Za-z0-9_-]', '', qs['channel'][0])
            return {
                'is_live': True,
                'raw_url': raw,
                'embed_url': f'https://www.youtube.com/embed/live_stream?channel={ch_id}&autoplay=1&rel=0',
                'is_direct_video': False,
                'is_hls': False
            }

    if 'vimeo.com' in host:
        m = re.search(r'/(\d+)', path)
        if m:
            return {
                'is_live': True,
                'raw_url': raw,
                'embed_url': f'https://player.vimeo.com/video/{m.group(1)}?autoplay=1',
                'is_direct_video': False,
                'is_hls': False
            }

    if 'drive.google.com' in host:
        m = re.search(r'/file/d/([^/]+)', path)
        fid = m.group(1) if m else (qs.get('id') or [''])[0]
        if fid:
            return {
                'is_live': True,
                'raw_url': raw,
                'embed_url': f'https://drive.google.com/file/d/{fid}/preview',
                'is_direct_video': False,
                'is_hls': False
            }

    lower_path = path.lower()
    is_hls = lower_path.endswith('.m3u8')
    is_direct = any(lower_path.endswith(ext) for ext in ('.mp4', '.webm', '.ogg', '.mov', '.mkv', '.m3u8'))
    return {
        'is_live': True,
        'raw_url': raw,
        'embed_url': raw,
        'is_direct_video': is_direct,
        'is_hls': is_hls
    }


def _normalize_rel_upload(stored_path, folder_name):
    if not stored_path:
        return ''
    raw = str(stored_path).strip().replace('\\', '/')
    for prefix in [
        f'/static/uploads/{folder_name}/',
        f'static/uploads/{folder_name}/',
        f'uploads/{folder_name}/',
        f'/{folder_name}/',
        f'{folder_name}/',
    ]:
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
            break
    raw = raw.lstrip('/')
    basename = os.path.basename(raw)
    if basename in ('', '.', '..'):
        return ''
    return basename


def _resolve_media_disk_path(stored_path, folder_name):
    fname = _normalize_rel_upload(stored_path, folder_name)
    if not fname:
        return '', ''
    primary = os.path.join(app.config['UPLOAD_FOLDER'], folder_name, fname)
    if os.path.isfile(primary) and os.path.getsize(primary) > 0:
        return fname, primary

    fallback_dirs = [
        os.path.join(app.config['UPLOAD_FOLDER'], folder_name),
        app.config['UPLOAD_FOLDER'],
        os.path.join(BASE_DIR, 'static', folder_name),
    ]
    target_lower = fname.lower()
    for d in fallback_dirs:
        if not os.path.isdir(d):
            continue
        direct = os.path.join(d, fname)
        if os.path.isfile(direct) and os.path.getsize(direct) > 0:
            if d != os.path.join(app.config['UPLOAD_FOLDER'], folder_name):
                try:
                    shutil.copy2(direct, primary)
                    return fname, primary
                except OSError:
                    return fname, direct
            return fname, direct
        try:
            for entry in os.listdir(d):
                if entry.lower() == target_lower:
                    cand = os.path.join(d, entry)
                    if os.path.isfile(cand) and os.path.getsize(cand) > 0:
                        if d != os.path.join(app.config['UPLOAD_FOLDER'], folder_name):
                            try:
                                shutil.copy2(cand, os.path.join(app.config['UPLOAD_FOLDER'], folder_name, entry))
                                return entry, os.path.join(app.config['UPLOAD_FOLDER'], folder_name, entry)
                            except OSError:
                                return entry, cand
                        return entry, cand
        except OSError:
            pass
    return fname, ''


def _remove_upload_file(rel_url):
    if not rel_url:
        return
    clean_rel = str(rel_url).lstrip('/')
    if clean_rel.startswith('static/'):
        full_path = os.path.join(BASE_DIR, clean_rel.replace('/', os.sep))
        if os.path.isfile(full_path) and 'default_banner' not in full_path:
            try:
                os.remove(full_path)
            except OSError:
                pass


def _format_seconds_duration(total_seconds):
    try:
        sec = int(round(float(total_seconds)))
    except (TypeError, ValueError):
        return ''
    if sec <= 0:
        return ''
    hrs = sec // 3600
    mins = (sec % 3600) // 60
    rem_sec = sec % 60
    if hrs > 0:
        return f"{hrs}h {mins:02d}m {rem_sec:02d}s"
    return f"{mins}m {rem_sec:02d}s"


def _detect_video_duration_from_disk(disk_path):
    if not disk_path or not os.path.isfile(disk_path):
        return ''
    try:
        import importlib
        mutagen_module = importlib.import_module('mutagen')
        MutagenFile = getattr(mutagen_module, 'File')
        mf = MutagenFile(disk_path)
        if mf and getattr(mf, 'info', None) and getattr(mf.info, 'length', 0):
            fmt = _format_seconds_duration(mf.info.length)
            if fmt:
                return fmt
    except Exception:
        pass
    return ''


def _repair_orphan_materials_and_chapters(cursor):
    subjects = cursor.execute("SELECT id, name FROM subjects").fetchall()
    for s in subjects:
        sid = s['id']
        chapters = cursor.execute("SELECT id FROM chapters WHERE subject_id = ? ORDER BY id ASC", (sid,)).fetchall()
        if not chapters:
            cursor.execute("INSERT INTO chapters (subject_id, name) VALUES (?, ?)", (sid, 'Chapter 1: All Lectures & Notes'))
            default_ch_id = cursor.lastrowid
        else:
            default_ch_id = chapters[0]['id']

        cursor.execute(
            """UPDATE materials
               SET chapter_id = ?
               WHERE subject_id = ?
                 AND (chapter_id IS NULL OR chapter_id NOT IN (SELECT id FROM chapters WHERE subject_id = ?))""",
            (default_ch_id, sid, sid)
        )


def _fetch_materials_for_chapter_smart(cur, chapter_id):
    _repair_orphan_materials_and_chapters(cur)
    ch_row = cur.execute("SELECT id, subject_id, name FROM chapters WHERE id = ?", (chapter_id,)).fetchone()
    if not ch_row:
        return []

    rows = cur.execute(
        "SELECT * FROM materials WHERE chapter_id = ? AND subject_id = ? ORDER BY id ASC",
        (chapter_id, ch_row['subject_id'])
    ).fetchall()
    if rows:
        return rows

    direct_ch_rows = cur.execute(
        "SELECT * FROM materials WHERE chapter_id = ? ORDER BY id ASC",
        (chapter_id,)
    ).fetchall()
    if direct_ch_rows:
        for m in direct_ch_rows:
            cur.execute("UPDATE materials SET subject_id = ? WHERE id = ?", (ch_row['subject_id'], m['id']))
        return cur.execute(
            "SELECT * FROM materials WHERE chapter_id = ? AND subject_id = ? ORDER BY id ASC",
            (chapter_id, ch_row['subject_id'])
        ).fetchall()

    subj_row = cur.execute("SELECT id, course_id, name FROM subjects WHERE id = ?", (ch_row['subject_id'],)).fetchone()
    if subj_row:
        same_ch_rows = cur.execute(
            """SELECT m.*
               FROM materials m
               JOIN chapters c ON m.chapter_id = c.id
               JOIN subjects s ON m.subject_id = s.id
               WHERE s.course_id = ?
                 AND LOWER(TRIM(s.name)) = LOWER(TRIM(?))
                 AND LOWER(TRIM(c.name)) = LOWER(TRIM(?))
               ORDER BY m.id ASC""",
            (subj_row['course_id'], subj_row['name'], ch_row['name'])
        ).fetchall()
        if same_ch_rows:
            for m in same_ch_rows:
                cur.execute(
                    "UPDATE materials SET subject_id = ?, chapter_id = ? WHERE id = ?",
                    (subj_row['id'], chapter_id, m['id'])
                )
            return cur.execute(
                "SELECT * FROM materials WHERE chapter_id = ? AND subject_id = ? ORDER BY id ASC",
                (chapter_id, subj_row['id'])
            ).fetchall()

    return []


def _write_keys_txt_file(cursor):
    rows = cursor.execute("SELECT key_code FROM access_keys ORDER BY id ASC").fetchall()
    lines = [r[0].strip() for r in rows if r[0] and r[0].strip()]
    with open(KEYS_TXT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def seed_access_keys(cursor, count=10000):
    file_keys = []
    if os.path.isfile(KEYS_TXT_PATH):
        try:
            with open(KEYS_TXT_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    norm = _normalize_key_code(line)
                    if norm:
                        file_keys.append(norm)
        except Exception:
            file_keys = []

    existing = {
        _normalize_key_code(r[0])
        for r in cursor.execute("SELECT key_code FROM access_keys").fetchall()
        if r[0]
    }
    generated = 0

    for fk in file_keys:
        if fk not in existing:
            existing.add(fk)
            cursor.execute("INSERT OR IGNORE INTO access_keys (key_code, is_used) VALUES (?, 0)", (fk,))
            generated += 1

    target = max(count, len(existing))
    attempts = 0
    max_attempts = target * 12
    while len(existing) < target and attempts < max_attempts:
        attempts += 1
        code = f"ELITE-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}-{secrets.token_hex(1).upper()}"
        if code not in existing:
            existing.add(code)
            cursor.execute("INSERT OR IGNORE INTO access_keys (key_code, is_used) VALUES (?, 0)", (code,))
            generated += 1

    _write_keys_txt_file(cursor)
    return generated


def _get_site_logo_url(conn=None):
    close_after = False
    if conn is None:
        conn = get_db()
        close_after = True
    try:
        row = conn.execute("SELECT logo_path FROM site_settings WHERE id = 1").fetchone()
        val = (row['logo_path'] if row and 'logo_path' in row.keys() else '') or '/static/images/elite_logo.jpg'
        clean = val.strip()
        if clean.startswith('/static/'):
            disk_p = os.path.join(BASE_DIR, clean.lstrip('/').replace('/', os.sep))
            if os.path.isfile(disk_p):
                return clean
        fallback = '/static/images/elite_logo.jpg'
        if os.path.isfile(os.path.join(BASE_DIR, 'static', 'images', 'elite_logo.jpg')):
            return fallback
        return ''
    finally:
        if close_after:
            conn.close()


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL,
                    password TEXT NOT NULL,
                    avatar_path TEXT DEFAULT '',
                    is_admin INTEGER DEFAULT 0,
                    is_blocked INTEGER DEFAULT 0,
                    is_unlocked INTEGER DEFAULT 0,
                    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )""")

    cols = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
    if 'avatar_path' not in cols:
        c.execute("ALTER TABLE users ADD COLUMN avatar_path TEXT DEFAULT ''")
    if 'unlock_expires_at' not in cols:
        c.execute("ALTER TABLE users ADD COLUMN unlock_expires_at REAL DEFAULT NULL")
    if 'active_key_code' not in cols:
        c.execute("ALTER TABLE users ADD COLUMN active_key_code TEXT DEFAULT ''")

    c.execute("""CREATE TABLE IF NOT EXISTS site_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    screenshot_blocker INTEGER DEFAULT 0,
                    logo_path TEXT DEFAULT '/static/images/elite_logo.jpg',
                    live_stream_url TEXT DEFAULT '',
                    live_stream_title TEXT DEFAULT 'LIVE CLASS STREAM',
                    live_stream_banner TEXT DEFAULT '',
                    live_course_id INTEGER DEFAULT NULL
                )""")
    scols = [r[1] for r in c.execute("PRAGMA table_info(site_settings)").fetchall()]
    if 'logo_path' not in scols:
        c.execute("ALTER TABLE site_settings ADD COLUMN logo_path TEXT DEFAULT '/static/images/elite_logo.jpg'")
    if 'live_stream_url' not in scols:
        c.execute("ALTER TABLE site_settings ADD COLUMN live_stream_url TEXT DEFAULT ''")
    if 'live_stream_title' not in scols:
        c.execute("ALTER TABLE site_settings ADD COLUMN live_stream_title TEXT DEFAULT 'LIVE CLASS STREAM'")
    if 'live_stream_banner' not in scols:
        c.execute("ALTER TABLE site_settings ADD COLUMN live_stream_banner TEXT DEFAULT ''")
    if 'live_course_id' not in scols:
        c.execute("ALTER TABLE site_settings ADD COLUMN live_course_id INTEGER DEFAULT NULL")
    c.execute("INSERT OR IGNORE INTO site_settings (id, screenshot_blocker, logo_path, live_stream_url, live_stream_title, live_stream_banner, live_course_id) VALUES (1, 0, '/static/images/elite_logo.jpg', '', 'LIVE CLASS STREAM', '', NULL)")
    c.execute("UPDATE site_settings SET logo_path = '/static/images/elite_logo.jpg' WHERE id = 1 AND (logo_path IS NULL OR logo_path = '')")

    c.execute("""CREATE TABLE IF NOT EXISTS courses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    category TEXT DEFAULT 'class_10',
                    description TEXT,
                    tag TEXT DEFAULT 'New',
                    validity TEXT DEFAULT '30 Mar 2027',
                    banner_path TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )""")

    ccols = [r[1] for r in c.execute("PRAGMA table_info(courses)").fetchall()]
    if 'category' not in ccols:
        c.execute("ALTER TABLE courses ADD COLUMN category TEXT DEFAULT 'class_10'")
    if 'tag' not in ccols:
        c.execute("ALTER TABLE courses ADD COLUMN tag TEXT DEFAULT 'New'")
    if 'validity' not in ccols:
        c.execute("ALTER TABLE courses ADD COLUMN validity TEXT DEFAULT '30 Mar 2027'")
    if 'live_url' not in ccols:
        c.execute("ALTER TABLE courses ADD COLUMN live_url TEXT DEFAULT ''")
    if 'live_title' not in ccols:
        c.execute("ALTER TABLE courses ADD COLUMN live_title TEXT DEFAULT ''")
    if 'live_banner' not in ccols:
        c.execute("ALTER TABLE courses ADD COLUMN live_banner TEXT DEFAULT ''")

    c.execute("""CREATE TABLE IF NOT EXISTS subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    course_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
                )""")

    c.execute("""CREATE TABLE IF NOT EXISTS chapters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE CASCADE
                )""")

    c.execute("""CREATE TABLE IF NOT EXISTS materials (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject_id INTEGER NOT NULL,
                    chapter_id INTEGER DEFAULT NULL,
                    title TEXT NOT NULL,
                    video_path TEXT,
                    pdf_path TEXT,
                    thumb_path TEXT DEFAULT '',
                    duration TEXT DEFAULT 'Video Lecture',
                    views INTEGER DEFAULT 0,
                    likes INTEGER DEFAULT 0,
                    dislikes INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE CASCADE
                )""")

    mcols = [r[1] for r in c.execute("PRAGMA table_info(materials)").fetchall()]
    if 'chapter_id' not in mcols:
        c.execute("ALTER TABLE materials ADD COLUMN chapter_id INTEGER DEFAULT NULL")
    if 'thumb_path' not in mcols:
        c.execute("ALTER TABLE materials ADD COLUMN thumb_path TEXT DEFAULT ''")
    if 'views' not in mcols:
        c.execute("ALTER TABLE materials ADD COLUMN views INTEGER DEFAULT 0")
    if 'dislikes' not in mcols:
        c.execute("ALTER TABLE materials ADD COLUMN dislikes INTEGER DEFAULT 0")

    _repair_orphan_materials_and_chapters(c)

    c.execute("""CREATE TABLE IF NOT EXISTS user_reactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    material_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    reaction TEXT NOT NULL,
                    UNIQUE(material_id, user_id)
                )""")

    c.execute("""CREATE TABLE IF NOT EXISTS comments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    material_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    parent_id INTEGER DEFAULT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )""")

    c.execute("""CREATE TABLE IF NOT EXISTS comment_likes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    comment_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    UNIQUE(comment_id, user_id)
                )""")

    c.execute("""CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    course_id INTEGER DEFAULT NULL,
                    subject_id INTEGER DEFAULT NULL,
                    chapter_id INTEGER DEFAULT NULL,
                    material_id INTEGER DEFAULT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )""")

    ncols = [r[1] for r in c.execute("PRAGMA table_info(notifications)").fetchall()]
    for col_name, col_def in [
        ('course_id', 'INTEGER DEFAULT NULL'),
        ('subject_id', 'INTEGER DEFAULT NULL'),
        ('chapter_id', 'INTEGER DEFAULT NULL'),
        ('material_id', 'INTEGER DEFAULT NULL')
    ]:
        if col_name not in ncols:
            c.execute(f"ALTER TABLE notifications ADD COLUMN {col_name} {col_def}")

    c.execute("""CREATE TABLE IF NOT EXISTS access_keys (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key_code TEXT UNIQUE NOT NULL,
                    is_used INTEGER DEFAULT 0,
                    used_by TEXT DEFAULT NULL,
                    used_by_user_id INTEGER DEFAULT NULL,
                    used_at REAL DEFAULT NULL,
                    expires_at REAL DEFAULT NULL
                )""")
    ak_cols = [r[1] for r in c.execute("PRAGMA table_info(access_keys)").fetchall()]
    if 'used_by_user_id' not in ak_cols:
        c.execute("ALTER TABLE access_keys ADD COLUMN used_by_user_id INTEGER DEFAULT NULL")
    if 'used_at' not in ak_cols:
        c.execute("ALTER TABLE access_keys ADD COLUMN used_at REAL DEFAULT NULL")
    if 'expires_at' not in ak_cols:
        c.execute("ALTER TABLE access_keys ADD COLUMN expires_at REAL DEFAULT NULL")

    c.execute("""CREATE TABLE IF NOT EXISTS ad_sessions (
                    id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    started_at REAL NOT NULL,
                    completed INTEGER DEFAULT 0
                )""")

    c.execute("""CREATE TABLE IF NOT EXISTS ad_revenue_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    key_code TEXT NOT NULL,
                    reward_amount REAL DEFAULT 2.50,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )""")

    c.execute("""CREATE TABLE IF NOT EXISTS revenue_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    per_key_reward REAL DEFAULT 2.50,
                    min_ad_seconds INTEGER DEFAULT 8,
                    daily_limit_per_user INTEGER DEFAULT 3
                )""")
    c.execute("""INSERT OR IGNORE INTO revenue_settings (id, per_key_reward, min_ad_seconds, daily_limit_per_user)
                 VALUES (1, 2.50, 8, 3)""")

    c.execute("SELECT * FROM users WHERE username = 'admin'")
    if not c.fetchone():
        c.execute(
            "INSERT INTO users (username, full_name, password, is_admin, is_unlocked) VALUES (?, ?, ?, 1, 1)",
            ('admin', 'Elite Admin', generate_password_hash('admin123'))
        )

    total_keys_now = c.execute("SELECT COUNT(*) FROM access_keys").fetchone()[0]
    if total_keys_now < 10000:
        seed_access_keys(c, count=10000)
    elif not os.path.isfile(KEYS_TXT_PATH):
        _write_keys_txt_file(c)

    if c.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] == 0:
        c.execute(
            "INSERT INTO notifications (title, message) VALUES (?, ?)",
            ("Welcome to ELITE STUDY!", "Batches & Chapters open hain; Lectures aur PDFs 30h key se unlock hote hain.")
        )

    conn.commit()
    conn.close()


init_db()


def _ensure_perf_indexes():
    try:
        conn = get_db()
        conn.execute("CREATE INDEX IF NOT EXISTS idx_subjects_course ON subjects(course_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_chapters_subject ON chapters(subject_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_materials_chapter ON materials(chapter_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_materials_subject ON materials(subject_id)")
        conn.commit()
        conn.close()
    except Exception:
        pass


_ensure_perf_indexes()


@app.after_request
def _add_fast_cache_headers(response):
    if request.path.startswith('/static/'):
        if 'Cache-Control' not in response.headers:
            response.headers['Cache-Control'] = 'public, max-age=86400, immutable'
    elif request.path.startswith('/api/'):
        if 'Cache-Control' not in response.headers:
            response.headers['Cache-Control'] = 'no-store'
    return response


def _sync_user_unlock_expiry(conn, user_row):
    if not user_row:
        return False, 0
    if user_row['is_admin'] == 1:
        return True, -1
    if user_row['is_unlocked'] != 1:
        return False, 0
    exp = user_row['unlock_expires_at'] if 'unlock_expires_at' in user_row.keys() else None
    now_ts = time.time()
    if exp is None:
        exp = now_ts + KEY_VALIDITY_SECONDS
        conn.execute("UPDATE users SET unlock_expires_at = ? WHERE id = ?", (exp, user_row['id']))
        conn.commit()
    remaining = int(float(exp) - now_ts)
    if remaining <= 0:
        conn.execute(
            "UPDATE users SET is_unlocked = 0, unlock_expires_at = NULL WHERE id = ?",
            (user_row['id'],)
        )
        conn.commit()
        return False, 0
    return True, remaining


@app.errorhandler(500)
def internal_server_error(e):
    if request.path.startswith('/api/') or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'success': False, 'message': 'Server error aaya, kripya dobara try karein.'}), 500
    return "Internal Server Error", 500


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({'success': False, 'message': 'Login required'}), 401
            return redirect(url_for('auth'))
        session.permanent = True
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
        conn.close()
        if not user or user['is_blocked'] == 1:
            session.clear()
            if request.path.startswith('/api/'):
                return jsonify({'success': False, 'message': 'Account blocked'}), 403
            return redirect(url_for('auth', error="Aapka account block kar diya gaya hai."))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session or session.get('is_admin') != 1:
            return jsonify({'success': False, 'message': 'Admin access required'}), 403
        conn = get_db()
        user = conn.execute("SELECT is_admin, is_blocked FROM users WHERE id = ?", (session['user_id'],)).fetchone()
        conn.close()
        if not user or user['is_admin'] != 1 or user['is_blocked'] == 1:
            session.clear()
            return jsonify({'success': False, 'message': 'Admin access revoked'}), 403
        return f(*args, **kwargs)
    return decorated


def _get_or_create_quality_rendition(disk_path, fname, quality):
    q = (quality or '720p').strip().lower()
    if q not in ('240p', '360p', '480p'):
        return disk_path
    height_map = {'240p': '240', '360p': '360', '480p': '480'}
    crf_map = {'240p': '32', '360p': '30', '480p': '28'}
    ffmpeg_bin = shutil.which('ffmpeg')

    base_no_ext = os.path.splitext(fname)[0]
    q_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'qualities')
    os.makedirs(q_dir, exist_ok=True)
    out_file = os.path.join(q_dir, f"{base_no_ext}_{q}.mp4")
    tmp_file = os.path.join(q_dir, f"{base_no_ext}_{q}.tmp.mp4")

    if os.path.isfile(out_file) and os.path.getsize(out_file) > 10240:
        return out_file

    if ffmpeg_bin and not os.path.isfile(tmp_file):
        def _run_ffmpeg():
            try:
                cmd = [
                    ffmpeg_bin, '-nostdin', '-y', '-i', disk_path,
                    '-vf', f"scale=-2:{height_map[q]}",
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', crf_map[q],
                    '-c:a', 'aac', '-b:a', '96k',
                    '-movflags', '+faststart',
                    tmp_file
                ]
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600)
                if os.path.isfile(tmp_file) and os.path.getsize(tmp_file) > 10240:
                    os.replace(tmp_file, out_file)
                elif os.path.isfile(tmp_file):
                    os.remove(tmp_file)
            except Exception:
                try:
                    if os.path.isfile(tmp_file):
                        os.remove(tmp_file)
                except OSError:
                    pass

        threading.Thread(target=_run_ffmpeg, daemon=True).start()

    return disk_path


@app.route('/stream/video/<path:filename>')
@login_required
def stream_video(filename):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    has_access, _ = _sync_user_unlock_expiry(conn, user)
    conn.close()
    if not has_access:
        return jsonify({'success': False, 'message': '30h Access Key required'}), 403

    fname, disk_path = _resolve_media_disk_path(filename, 'videos')
    if not fname or not disk_path or not os.path.isfile(disk_path):
        return "Video file not found on server", 404

    req_q = (request.args.get('q') or '720p').strip().lower()
    serve_path = _get_or_create_quality_rendition(disk_path, fname, req_q)

    mime_type, _ = mimetypes.guess_type(serve_path)
    if not mime_type:
        mime_type = 'video/mp4'

    file_size = os.path.getsize(serve_path)
    range_header = request.headers.get('Range')
    if range_header:
        m = re.match(r'bytes=(\d*)-(\d*)', range_header.strip(), re.IGNORECASE)
        if m:
            start_s, end_s = m.group(1), m.group(2)
            try:
                if start_s == '' and end_s != '':
                    suffix_len = int(end_s)
                    start = max(0, file_size - suffix_len)
                    end = file_size - 1
                else:
                    start = int(start_s) if start_s else 0
                    end = int(end_s) if end_s else file_size - 1
            except ValueError:
                start, end = 0, file_size - 1

            if start >= file_size or start < 0:
                bad_resp = make_response('', 416)
                bad_resp.headers['Content-Range'] = f'bytes */{file_size}'
                return bad_resp

            end = min(end, file_size - 1)
            chunk_len = end - start + 1

            def _generate_range(path, offset, length):
                with open(path, 'rb') as vf:
                    vf.seek(offset)
                    remaining = length
                    while remaining > 0:
                        to_read = min(1048576, remaining)
                        data = vf.read(to_read)
                        if not data:
                            break
                        remaining -= len(data)
                        yield data

            partial_resp = make_response(_generate_range(serve_path, start, chunk_len), 206)
            partial_resp.headers['Content-Type'] = mime_type
            partial_resp.headers['Accept-Ranges'] = 'bytes'
            partial_resp.headers['Content-Range'] = f'bytes {start}-{end}/{file_size}'
            partial_resp.headers['Content-Length'] = str(chunk_len)
            partial_resp.headers['X-Video-Quality'] = req_q
            partial_resp.headers['Cache-Control'] = 'public, max-age=86400'
            return partial_resp

    resp = send_file(serve_path, mimetype=mime_type, conditional=True)
    resp.headers['Accept-Ranges'] = 'bytes'
    resp.headers['Content-Length'] = str(file_size)
    resp.headers['X-Video-Quality'] = req_q
    resp.headers['Cache-Control'] = 'public, max-age=86400'
    return resp


@app.route('/')
def home():
    return redirect(url_for('dashboard') if 'user_id' in session else url_for('auth'))


@app.route('/auth', methods=['GET', 'POST'])
def auth():
    if 'user_id' in session:
        session.permanent = True
        return redirect(url_for('dashboard'))
    error = request.args.get('error')
    success = None

    if request.method == 'POST':
        action = request.form.get('action')
        username = request.form.get('username', '').strip().lower()
        password = request.form.get('password', '').strip()
        conn = get_db()

        try:
            if action == 'register':
                full_name = request.form.get('full_name', '').strip()
                if not username or not password or not full_name:
                    error = "Saari details bharna zaroori hai."
                elif conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
                    error = f"Username '@{username}' pehle se registered hai! Dusra username chunein."
                else:
                    conn.execute(
                        "INSERT INTO users (username, full_name, password) VALUES (?, ?, ?)",
                        (username, full_name, generate_password_hash(password))
                    )
                    conn.commit()
                    success = "Account ban gaya! Ab login karein."

            elif action == 'login':
                user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
                if not user or not check_password_hash(user['password'], password):
                    error = "Galat Username ya Password!"
                elif user['is_blocked'] == 1:
                    error = "Aapka account Admin dwara BLOCK hai."
                else:
                    session.permanent = True
                    session['user_id'] = user['id']
                    session['username'] = user['username']
                    session['is_admin'] = user['is_admin']
                    conn.execute(
                        "UPDATE users SET last_seen = ? WHERE id = ?",
                        (datetime.now(timezone.utc).isoformat(), user['id'])
                    )
                    conn.commit()
                    conn.close()
                    return redirect(url_for('admin_panel' if user['is_admin'] else 'dashboard'))
        finally:
            try:
                conn.close()
            except Exception:
                pass

    return render_template('auth.html', error=error, success=success, logo_url=_get_site_logo_url())


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth'))


@app.route('/dashboard')
@login_required
def dashboard():
    shared_lecture_id = 0
    try:
        shared_lecture_id = int(request.args.get('lecture', 0) or 0)
    except (TypeError, ValueError):
        shared_lecture_id = 0

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    has_access, remaining_seconds = _sync_user_unlock_expiry(conn, user)
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    courses = conn.execute("SELECT * FROM courses ORDER BY id DESC").fetchall()
    settings = conn.execute("SELECT screenshot_blocker FROM site_settings WHERE id = 1").fetchone()
    conn.close()
    ss_blocked = bool(settings and settings['screenshot_blocker'] == 1 and user['is_admin'] != 1)
    return render_template(
        'dashboard.html',
        user=user,
        courses=courses,
        ss_blocked=ss_blocked,
        logo_url=_get_site_logo_url(),
        remaining_seconds=remaining_seconds,
        has_full_access=has_access,
        shared_lecture_id=shared_lecture_id
    )


@app.route('/api/heartbeat', methods=['POST'])
@login_required
def heartbeat():
    session.permanent = True
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    if user and user['is_blocked'] == 1:
        session.clear()
        conn.close()
        return jsonify({'status': 'blocked'}), 403
    has_access, remaining_seconds = _sync_user_unlock_expiry(conn, user)
    conn.execute(
        "UPDATE users SET last_seen = ? WHERE id = ?",
        (datetime.now(timezone.utc).isoformat(), session['user_id'])
    )
    settings = conn.execute("SELECT screenshot_blocker FROM site_settings WHERE id = 1").fetchone()
    conn.commit()
    conn.close()
    return jsonify({
        'status': 'online',
        'ss_blocked': bool(settings and settings['screenshot_blocker'] == 1),
        'is_unlocked': has_access,
        'remaining_seconds': remaining_seconds
    })


@app.route('/api/live_stream')
@login_required
def get_live_stream():
    req_course_id = request.args.get('course_id', '').strip()
    target_cid = int(req_course_id) if req_course_id.isdigit() and int(req_course_id) > 0 else None

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    has_access, _ = _sync_user_unlock_expiry(conn, user)
    row = conn.execute(
        "SELECT live_stream_url, live_stream_title, live_stream_banner, live_course_id FROM site_settings WHERE id = 1"
    ).fetchone()
    courses_live_rows = conn.execute(
        "SELECT id, title, banner_path, live_url, live_title, live_banner FROM courses WHERE live_url IS NOT NULL AND TRIM(live_url) != '' ORDER BY id DESC"
    ).fetchall()
    conn.close()

    raw_url = (row['live_stream_url'] if row and 'live_stream_url' in row.keys() else '') or ''
    live_title = ((row['live_stream_title'] if row and 'live_stream_title' in row.keys() else '') or 'LIVE CLASS STREAM').strip()
    live_banner = ((row['live_stream_banner'] if row and 'live_stream_banner' in row.keys() else '') or '').strip()
    global_target_cid = row['live_course_id'] if (row and 'live_course_id' in row.keys() and row['live_course_id']) else None

    all_lives = []
    main_parsed = _parse_live_stream_url(raw_url)
    if main_parsed['is_live']:
        all_lives.append({
            'id': 'main',
            'course_id': global_target_cid,
            'course_title': 'Main Dashboard Live' if not global_target_cid else 'Special Portal Live',
            'live_title': live_title or 'LIVE CLASS STREAM',
            'live_banner': live_banner,
            'raw_url': main_parsed['raw_url'],
            'embed_url': main_parsed['embed_url'] if has_access else '',
            'is_direct_video': main_parsed['is_direct_video'],
            'is_hls': main_parsed['is_hls'],
            'locked': not has_access,
            'is_main': True
        })

    for cr in courses_live_rows:
        cp = _parse_live_stream_url(cr['live_url'])
        if cp['is_live']:
            all_lives.append({
                'id': f"course_{cr['id']}",
                'course_id': cr['id'],
                'course_title': cr['title'],
                'live_title': (cr['live_title'] or '').strip() or f"{cr['title']} — LIVE",
                'live_banner': (cr['live_banner'] or '').strip() or (cr['banner_path'] or ''),
                'raw_url': cp['raw_url'],
                'embed_url': cp['embed_url'] if has_access else '',
                'is_direct_video': cp['is_direct_video'],
                'is_hls': cp['is_hls'],
                'locked': not has_access,
                'is_main': False
            })

    selected_live = None
    if target_cid is not None:
        selected_live = next((x for x in all_lives if x['course_id'] == target_cid and not x['is_main']), None)
        if not selected_live and main_parsed['is_live'] and (global_target_cid == target_cid):
            selected_live = all_lives[0]
    else:
        if main_parsed['is_live']:
            selected_live = all_lives[0]
        elif all_lives:
            selected_live = all_lives[0]

    if selected_live:
        resp = dict(selected_live)
        resp['is_live'] = True
    else:
        resp = {
            'is_live': False,
            'raw_url': '',
            'embed_url': '',
            'is_direct_video': False,
            'is_hls': False,
            'live_title': live_title or 'LIVE CLASS STREAM',
            'live_banner': live_banner,
            'course_id': global_target_cid,
            'locked': not has_access
        }

    resp['main_raw_url'] = raw_url
    resp['main_live_title'] = live_title or 'LIVE CLASS STREAM'
    resp['main_live_banner'] = live_banner
    resp['main_course_id'] = global_target_cid
    resp['all_lives'] = all_lives
    resp['total_live_count'] = len(all_lives)
    return jsonify(resp)


@app.route('/api/admin/set_live_stream', methods=['POST'])
@login_required
@admin_required
def admin_set_live_stream():
    conn = get_db()
    curr = conn.execute(
        "SELECT live_stream_url, live_stream_title, live_stream_banner, live_course_id FROM site_settings WHERE id = 1"
    ).fetchone()
    curr_banner = (curr['live_stream_banner'] if curr and 'live_stream_banner' in curr.keys() else '') or ''

    remove_banner = False
    if request.content_type and 'multipart/form-data' in request.content_type:
        raw_url = (request.form.get('live_stream_url') or '').strip()
        live_title = (request.form.get('live_stream_title') or '').strip() or 'LIVE CLASS STREAM'
        raw_cid = (request.form.get('live_course_id') or '').strip()
        target_cid = int(raw_cid) if raw_cid.isdigit() and int(raw_cid) > 0 else None
        remove_banner = (request.form.get('remove_banner') or '').strip() == '1'
        banner_file = request.files.get('live_banner')

        banner_url = '' if remove_banner else curr_banner
        if remove_banner and curr_banner:
            _remove_upload_file(curr_banner)

        if banner_file and banner_file.filename:
            safe_name = secure_filename(banner_file.filename) or 'live_banner.png'
            filename = f"live_{int(datetime.now(timezone.utc).timestamp())}_{safe_name}"
            banner_file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'banners', filename))
            if curr_banner:
                _remove_upload_file(curr_banner)
            banner_url = f"/static/uploads/banners/{filename}"
    else:
        data = request.get_json(silent=True) or {}
        raw_url = (data.get('live_stream_url') or '').strip()
        live_title = (data.get('live_stream_title') or '').strip() or 'LIVE CLASS STREAM'
        raw_cid = str(data.get('live_course_id') or '').strip()
        target_cid = int(raw_cid) if raw_cid.isdigit() and int(raw_cid) > 0 else None
        remove_banner = bool(data.get('remove_banner'))
        banner_url = '' if remove_banner else curr_banner
        if remove_banner and curr_banner:
            _remove_upload_file(curr_banner)

    target_course_name = ''
    if target_cid:
        c_row = conn.execute("SELECT id, title, live_banner FROM courses WHERE id = ?", (target_cid,)).fetchone()
        if c_row:
            target_course_name = c_row['title']
            c_banner = banner_url or (c_row['live_banner'] or '')
            if remove_banner:
                c_banner = ''
            conn.execute(
                "UPDATE courses SET live_url = ?, live_title = ?, live_banner = ? WHERE id = ?",
                (raw_url, live_title if raw_url else '', c_banner if raw_url else '', target_cid)
            )
            conn.execute(
                "UPDATE site_settings SET live_stream_url = '', live_stream_title = ?, live_stream_banner = '', live_course_id = ? WHERE id = 1",
                (live_title, target_cid)
            )
        else:
            target_cid = None

    if not target_cid:
        conn.execute(
            "UPDATE site_settings SET live_stream_url = ?, live_stream_title = ?, live_stream_banner = ?, live_course_id = NULL WHERE id = 1",
            (raw_url, live_title, banner_url)
        )

    if raw_url:
        scope_label = f" ({target_course_name} Portal)" if target_course_name else " (Main Dashboard Live)"
        conn.execute(
            "INSERT INTO notifications (title, message, course_id) VALUES (?, ?, ?)",
            (f"🔴 LIVE{scope_label}: {live_title}", "Live class abhi chal rahi hai! Dashboard Live Portal par click karke join karein.", target_cid)
        )
    conn.commit()
    conn.close()

    parsed = _parse_live_stream_url(raw_url)
    parsed['live_title'] = live_title
    parsed['live_banner'] = banner_url
    parsed['live_course_id'] = target_cid
    parsed['success'] = True
    if raw_url:
        if target_course_name:
            parsed['message'] = f"Live stream '{live_title}' sirf '{target_course_name}' Portal aur Main Dashboard Live mein LIVE ho gayi hai!"
        else:
            parsed['message'] = f"Main Dashboard Live '{live_title}' LIVE ho gayi hai!"
    else:
        parsed['message'] = "Live stream band kar di gayi hai."
    return jsonify(parsed)


@app.route('/api/admin/stop_course_live/<int:course_id>', methods=['POST'])
@login_required
@admin_required
def admin_stop_course_live(course_id):
    conn = get_db()
    conn.execute("UPDATE courses SET live_url = '', live_title = '', live_banner = '' WHERE id = ?", (course_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Portal ki live class off kar di gayi hai.'})


@app.route('/api/admin/edit_course/<int:course_id>', methods=['POST'])
@login_required
@admin_required
def admin_edit_course(course_id):
    conn = get_db()
    course = conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if not course:
        conn.close()
        return jsonify({'success': False, 'message': 'Course nahi mila!'}), 404

    title = (request.form.get('title') or '').strip() or course['title']
    description = (request.form.get('description') or '').strip() or (course['description'] or '')
    tag = (request.form.get('tag') or '').strip() or (course['tag'] or 'New')
    validity = (request.form.get('validity') or '').strip() or (course['validity'] or '30 Mar 2027')
    banner_file = request.files.get('banner')

    banner_url = course['banner_path']
    if banner_file and banner_file.filename:
        safe_name = secure_filename(banner_file.filename) or 'banner.png'
        filename = f"{int(datetime.now(timezone.utc).timestamp())}_{safe_name}"
        banner_file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'banners', filename))
        _remove_upload_file(course['banner_path'])
        banner_url = f"/static/uploads/banners/{filename}"

    conn.execute(
        "UPDATE courses SET title = ?, description = ?, tag = ?, validity = ?, banner_path = ? WHERE id = ?",
        (title, description, tag, validity, banner_url, course_id)
    )
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': f"Course '{title}' aur banner update ho gaya!"})


@app.route('/api/notifications')
@login_required
def get_notifications():
    conn = get_db()
    rows = conn.execute("""
        SELECT n.*, c.title as course_title, s.name as subject_name, m.title as material_title
        FROM notifications n
        LEFT JOIN courses c ON n.course_id = c.id
        LEFT JOIN subjects s ON n.subject_id = s.id
        LEFT JOIN materials m ON n.material_id = m.id
        ORDER BY n.id DESC LIMIT 25
    """).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/profile/update', methods=['POST'])
@login_required
def update_profile():
    full_name = request.form.get('full_name', '').strip()
    new_password = request.form.get('new_password', '').strip()
    avatar = request.files.get('avatar')

    conn = get_db()
    if full_name:
        conn.execute("UPDATE users SET full_name = ? WHERE id = ?", (full_name, session['user_id']))
    if new_password:
        conn.execute("UPDATE users SET password = ? WHERE id = ?", (generate_password_hash(new_password), session['user_id']))
    if avatar and avatar.filename:
        safe = secure_filename(avatar.filename) or 'avatar.png'
        fname = f"user_{session['user_id']}_{int(datetime.now(timezone.utc).timestamp())}_{safe}"
        avatar.save(os.path.join(app.config['UPLOAD_FOLDER'], 'avatars', fname))
        avatar_url = f"/static/uploads/avatars/{fname}"
        conn.execute("UPDATE users SET avatar_path = ? WHERE id = ?", (avatar_url, session['user_id']))

    user = conn.execute("SELECT full_name, username, avatar_path FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    conn.commit()
    conn.close()
    return jsonify({
        'success': True,
        'message': 'Profile & Photo update ho gayi!',
        'full_name': user['full_name'],
        'avatar_path': user['avatar_path']
    })


@app.route('/api/course/<int:course_id>/subjects')
@login_required
def get_subjects(course_id):
    conn = get_db()
    cur = conn.cursor()
    _repair_orphan_materials_and_chapters(cur)
    conn.commit()
    subjects = cur.execute("""
        SELECT s.*,
               (SELECT COUNT(*) FROM chapters ch WHERE ch.subject_id = s.id) as chapter_count,
               (SELECT COUNT(*) FROM materials m WHERE m.subject_id = s.id) as item_count
        FROM subjects s WHERE s.course_id = ? ORDER BY s.id ASC
    """, (course_id,)).fetchall()
    conn.close()
    return jsonify([dict(s) for s in subjects])


@app.route('/api/course/<int:course_id>/recent_materials')
@login_required
def get_course_recent_materials(course_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    has_access, _ = _sync_user_unlock_expiry(conn, user)
    course = conn.execute("SELECT banner_path FROM courses WHERE id = ?", (course_id,)).fetchone()
    fallback_thumb = course['banner_path'] if course and course['banner_path'] else ''
    rows = conn.execute("""
        SELECT m.*, s.name as subject_name, ch.name as chapter_name
        FROM materials m
        JOIN subjects s ON m.subject_id = s.id
        LEFT JOIN chapters ch ON m.chapter_id = ch.id
        WHERE s.course_id = ?
        ORDER BY m.id DESC LIMIT 25
    """, (course_id,)).fetchall()
    conn.close()
    out = []
    for idx, m in enumerate(rows, 1):
        item = _build_material_payload(m, has_access, index=idx, fallback_thumb=fallback_thumb)
        item['subject_name'] = m['subject_name']
        item['chapter_name'] = m['chapter_name'] or 'Chapter 1'
        out.append(item)
    return jsonify(out)


@app.route('/api/subject/<int:subject_id>/chapters')
@login_required
def get_chapters(subject_id):
    conn = get_db()
    cur = conn.cursor()
    _repair_orphan_materials_and_chapters(cur)
    conn.commit()
    chapters = cur.execute("""
        SELECT ch.*,
               (SELECT COUNT(*) FROM materials m WHERE m.chapter_id = ch.id) as lecture_count
        FROM chapters ch WHERE ch.subject_id = ? ORDER BY ch.id ASC
    """, (subject_id,)).fetchall()
    conn.close()
    return jsonify([dict(ch) for ch in chapters])


def _build_material_payload(m, has_access, my_rxn='', index=None, fallback_thumb='', comment_count=0):
    v_fname, v_disk = _resolve_media_disk_path(m['video_path'], 'videos')
    p_fname, p_disk = _resolve_media_disk_path(m['pdf_path'], 'pdfs')
    t_fname, t_disk = _resolve_media_disk_path(m['thumb_path'] if 'thumb_path' in m.keys() else '', 'thumbnails')

    has_video_file = bool(v_fname and v_disk and os.path.isfile(v_disk) and os.path.getsize(v_disk) > 0)
    has_pdf_file = bool(p_fname and p_disk and os.path.isfile(p_disk) and os.path.getsize(p_disk) > 0)
    has_thumb_file = bool(t_fname and t_disk and os.path.isfile(t_disk) and os.path.getsize(t_disk) > 0)

    video_url = f"/stream/video/{v_fname}" if (has_access and has_video_file) else None
    pdf_url = f"/static/uploads/pdfs/{p_fname}" if (has_access and has_pdf_file) else None
    thumb_url = f"/static/uploads/thumbnails/{t_fname}" if has_thumb_file else (fallback_thumb or '')

    stored_dur = (m['duration'] or '').strip()
    if not stored_dur or stored_dur.lower() in ('ultra uhd', '3h 45m • ultra uhd', '3h 30m • 240p–720p hd'):
        detected_dur = _detect_video_duration_from_disk(v_disk) if has_video_file else ''
        display_dur = detected_dur or ('PDF Notes' if has_pdf_file and not has_video_file else 'Video Lecture')
    else:
        display_dur = stored_dur

    if not has_access:
        status_msg = "Lecture/PDF unlock karne ke liye 30h Access Key dalein."
    elif (m['video_path'] and not has_video_file) or (m['pdf_path'] and not has_pdf_file):
        status_msg = "Uploaded file server par nahi mili (hosting restart se clear ho sakti hai); kripya dobara upload karein."
    elif not has_video_file and not has_pdf_file:
        status_msg = "Lecture published (Video/PDF file attached nahi hai)."
    else:
        status_msg = "Ready"

    payload = {
        'id': m['id'],
        'subject_id': m['subject_id'],
        'chapter_id': m['chapter_id'],
        'title': m['title'],
        'duration': display_dur,
        'views': m['views'] or 0,
        'likes': m['likes'] or 0,
        'dislikes': m['dislikes'] or 0,
        'comment_count': comment_count,
        'my_reaction': my_rxn,
        'liked_by_me': (my_rxn == 'like'),
        'locked': not has_access,
        'has_video': has_video_file,
        'has_pdf': has_pdf_file,
        'video_url': video_url,
        'video_ext': os.path.splitext(v_fname)[1].lower() if v_fname else '',
        'pdf_url': pdf_url,
        'thumb_url': thumb_url,
        'share_path': f"/dashboard?lecture={m['id']}",
        'status_message': status_msg
    }
    if index is not None:
        payload['index'] = index
    return payload


@app.route('/api/material/<int:material_id>')
@login_required
def get_single_material(material_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    has_access, _ = _sync_user_unlock_expiry(conn, user)
    m = conn.execute("""
        SELECT m.*, c.banner_path as course_banner
        FROM materials m
        LEFT JOIN subjects s ON m.subject_id = s.id
        LEFT JOIN courses c ON s.course_id = c.id
        WHERE m.id = ?
    """, (material_id,)).fetchone()
    if not m:
        conn.close()
        return jsonify({'success': False, 'message': 'Lecture nahi mila!'}), 404
    rxn_row = conn.execute(
        "SELECT reaction FROM user_reactions WHERE material_id = ? AND user_id = ?",
        (material_id, session['user_id'])
    ).fetchone()
    cmt_cnt = conn.execute("SELECT COUNT(*) FROM comments WHERE material_id = ?", (material_id,)).fetchone()[0]
    conn.close()
    my_rxn = rxn_row['reaction'] if rxn_row else ''
    item = _build_material_payload(
        m,
        has_access,
        my_rxn=my_rxn,
        fallback_thumb=m['course_banner'] or '',
        comment_count=cmt_cnt
    )
    item['success'] = True
    return jsonify(item)


@app.route('/api/chapter/<int:chapter_id>/materials')
@login_required
def get_chapter_materials(chapter_id):
    conn = get_db()
    cur = conn.cursor()
    materials = _fetch_materials_for_chapter_smart(cur, chapter_id)
    user = cur.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    has_access, _ = _sync_user_unlock_expiry(conn, user)

    ch_meta = cur.execute("""
        SELECT c.banner_path
        FROM chapters ch
        JOIN subjects s ON ch.subject_id = s.id
        JOIN courses c ON s.course_id = c.id
        WHERE ch.id = ?
    """, (chapter_id,)).fetchone()
    fallback_thumb = ch_meta['banner_path'] if ch_meta and ch_meta['banner_path'] else ''

    reactions = {
        row['material_id']: row['reaction']
        for row in cur.execute(
            "SELECT material_id, reaction FROM user_reactions WHERE user_id = ?",
            (session['user_id'],)
        ).fetchall()
    }
    comment_counts = {
        row['material_id']: row['cnt']
        for row in cur.execute(
            "SELECT material_id, COUNT(*) as cnt FROM comments GROUP BY material_id"
        ).fetchall()
    }
    conn.commit()
    conn.close()

    result = [
        _build_material_payload(
            m,
            has_access,
            my_rxn=reactions.get(m['id'], ''),
            index=idx,
            fallback_thumb=fallback_thumb,
            comment_count=comment_counts.get(m['id'], 0)
        )
        for idx, m in enumerate(materials, 1)
    ]
    return jsonify({'is_unlocked': has_access, 'materials': result})


@app.route('/api/material/<int:material_id>/view', methods=['POST'])
@login_required
def increment_view(material_id):
    conn = get_db()
    conn.execute("UPDATE materials SET views = COALESCE(views, 0) + 1 WHERE id = ?", (material_id,))
    row = conn.execute("SELECT views FROM materials WHERE id = ?", (material_id,)).fetchone()
    conn.commit()
    conn.close()
    return jsonify({'views': row['views'] if row else 0})


@app.route('/api/material/<int:material_id>/like', methods=['POST'])
@login_required
def like_material_compat(material_id):
    conn = get_db()
    existing = conn.execute(
        "SELECT id, reaction FROM user_reactions WHERE material_id = ? AND user_id = ?",
        (material_id, session['user_id'])
    ).fetchone()
    if existing and existing['reaction'] == 'like':
        conn.execute("DELETE FROM user_reactions WHERE id = ?", (existing['id'],))
        conn.execute("UPDATE materials SET likes = MAX(0, likes - 1) WHERE id = ?", (material_id,))
        liked = False
    else:
        if existing:
            conn.execute("UPDATE user_reactions SET reaction = 'like' WHERE id = ?", (existing['id'],))
            conn.execute("UPDATE materials SET dislikes = MAX(0, dislikes - 1) WHERE id = ?", (material_id,))
        else:
            conn.execute(
                "INSERT INTO user_reactions (material_id, user_id, reaction) VALUES (?, ?, 'like')",
                (material_id, session['user_id'])
            )
        conn.execute("UPDATE materials SET likes = likes + 1 WHERE id = ?", (material_id,))
        liked = True

    row = conn.execute("SELECT likes, dislikes FROM materials WHERE id = ?", (material_id,)).fetchone()
    conn.commit()
    conn.close()
    return jsonify({
        'likes': row['likes'] if row else 0,
        'dislikes': row['dislikes'] if row else 0,
        'liked': liked,
        'my_reaction': 'like' if liked else ''
    })


@app.route('/api/material/<int:material_id>/comments', methods=['GET', 'POST'])
@login_required
def material_comments(material_id):
    conn = get_db()
    if request.method == 'POST':
        data = request.get_json() or {}
        content = data.get('content', '').strip()
        parent_id = data.get('parent_id')
        if parent_id is not None and parent_id != '':
            try:
                parent_id = int(parent_id)
                parent_exists = conn.execute(
                    "SELECT id FROM comments WHERE id = ? AND material_id = ?",
                    (parent_id, material_id)
                ).fetchone()
                if not parent_exists:
                    parent_id = None
            except (TypeError, ValueError):
                parent_id = None
        else:
            parent_id = None

        if content:
            conn.execute(
                "INSERT INTO comments (material_id, user_id, username, parent_id, content) VALUES (?, ?, ?, ?, ?)",
                (material_id, session['user_id'], session['username'], parent_id, content[:1200])
            )
            conn.commit()

    rows = conn.execute("""
        SELECT c.*, u.avatar_path, u.full_name, u.is_admin,
               (SELECT COUNT(*) FROM comment_likes cl WHERE cl.comment_id = c.id) as like_count,
               EXISTS(SELECT 1 FROM comment_likes cl WHERE cl.comment_id = c.id AND cl.user_id = ?) as liked_by_me
        FROM comments c
        LEFT JOIN users u ON c.user_id = u.id
        WHERE c.material_id = ? ORDER BY c.id ASC
    """, (session['user_id'], material_id)).fetchall()
    conn.close()

    top_comments = []
    replies_map = {}
    for r in rows:
        item = dict(r)
        item['can_delete'] = (r['user_id'] == session['user_id'] or session.get('is_admin') == 1)
        item['like_count'] = int(r['like_count'] or 0)
        item['liked_by_me'] = bool(r['liked_by_me'])
        if r['parent_id'] is None:
            item['replies'] = []
            top_comments.append(item)
            replies_map[r['id']] = item['replies']
        else:
            if r['parent_id'] in replies_map:
                replies_map[r['parent_id']].append(item)
            else:
                item['replies'] = []
                top_comments.append(item)
                replies_map[r['id']] = item['replies']
    return jsonify(top_comments)


@app.route('/api/comment/<int:comment_id>/like', methods=['POST'])
@login_required
def toggle_comment_like(comment_id):
    conn = get_db()
    cmt = conn.execute("SELECT id FROM comments WHERE id = ?", (comment_id,)).fetchone()
    if not cmt:
        conn.close()
        return jsonify({'success': False, 'message': 'Comment nahi mila'}), 404

    existing = conn.execute(
        "SELECT id FROM comment_likes WHERE comment_id = ? AND user_id = ?",
        (comment_id, session['user_id'])
    ).fetchone()
    if existing:
        conn.execute("DELETE FROM comment_likes WHERE id = ?", (existing['id'],))
        liked = False
    else:
        conn.execute(
            "INSERT INTO comment_likes (comment_id, user_id) VALUES (?, ?)",
            (comment_id, session['user_id'])
        )
        liked = True

    like_count = conn.execute(
        "SELECT COUNT(*) FROM comment_likes WHERE comment_id = ?",
        (comment_id,)
    ).fetchone()[0]
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'liked': liked, 'like_count': int(like_count)})


@app.route('/api/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    conn = get_db()
    row = conn.execute("SELECT id, user_id FROM comments WHERE id = ?", (comment_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({'success': False, 'message': 'Comment nahi mila'}), 404
    if row['user_id'] != session['user_id'] and session.get('is_admin') != 1:
        conn.close()
        return jsonify({'success': False, 'message': 'Permission denied'}), 403
    conn.execute("DELETE FROM comment_likes WHERE comment_id IN (SELECT id FROM comments WHERE id = ? OR parent_id = ?)", (comment_id, comment_id))
    conn.execute("DELETE FROM comments WHERE id = ? OR parent_id = ?", (comment_id, comment_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/api/unlock', methods=['POST'])
@login_required
def unlock_content():
    data = request.get_json() or {}
    key_code = _normalize_key_code(data.get('key_code', ''))
    if not key_code:
        return jsonify({'success': False, 'message': 'Kripya Key Code enter karein!'})

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
        if not user_row:
            conn.rollback()
            return jsonify({'success': False, 'message': 'Account nahi mila.'})

        if conn.execute("SELECT COUNT(*) FROM access_keys").fetchone()[0] < 10000:
            seed_access_keys(conn.cursor(), count=10000)

        key_row = conn.execute(
            "SELECT * FROM access_keys WHERE UPPER(TRIM(key_code)) = ?",
            (key_code,)
        ).fetchone()

        if not key_row:
            conn.rollback()
            return jsonify({'success': False, 'message': f"Invalid Key Code: '{key_code}' database mein nahi mila."})

        if int(key_row['is_used'] or 0) == 1:
            used_by_uid = key_row['used_by_user_id'] if 'used_by_user_id' in key_row.keys() else None
            if used_by_uid == session['user_id'] or key_row['used_by'] == session['username']:
                conn.rollback()
                return jsonify({'success': False, 'message': 'Ye key aapke account par pehle hi ek baar register ho chuki hai. Ek key ek hi baar use hoti hai.'})
            conn.rollback()
            return jsonify({'success': False, 'message': 'Ye Key Code pehle hi kisi aur account par use ho chuka hai!'})

        now_ts = time.time()
        expires_at = now_ts + KEY_VALIDITY_SECONDS

        conn.execute(
            """UPDATE access_keys
               SET is_used = 1, used_by = ?, used_by_user_id = ?, used_at = ?, expires_at = ?
               WHERE id = ? AND is_used = 0""",
            (session['username'], session['user_id'], now_ts, expires_at, key_row['id'])
        )
        conn.execute(
            """UPDATE users
               SET is_unlocked = 1, unlock_expires_at = ?, active_key_code = ?
               WHERE id = ?""",
            (expires_at, key_code, session['user_id'])
        )
        conn.commit()
        return jsonify({
            'success': True,
            'remaining_seconds': KEY_VALIDITY_SECONDS,
            'key_code': key_code,
            'message': f"Unlock Successful! Key '{key_code}' aapke account (@{session['username']}) mein save ho gayi hai aur 30 Hours tak active rahegi!"
        })
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        return jsonify({'success': False, 'message': f'Unlock error: {str(e)}'}), 500
    finally:
        conn.close()


@app.route('/api/ad/start', methods=['POST'])
@login_required
def start_ad_for_key():
    ad_id = f"ad_{secrets.token_hex(8)}"
    conn = get_db()
    settings = conn.execute("SELECT min_ad_seconds, daily_limit_per_user FROM revenue_settings WHERE id = 1").fetchone()
    min_sec = int(settings['min_ad_seconds'] if settings else 8)
    daily_lim = int(settings['daily_limit_per_user'] if settings else 3)

    used_today = conn.execute(
        """SELECT COUNT(*) FROM ad_revenue_events
           WHERE user_id = ? AND DATE(created_at) = DATE('now')""",
        (session['user_id'],)
    ).fetchone()[0]

    if used_today >= daily_lim:
        conn.close()
        return jsonify({
            'success': False,
            'message': f"Aaj ki ad-key limit ({daily_lim} keys/day) poori ho chuki hai. Kal dobara try karein."
        }), 429

    conn.execute(
        "INSERT INTO ad_sessions (id, user_id, started_at, completed) VALUES (?, ?, ?, 0)",
        (ad_id, session['user_id'], time.time())
    )
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'ad_id': ad_id, 'min_seconds': min_sec})


@app.route('/api/ad/complete_and_generate_key', methods=['POST'])
@login_required
def complete_ad_and_generate_key():
    data = request.get_json() or {}
    ad_id = str(data.get('ad_id', '')).strip()
    if not ad_id:
        return jsonify({'success': False, 'message': 'Invalid ad session.'}), 400

    conn = get_db()
    ad_row = conn.execute(
        "SELECT * FROM ad_sessions WHERE id = ? AND user_id = ?",
        (ad_id, session['user_id'])
    ).fetchone()
    if not ad_row:
        conn.close()
        return jsonify({'success': False, 'message': 'Ad session nahi mila.'}), 404
    if ad_row['completed'] == 1:
        conn.close()
        return jsonify({'success': False, 'message': 'Ye ad session pehle hi use ho chuka hai.'}), 400

    settings = conn.execute("SELECT per_key_reward, min_ad_seconds FROM revenue_settings WHERE id = 1").fetchone()
    reward_amt = float(settings['per_key_reward'] if settings else 2.50)
    min_sec = int(settings['min_ad_seconds'] if settings else 8)

    elapsed = time.time() - float(ad_row['started_at'])
    if elapsed < max(3, min_sec - 1):
        conn.close()
        return jsonify({
            'success': False,
            'message': f"Ad poora dekhein ({min_sec}s required). Abhi sirf {int(elapsed)}s hua hai."
        }), 400

    new_key = None
    for _ in range(25):
        candidate = f"ELITE-AD-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
        exists = conn.execute("SELECT id FROM access_keys WHERE key_code = ?", (candidate,)).fetchone()
        if not exists:
            new_key = candidate
            break

    if not new_key:
        conn.close()
        return jsonify({'success': False, 'message': 'Key generate nahi ho saki, dobara try karein.'}), 500

    conn.execute("UPDATE ad_sessions SET completed = 1 WHERE id = ?", (ad_id,))
    conn.execute("INSERT INTO access_keys (key_code, is_used, used_by) VALUES (?, 0, NULL)", (new_key,))
    conn.execute(
        "INSERT INTO ad_revenue_events (user_id, key_code, reward_amount) VALUES (?, ?, ?)",
        (session['user_id'], new_key, reward_amt)
    )
    _write_keys_txt_file(conn.cursor())
    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'key_code': new_key,
        'reward_credited': reward_amt,
        'message': f"Ad complete! Aapki nayi Key: {new_key}"
    })


@app.route('/api/admin/revenue_stats')
@login_required
@admin_required
def admin_revenue_stats():
    conn = get_db()
    row = conn.execute("""
        SELECT COUNT(*) as ad_keys_count, COALESCE(SUM(reward_amount), 0) as total_revenue
        FROM ad_revenue_events
    """).fetchone()
    settings = conn.execute("SELECT per_key_reward, min_ad_seconds, daily_limit_per_user FROM revenue_settings WHERE id = 1").fetchone()
    conn.close()
    return jsonify({
        'ad_keys_generated': int(row['ad_keys_count'] or 0),
        'total_revenue': round(float(row['total_revenue'] or 0.0), 2),
        'per_key_reward': float(settings['per_key_reward'] if settings else 2.50),
        'min_ad_seconds': int(settings['min_ad_seconds'] if settings else 8),
        'daily_limit_per_user': int(settings['daily_limit_per_user'] if settings else 3)
    })


@app.route('/admin')
@login_required
@admin_required
def admin_panel():
    conn = get_db()
    cur = conn.cursor()
    _repair_orphan_materials_and_chapters(cur)
    if cur.execute("SELECT COUNT(*) FROM access_keys").fetchone()[0] < 10000:
        seed_access_keys(cur, count=10000)
    elif not os.path.isfile(KEYS_TXT_PATH):
        _write_keys_txt_file(cur)
    conn.commit()

    user = cur.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    courses = cur.execute("SELECT * FROM courses ORDER BY id DESC").fetchall()
    subjects = cur.execute("""
        SELECT subjects.*, courses.title as course_title
        FROM subjects JOIN courses ON subjects.course_id = courses.id
        ORDER BY courses.id DESC, subjects.id ASC
    """).fetchall()
    chapters = cur.execute("""
        SELECT chapters.*, subjects.name as subject_name, courses.title as course_title
        FROM chapters
        JOIN subjects ON chapters.subject_id = subjects.id
        JOIN courses ON subjects.course_id = courses.id
        ORDER BY courses.id DESC, subjects.id ASC, chapters.id ASC
    """).fetchall()
    materials = cur.execute("""
        SELECT m.*, s.name as subject_name, ch.name as chapter_name, c.title as course_title
        FROM materials m
        JOIN subjects s ON m.subject_id = s.id
        LEFT JOIN chapters ch ON m.chapter_id = ch.id
        JOIN courses c ON s.course_id = c.id
        ORDER BY m.id DESC
    """).fetchall()
    keys_stats = cur.execute("SELECT COUNT(*) as total, COALESCE(SUM(is_used), 0) as used FROM access_keys").fetchone()
    sample_keys = cur.execute("SELECT key_code FROM access_keys WHERE is_used = 0 LIMIT 24").fetchall()
    settings = cur.execute("SELECT screenshot_blocker, live_stream_url, live_stream_title, live_stream_banner, live_course_id FROM site_settings WHERE id = 1").fetchone()
    conn.close()
    logo_url = _get_site_logo_url()
    return render_template(
        'admin.html',
        user=user,
        courses=courses,
        subjects=subjects,
        chapters=chapters,
        materials=materials,
        keys_stats=keys_stats,
        sample_keys=sample_keys,
        ss_enabled=bool(settings and settings['screenshot_blocker'] == 1),
        live_stream_url=(settings['live_stream_url'] if settings else '') or '',
        live_stream_title=(settings['live_stream_title'] if settings else 'LIVE CLASS STREAM') or 'LIVE CLASS STREAM',
        live_stream_banner=(settings['live_stream_banner'] if settings else '') or '',
        live_course_id=(settings['live_course_id'] if settings and 'live_course_id' in settings.keys() else None),
        logo_url=logo_url
    )


@app.route('/api/admin/generate_10000_keys', methods=['POST'])
@app.route('/api/admin/generate_3000_keys', methods=['POST'])
@login_required
@admin_required
def api_generate_10000_keys():
    conn = get_db()
    cur = conn.cursor()
    added = seed_access_keys(cur, count=10000)
    total = cur.execute("SELECT COUNT(*) FROM access_keys").fetchone()[0]
    conn.commit()
    conn.close()
    return jsonify({
        'success': True,
        'added': added,
        'total': total,
        'message': f'Total {total} unique single-use keys (30h validity) ready hain ({added} nayi add hui) aur 10000_access_keys.txt update ho gayi!'
    })


@app.route('/api/admin/download_keys_txt')
@login_required
@admin_required
def api_download_keys_txt():
    conn = get_db()
    cur = conn.cursor()
    if cur.execute("SELECT COUNT(*) FROM access_keys").fetchone()[0] < 10000:
        seed_access_keys(cur, count=10000)
        conn.commit()
    else:
        _write_keys_txt_file(cur)
    conn.close()
    return send_file(KEYS_TXT_PATH, as_attachment=True, download_name='10000_access_keys.txt', mimetype='text/plain')


@app.route('/api/admin/notify', methods=['POST'])
@login_required
@admin_required
def send_notification():
    data = request.get_json() or {}
    title = data.get('title', '').strip()
    message = data.get('message', '').strip()
    if not title or not message:
        return jsonify({'success': False, 'message': 'Title aur Message dono likhein!'}), 400
    conn = get_db()
    conn.execute("INSERT INTO notifications (title, message) VALUES (?, ?)", (title, message))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Notification bhej di gayi!'})


@app.route('/api/admin/toggle_ss_blocker', methods=['POST'])
@login_required
@admin_required
def toggle_ss_blocker():
    conn = get_db()
    curr = conn.execute("SELECT screenshot_blocker FROM site_settings WHERE id = 1").fetchone()['screenshot_blocker']
    new_val = 0 if curr == 1 else 1
    conn.execute("UPDATE site_settings SET screenshot_blocker = ? WHERE id = 1", (new_val,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'ss_enabled': bool(new_val)})


@app.route('/api/admin/users')
@login_required
@admin_required
def admin_get_users():
    conn = get_db()
    all_raw = conn.execute("SELECT * FROM users WHERE is_admin = 0").fetchall()
    for raw_u in all_raw:
        _sync_user_unlock_expiry(conn, raw_u)
    users = conn.execute(
        "SELECT id, username, full_name, is_blocked, is_unlocked, unlock_expires_at, active_key_code, last_seen FROM users WHERE is_admin = 0 ORDER BY last_seen DESC"
    ).fetchall()
    conn.close()
    now = datetime.now(timezone.utc)
    now_ts = time.time()
    user_list = []
    for u in users:
        try:
            dt_last = datetime.fromisoformat(u['last_seen'])
            if dt_last.tzinfo is None:
                dt_last = dt_last.replace(tzinfo=timezone.utc)
            is_online = (now - dt_last).total_seconds() < 35
        except Exception:
            is_online = False
        exp = u['unlock_expires_at'] if 'unlock_expires_at' in u.keys() else None
        rem_sec = max(0, int(float(exp) - now_ts)) if (u['is_unlocked'] == 1 and exp) else 0
        user_list.append({
            'id': u['id'],
            'username': u['username'],
            'full_name': u['full_name'],
            'is_blocked': u['is_blocked'],
            'is_unlocked': u['is_unlocked'] == 1 and rem_sec > 0,
            'remaining_seconds': rem_sec,
            'active_key_code': u['active_key_code'] or '',
            'is_online': is_online
        })
    return jsonify(user_list)


@app.route('/api/admin/toggle_block/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def toggle_block(user_id):
    conn = get_db()
    user = conn.execute("SELECT is_blocked FROM users WHERE id = ?", (user_id,)).fetchone()
    if user:
        conn.execute("UPDATE users SET is_blocked = ? WHERE id = ?", (0 if user['is_blocked'] else 1, user_id))
        conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/admin/add_course', methods=['POST'])
@login_required
@admin_required
def add_course():
    try:
        title = request.form.get('title', '').strip()
        category = _normalize_category(request.form.get('category', ''), title=title)
        cat_label = CATEGORY_LABELS.get(category, 'Class 10')
        description = request.form.get('description', '').strip() or f'{cat_label} Batch • Complete Syllabus'
        tag = request.form.get('tag', '').strip() or 'New'
        validity = request.form.get('validity', '').strip() or '30 Mar 2027'
        banner = request.files.get('banner')

        if not title or not banner or not banner.filename:
            return jsonify({'success': False, 'message': 'Course Title aur Banner Image dono zaroori hain!'}), 400

        safe_name = secure_filename(banner.filename) or 'banner.png'
        filename = f"{int(datetime.now(timezone.utc).timestamp())}_{safe_name}"
        banner.save(os.path.join(app.config['UPLOAD_FOLDER'], 'banners', filename))
        banner_url = f"/static/uploads/banners/{filename}"

        conn = get_db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO courses (title, category, description, tag, validity, banner_path) VALUES (?, ?, ?, ?, ?, ?)",
            (title, category, description, tag, validity, banner_url)
        )
        course_id = c.lastrowid

        syllabus_map = SYLLABUS_BY_CATEGORY.get(category, SYLLABUS_BY_CATEGORY['class_10'])
        for subj_name, chapter_list in syllabus_map.items():
            c.execute("INSERT INTO subjects (course_id, name) VALUES (?, ?)", (course_id, subj_name))
            subject_id = c.lastrowid
            for ch_name in chapter_list:
                c.execute("INSERT INTO chapters (subject_id, name) VALUES (?, ?)", (subject_id, ch_name))

        c.execute(
            "INSERT INTO notifications (title, message, course_id) VALUES (?, ?, ?)",
            ("New Batch Live!", f"'{title}' ({cat_label}) mein sabhi Subjects aur Chapters automatic add ho gaye hain.", course_id)
        )
        conn.commit()
        conn.close()

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': True, 'message': f"Course '{title}' ({cat_label}) ka syllabus, Subjects aur Chapters ban gaye!"})
        return redirect(url_for('admin_panel'))
    except Exception as e:
        return jsonify({'success': False, 'message': f"Course add error: {str(e)}"}), 500


@app.route('/api/admin/delete_course/<int:course_id>', methods=['POST'])
@login_required
@admin_required
def delete_course(course_id):
    conn = get_db()
    course = conn.execute("SELECT banner_path, title FROM courses WHERE id = ?", (course_id,)).fetchone()
    if not course:
        conn.close()
        return jsonify({'success': False, 'message': 'Course nahi mila!'}), 404

    mats = conn.execute("""
        SELECT m.id, m.video_path, m.pdf_path, m.thumb_path
        FROM materials m
        JOIN subjects s ON m.subject_id = s.id
        WHERE s.course_id = ?
    """, (course_id,)).fetchall()
    for m in mats:
        conn.execute("DELETE FROM comment_likes WHERE comment_id IN (SELECT id FROM comments WHERE material_id = ?)", (m['id'],))
        conn.execute("DELETE FROM comments WHERE material_id = ?", (m['id'],))
        conn.execute("DELETE FROM user_reactions WHERE material_id = ?", (m['id'],))
        for col, folder in [('video_path', 'videos'), ('pdf_path', 'pdfs'), ('thumb_path', 'thumbnails')]:
            val = m[col] if col in m.keys() else ''
            if val:
                _, fp = _resolve_media_disk_path(val, folder)
                if fp and os.path.isfile(fp):
                    try:
                        os.remove(fp)
                    except OSError:
                        pass

    _remove_upload_file(course['banner_path'])
    conn.execute("DELETE FROM notifications WHERE course_id = ?", (course_id,))
    conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': f"Course '{course['title']}' aur uska banner delete ho gaya!"})


@app.route('/admin/add_subject', methods=['POST'])
@login_required
@admin_required
def add_subject():
    course_id = request.form.get('course_id')
    name = request.form.get('name', '').strip()
    if course_id and name:
        conn = get_db()
        c = conn.cursor()
        c.execute("INSERT INTO subjects (course_id, name) VALUES (?, ?)", (course_id, name))
        subj_id = c.lastrowid
        c.execute("INSERT INTO chapters (subject_id, name) VALUES (?, ?)", (subj_id, 'Chapter 1: Introduction & Notes'))
        conn.commit()
        conn.close()
    return redirect(url_for('admin_panel'))


@app.route('/admin/add_chapter', methods=['POST'])
@login_required
@admin_required
def add_chapter():
    subject_id = request.form.get('subject_id')
    name = request.form.get('name', '').strip()
    if subject_id and name:
        conn = get_db()
        conn.execute("INSERT INTO chapters (subject_id, name) VALUES (?, ?)", (subject_id, name))
        conn.commit()
        conn.close()
    return redirect(url_for('admin_panel'))


@app.route('/api/admin/upload_status/<upload_id>')
@login_required
@admin_required
def upload_chunk_status(upload_id):
    clean_id = secure_filename(upload_id)
    session_dir = os.path.join(CHUNK_FOLDER, clean_id)
    if not clean_id or not os.path.isdir(session_dir):
        return jsonify({'success': True, 'uploaded_chunks': []})
    uploaded = []
    for entry in os.listdir(session_dir):
        if entry.startswith('part_') and not entry.endswith('.tmp'):
            try:
                idx = int(entry.split('_', 1)[1])
                fp = os.path.join(session_dir, entry)
                if os.path.isfile(fp) and os.path.getsize(fp) > 0:
                    uploaded.append(idx)
            except ValueError:
                pass
    return jsonify({'success': True, 'uploaded_chunks': sorted(uploaded)})


@app.route('/api/admin/upload_chunk', methods=['POST'])
@login_required
@admin_required
def upload_chunk():
    try:
        upload_id = secure_filename(request.form.get('upload_id', ''))
        chunk_index = int(request.form.get('chunk_index', -1))
        total_chunks = int(request.form.get('total_chunks', 0))
        chunk_file = request.files.get('chunk')

        if not upload_id or not chunk_file or total_chunks < 1 or chunk_index < 0 or chunk_index >= total_chunks:
            return jsonify({'success': False, 'message': 'Invalid chunk metadata'}), 400

        session_dir = os.path.join(CHUNK_FOLDER, upload_id)
        os.makedirs(session_dir, exist_ok=True)
        final_chunk_path = os.path.join(session_dir, f"part_{chunk_index:06d}")
        tmp_chunk_path = final_chunk_path + ".tmp"

        with open(tmp_chunk_path, 'wb') as out_f:
            shutil.copyfileobj(chunk_file.stream, out_f, length=2 * 1024 * 1024)
        os.replace(tmp_chunk_path, final_chunk_path)

        return jsonify({
            'success': True,
            'chunk_index': chunk_index,
            'total_chunks': total_chunks
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'Chunk upload error: {str(e)}'}), 500


@app.route('/api/admin/assemble_status/<upload_id>')
@login_required
@admin_required
def assemble_status(upload_id):
    clean_id = secure_filename(upload_id)
    with ASSEMBLE_LOCK:
        job = ASSEMBLE_JOBS.get(clean_id)
    if not job:
        return jsonify({'success': False, 'status': 'not_found', 'message': 'Assembly job nahi mila'}), 404
    return jsonify(job)


def _background_assemble_and_save(job_params):
    upload_id = job_params['upload_id']
    total_chunks = job_params['total_chunks']
    session_dir = job_params['session_dir']
    final_video_path = job_params['final_video_path']
    video_filename = job_params['video_filename']
    pdf_filename = job_params['pdf_filename']
    thumb_filename = job_params['thumb_filename']
    subject_id = job_params['subject_id']
    chapter_id = job_params['chapter_id']
    chapter_name = job_params['chapter_name']
    title = job_params['title']
    raw_duration = job_params['raw_duration']

    try:
        with open(final_video_path, 'wb') as final_f:
            for idx in range(total_chunks):
                part_file = os.path.join(session_dir, f"part_{idx:06d}")
                if not os.path.exists(part_file):
                    raise RuntimeError(f'Chunk {idx + 1}/{total_chunks} missing')
                with open(part_file, 'rb') as pf:
                    shutil.copyfileobj(pf, final_f, length=8 * 1024 * 1024)
                try:
                    os.remove(part_file)
                except OSError:
                    pass
                with ASSEMBLE_LOCK:
                    if upload_id in ASSEMBLE_JOBS:
                        ASSEMBLE_JOBS[upload_id]['progress'] = int(((idx + 1) / total_chunks) * 100)

        try:
            shutil.rmtree(session_dir, ignore_errors=True)
        except Exception:
            pass

        if not os.path.isfile(final_video_path) or os.path.getsize(final_video_path) == 0:
            raise RuntimeError('Assembled video file empty (0 bytes)')

        detected_dur = _detect_video_duration_from_disk(final_video_path)
        if raw_duration and raw_duration.lower() not in ('3h 45m • 240p–720p hd', '3h 30m • 240p–720p hd', 'ultra uhd', 'detecting duration...'):
            duration = raw_duration
        elif detected_dur:
            duration = detected_dur
        else:
            duration = 'Video Lecture'

        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO materials (subject_id, chapter_id, title, video_path, pdf_path, thumb_path, duration) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (subject_id, chapter_id, title, video_filename, pdf_filename, thumb_filename, duration)
        )
        material_id = cur.lastrowid

        subj = cur.execute("SELECT id, course_id, name FROM subjects WHERE id = ?", (subject_id,)).fetchone()
        subj_name = subj['name'] if subj else 'Subject'
        course_id = subj['course_id'] if subj else None

        cur.execute(
            "INSERT INTO notifications (title, message, course_id, subject_id, chapter_id, material_id) VALUES (?, ?, ?, ?, ?, ?)",
            ("New Lecture Live!", f"{subj_name} ({chapter_name}): '{title}' ab upload ho chuka hai.", course_id, subject_id, chapter_id, material_id)
        )
        conn.commit()
        conn.close()

        with ASSEMBLE_LOCK:
            ASSEMBLE_JOBS[upload_id] = {
                'success': True,
                'status': 'done',
                'progress': 100,
                'message': f"Lecture '{title}' ({duration}) chapter '{chapter_name}' mein upload ho gaya!",
                'material_id': material_id,
                'duration': duration
            }
    except Exception as err:
        if os.path.isfile(final_video_path):
            try:
                os.remove(final_video_path)
            except OSError:
                pass
        with ASSEMBLE_LOCK:
            ASSEMBLE_JOBS[upload_id] = {
                'success': False,
                'status': 'error',
                'message': f'Video assemble error: {str(err)}'
            }


@app.route('/admin/upload_material', methods=['POST'])
@login_required
@admin_required
def upload_material():
    try:
        chapter_id_raw = request.form.get('chapter_id', '').strip()
        subject_id_raw = request.form.get('subject_id', '').strip()
        course_id_raw = request.form.get('course_id', '').strip()
        title = request.form.get('title', '').strip()
        raw_duration = request.form.get('duration', '').strip()
        upload_id = secure_filename(request.form.get('upload_id', ''))
        orig_video_name = _safe_video_filename(request.form.get('video_filename', ''))
        total_chunks = int(request.form.get('total_chunks', 0) or 0)

        video = request.files.get('video')
        pdf = request.files.get('pdf')
        thumb = request.files.get('thumbnail')

        if not title:
            return jsonify({'success': False, 'message': 'Lecture Title likhna zaroori hai!'}), 400

        conn = get_db()
        cur = conn.cursor()
        _repair_orphan_materials_and_chapters(cur)

        ch_row = None
        if chapter_id_raw:
            ch_row = cur.execute("SELECT id, subject_id, name FROM chapters WHERE id = ?", (chapter_id_raw,)).fetchone()
        if not ch_row and subject_id_raw:
            ch_row = cur.execute(
                "SELECT id, subject_id, name FROM chapters WHERE subject_id = ? ORDER BY id ASC LIMIT 1",
                (subject_id_raw,)
            ).fetchone()
            if not ch_row:
                subj_check = cur.execute("SELECT id, name FROM subjects WHERE id = ?", (subject_id_raw,)).fetchone()
                if subj_check:
                    cur.execute(
                        "INSERT INTO chapters (subject_id, name) VALUES (?, ?)",
                        (subj_check['id'], 'Chapter 1: All Lectures & Notes')
                    )
                    new_ch_id = cur.lastrowid
                    ch_row = cur.execute("SELECT id, subject_id, name FROM chapters WHERE id = ?", (new_ch_id,)).fetchone()

        if not ch_row and course_id_raw:
            first_subj = cur.execute(
                "SELECT id FROM subjects WHERE course_id = ? ORDER BY id ASC LIMIT 1",
                (course_id_raw,)
            ).fetchone()
            if first_subj:
                ch_row = cur.execute(
                    "SELECT id, subject_id, name FROM chapters WHERE subject_id = ? ORDER BY id ASC LIMIT 1",
                    (first_subj['id'],)
                ).fetchone()

        if not ch_row:
            conn.close()
            return jsonify({'success': False, 'message': 'Kripya Course, Subject aur Chapter chunein!'}), 400

        chapter_id = int(ch_row['id'])
        subject_id = int(ch_row['subject_id'])
        chapter_name = ch_row['name']
        video_filename = None
        pdf_filename = None
        thumb_filename = ''
        final_video_path = ''
        ts = int(datetime.now(timezone.utc).timestamp())

        if pdf and pdf.filename:
            p_safe = secure_filename(pdf.filename) or 'notes.pdf'
            pdf_filename = f"{ts}_{p_safe}"
            pdf.save(os.path.join(app.config['UPLOAD_FOLDER'], 'pdfs', pdf_filename))

        if thumb and thumb.filename:
            t_safe = secure_filename(thumb.filename) or 'thumb.jpg'
            thumb_filename = f"{ts}_{t_safe}"
            thumb.save(os.path.join(app.config['UPLOAD_FOLDER'], 'thumbnails', thumb_filename))

        if upload_id and total_chunks > 0:
            session_dir = os.path.join(CHUNK_FOLDER, upload_id)
            if not os.path.isdir(session_dir):
                conn.close()
                return jsonify({'success': False, 'message': 'Upload chunks nahi mile, dobara upload karein.'}), 400

            video_filename = f"{ts}_{orig_video_name}"
            final_video_path = os.path.join(app.config['UPLOAD_FOLDER'], 'videos', video_filename)
            conn.close()

            with ASSEMBLE_LOCK:
                ASSEMBLE_JOBS[upload_id] = {
                    'success': True,
                    'status': 'assembling',
                    'progress': 0,
                    'message': 'Server par full video file merge ho rahi hai...'
                }

            job_params = {
                'upload_id': upload_id,
                'total_chunks': total_chunks,
                'session_dir': session_dir,
                'final_video_path': final_video_path,
                'video_filename': video_filename,
                'pdf_filename': pdf_filename,
                'thumb_filename': thumb_filename,
                'subject_id': subject_id,
                'chapter_id': chapter_id,
                'chapter_name': chapter_name,
                'title': title,
                'raw_duration': raw_duration,
            }
            threading.Thread(target=_background_assemble_and_save, args=(job_params,), daemon=True).start()
            return jsonify({
                'success': True,
                'assembling': True,
                'upload_id': upload_id,
                'message': 'Chunks uploaded! Video file merge ho rahi hai...'
            })

        if video and video.filename:
            v_safe = _safe_video_filename(video.filename)
            video_filename = f"{ts}_{v_safe}"
            final_video_path = os.path.join(app.config['UPLOAD_FOLDER'], 'videos', video_filename)
            with open(final_video_path, 'wb') as out_f:
                shutil.copyfileobj(video.stream, out_f, length=4 * 1024 * 1024)
            if not os.path.isfile(final_video_path) or os.path.getsize(final_video_path) == 0:
                conn.close()
                return jsonify({'success': False, 'message': 'Uploaded video file empty (0 bytes) aayi, dobara try karein.'}), 400

        detected_dur = _detect_video_duration_from_disk(final_video_path) if final_video_path else ''
        if raw_duration and raw_duration.lower() not in ('3h 45m • 240p–720p hd', '3h 30m • 240p–720p hd', 'ultra uhd', 'detecting duration...'):
            duration = raw_duration
        elif detected_dur:
            duration = detected_dur
        elif pdf_filename and not video_filename:
            duration = 'PDF Notes'
        else:
            duration = 'Video Lecture'

        cur.execute(
            "INSERT INTO materials (subject_id, chapter_id, title, video_path, pdf_path, thumb_path, duration) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (subject_id, chapter_id, title, video_filename, pdf_filename, thumb_filename, duration)
        )
        material_id = cur.lastrowid

        subj = cur.execute("SELECT id, course_id, name FROM subjects WHERE id = ?", (subject_id,)).fetchone()
        subj_name = subj['name'] if subj else 'Subject'
        course_id = subj['course_id'] if subj else None

        cur.execute(
            "INSERT INTO notifications (title, message, course_id, subject_id, chapter_id, material_id) VALUES (?, ?, ?, ?, ?, ?)",
            ("New Lecture Live!", f"{subj_name} ({chapter_name}): '{title}' ab upload ho chuka hai.", course_id, subject_id, chapter_id, material_id)
        )
        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': f"Lecture '{title}' ({duration}) chapter '{chapter_name}' mein upload ho gaya!",
            'material_id': material_id,
            'course_id': course_id,
            'subject_id': subject_id,
            'chapter_id': chapter_id,
            'chapter_name': chapter_name,
            'duration': duration
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'Upload failed: {str(e)}'}), 500


@app.route('/api/admin/delete_material/<int:material_id>', methods=['POST'])
@login_required
@admin_required
def delete_material(material_id):
    conn = get_db()
    row = conn.execute("SELECT video_path, pdf_path, thumb_path FROM materials WHERE id = ?", (material_id,)).fetchone()
    if row:
        for col, folder in [('video_path', 'videos'), ('pdf_path', 'pdfs'), ('thumb_path', 'thumbnails')]:
            val = row[col] if col in row.keys() else ''
            if val:
                _, fp = _resolve_media_disk_path(val, folder)
                if fp and os.path.exists(fp):
                    try:
                        os.remove(fp)
                    except OSError:
                        pass
        conn.execute("DELETE FROM comment_likes WHERE comment_id IN (SELECT id FROM comments WHERE material_id = ?)", (material_id,))
        conn.execute("DELETE FROM comments WHERE material_id = ?", (material_id,))
        conn.execute("DELETE FROM user_reactions WHERE material_id = ?", (material_id,))
        conn.execute("DELETE FROM materials WHERE id = ?", (material_id,))
        conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/api/admin/upload_logo', methods=['POST'])
@login_required
@admin_required
def api_admin_upload_logo():
    try:
        logo_file = request.files.get('logo')
        if not logo_file or not logo_file.filename:
            return jsonify({'success': False, 'message': 'Logo image file chunein!'}), 400
        safe_name = secure_filename(logo_file.filename) or 'logo.png'
        ts = int(datetime.now(timezone.utc).timestamp())
        fname = f"logo_{ts}_{safe_name}"
        out_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'avatars')
        os.makedirs(out_dir, exist_ok=True)
        full_path = os.path.join(out_dir, fname)
        logo_file.save(full_path)
        shutil.copy2(full_path, os.path.join(BASE_DIR, 'static', 'images', 'elite_logo.jpg'))
        logo_url = f"/static/uploads/avatars/{fname}"
        conn = get_db()
        conn.execute("UPDATE site_settings SET logo_path = ? WHERE id = 1", (logo_url,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'logo_url': logo_url, 'message': 'Site logo update ho gaya!'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Logo upload error: {str(e)}'}), 500


def _add_cors_headers(resp):
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    resp.headers['Access-Control-Allow-Headers'] = 'Content-Type, X-Admin-Secret'
    return resp


@app.route('/api/public/generate_key', methods=['POST', 'OPTIONS'])
def api_public_generate_key():
    if request.method == 'OPTIONS':
        return _add_cors_headers(make_response('', 204))

    data = request.get_json(silent=True) or {}
    label = str(data.get('label', '') or '').strip()[:80]
    prefix = str(data.get('prefix', 'ELITE') or 'ELITE').strip().upper()
    clean_prefix = ''.join(ch for ch in prefix if ch.isalnum())[:8] or 'ELITE'

    conn = get_db()
    cur = conn.cursor()
    generated_code = None
    for _ in range(40):
        cand = f"{clean_prefix}-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}-{secrets.token_hex(1).upper()}"
        exists = cur.execute("SELECT id FROM access_keys WHERE key_code = ?", (cand,)).fetchone()
        if not exists:
            cur.execute(
                "INSERT INTO access_keys (key_code, is_used, used_by) VALUES (?, 0, NULL)",
                (cand,)
            )
            generated_code = cand
            break

    _write_keys_txt_file(cur)
    conn.commit()
    conn.close()

    if not generated_code:
        return _add_cors_headers(jsonify({'success': False, 'message': 'Unique key generate nahi ho saki, dobara try karein.'})), 500

    return _add_cors_headers(jsonify({
        'success': True,
        'key_code': generated_code,
        'validity_hours': 30,
        'label': label,
        'message': f"Nayi 30-Hour Access Key ready hai: {generated_code}"
    }))


@app.route('/api/public/check_key', methods=['GET', 'OPTIONS'])
def api_public_check_key():
    if request.method == 'OPTIONS':
        return _add_cors_headers(make_response('', 204))

    code = _normalize_key_code(request.args.get('key_code', ''))
    if not code:
        return _add_cors_headers(jsonify({'success': False, 'message': 'Key code enter karein.'})), 400

    conn = get_db()
    row = conn.execute("SELECT * FROM access_keys WHERE UPPER(TRIM(key_code)) = ?", (code,)).fetchone()
    conn.close()

    if not row:
        return _add_cors_headers(jsonify({'success': True, 'exists': False, 'status': 'invalid', 'message': 'Ye key database mein nahi mili.'}))

    if row['is_used'] == 1:
        exp = row['expires_at'] if 'expires_at' in row.keys() else None
        now_ts = time.time()
        if exp and now_ts >= float(exp):
            msg = f"Key @{row['used_by'] or 'student'} ne use ki thi aur 30 hours ke baad expire ho chuki hai."
            return _add_cors_headers(jsonify({'success': True, 'exists': True, 'status': 'expired', 'used_by': row['used_by'], 'message': msg}))
        rem_sec = int(float(exp) - now_ts) if exp else 0
        rem_hrs = max(0, rem_sec // 3600)
        msg = f"Key @{row['used_by'] or 'student'} par active/used hai" + (f" (~{rem_hrs}h baki)." if rem_sec > 0 else ".")
        return _add_cors_headers(jsonify({'success': True, 'exists': True, 'status': 'used', 'used_by': row['used_by'], 'remaining_seconds': rem_sec, 'message': msg}))

    return _add_cors_headers(jsonify({
        'success': True,
        'exists': True,
        'status': 'unused',
        'validity_hours': 30,
        'message': 'Key valid aur unused hai! Portal mein register karte hi 30 hours chalegi.'
    }))


if __name__ == '__main__':
    app.run(debug=True, threaded=True, host='0.0.0.0', port=5000)