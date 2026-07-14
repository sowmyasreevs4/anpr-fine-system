"""
Automatic Number Plate Recognition (ANPR) for Vehicle Fine Management
-----------------------------------------------------------------------
Final Year Project | Easwari Engineering College

A Flask web app that detects vehicle number plates from a live video feed
using OpenCV + Tesseract OCR, matches them against a registered vehicle
database, and automatically emails a fine notice to the owner.

NOTE: This is a prototype/proof-of-concept. Credentials and configuration
are loaded from environment variables — see README.md for setup.
"""

from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import os
import cv2
import imutils
import pytesseract
import csv
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

# ---------------------------------------------------------------------------
# Configuration (loaded from environment variables — never hardcode secrets!)
# ---------------------------------------------------------------------------
# On Windows, set the path to your local Tesseract install.
# On Mac/Linux, this is usually not needed if tesseract is on your PATH.
TESSERACT_CMD = os.environ.get("TESSERACT_CMD")
if TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-only-change-me")

DATABASE = os.environ.get("DATABASE_PATH", "anpr.db")

SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", 587))
SMTP_SENDER_EMAIL = os.environ.get("SMTP_SENDER_EMAIL")
SMTP_SENDER_PASSWORD = os.environ.get("SMTP_SENDER_PASSWORD")
SMTP_SENDER_NAME = os.environ.get("SMTP_SENDER_NAME", "Control Room")

FINE_AMOUNT = int(os.environ.get("FINE_AMOUNT", 5000))

HAAR_CASCADE_PATH = os.environ.get(
    "HAAR_CASCADE_PATH", "haarcascade_frontalface_default.xml"
)


# ---------------------------------------------------------------------------
# Database setup
# ---------------------------------------------------------------------------
def create_tables():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS register (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            mail TEXT,
            password TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vehicle_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            number_plate TEXT,
            owner_name TEXT,
            email TEXT,
            license_id TEXT,
            phone TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            number_plate TEXT,
            email TEXT,
            owner_name TEXT,
            fine_amount TEXT,
            issued_at TEXT
        )
    """)

    conn.commit()
    conn.close()


create_tables()


# ---------------------------------------------------------------------------
# Auth & core routes
# ---------------------------------------------------------------------------
@app.route('/')
@app.route('/index')
def index():
    return render_template('index.html')


@app.route('/register', methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form['name']
        mail = request.form['mail']
        password = request.form['password']

        con = sqlite3.connect(DATABASE)
        cur = con.cursor()
        cur.execute("SELECT mail FROM register WHERE mail=?", (mail,))
        already_registered = cur.fetchall()

        if already_registered:
            flash("This email is already registered.")
            return redirect(url_for('register'))

        cur.execute(
            "INSERT INTO register (name, mail, password) VALUES (?, ?, ?)",
            (name, mail, password)
        )
        con.commit()
        con.close()
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=["GET", "POST"])
def login():
    if request.method == "POST":
        mail = request.form['mail']
        password = request.form['password']

        con = sqlite3.connect(DATABASE)
        cur = con.cursor()
        cur.execute(
            "SELECT * FROM register WHERE mail=? AND password=?",
            (mail, password)
        )
        data = cur.fetchone()
        con.close()

        if data is None:
            flash("Invalid credentials.")
            return redirect(url_for('login'))

        session['user'] = mail
        return redirect(url_for('data'))

    return render_template('login.html')


@app.route('/data', methods=["GET", "POST"])
def data():
    return render_template('data.html')


# ---------------------------------------------------------------------------
# Vehicle registration
# ---------------------------------------------------------------------------
@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST':
        number_plate = request.form['number_plate']
        owner_name = request.form['owner_name']
        email = request.form['email']
        license_id = request.form['license_id']
        phone = request.form['phone']

        con = sqlite3.connect(DATABASE)
        cur = con.cursor()
        cur.execute(
            """INSERT INTO vehicle_info
               (number_plate, owner_name, email, license_id, phone)
               VALUES (?, ?, ?, ?, ?)""",
            (number_plate, owner_name, email, license_id, phone)
        )
        con.commit()

        # Export current table to CSV for easy inspection/backup
        cur.execute("SELECT * FROM vehicle_info")
        rows = cur.fetchall()
        with open('vehicle_info_export.csv', 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow([col[0] for col in cur.description])
            writer.writerows(rows)

        con.close()
        return render_template('data.html', msg='Vehicle registered successfully.')

    return render_template('data.html')


# ---------------------------------------------------------------------------
# Fine generation + email notification
# ---------------------------------------------------------------------------
def send_fine_email(receiver_name, receiver_email, number_plate, owner_name, phone):
    """Send a fine notification email. Requires SMTP env vars to be set."""
    if not SMTP_SENDER_EMAIL or not SMTP_SENDER_PASSWORD:
        print("SMTP credentials not configured — skipping email send.")
        return False

    msg = MIMEMultipart()
    text = (
        f"Dear {receiver_name},\n\n"
        f"We have detected a vehicle with the following details:\n\n"
        f"Number Plate: {number_plate}\n"
        f"Owner Name: {owner_name}\n"
        f"Phone: {phone}\n\n"
        f"A fine of Rs. {FINE_AMOUNT} is applicable. Please arrange payment "
        f"at your earliest convenience.\n\nSincerely,\n{SMTP_SENDER_NAME}"
    )
    msg.attach(MIMEText(text, 'plain'))
    msg['To'] = formataddr((receiver_name, receiver_email))
    msg['From'] = formataddr((SMTP_SENDER_NAME, SMTP_SENDER_EMAIL))
    msg['Subject'] = 'Traffic Fine Notice'

    try:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
        server.ehlo()
        server.starttls()
        server.login(SMTP_SENDER_EMAIL, SMTP_SENDER_PASSWORD)
        server.sendmail(SMTP_SENDER_EMAIL, [receiver_email], msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False


def issue_fine(number_plate):
    """Look up the vehicle, email the owner, and log the fine."""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT number_plate, email, owner_name, phone FROM vehicle_info WHERE number_plate = ?",
        (number_plate,)
    )
    row = cursor.fetchone()

    if row is None:
        conn.close()
        return None

    plate, email, owner_name, phone = row
    send_fine_email(owner_name, email, plate, owner_name, phone)

    cursor.execute(
        "INSERT INTO fines (number_plate, email, owner_name, fine_amount, issued_at) VALUES (?, ?, ?, ?, ?)",
        (plate, email, owner_name, FINE_AMOUNT, datetime.now().isoformat())
    )
    conn.commit()

    cursor.execute("SELECT * FROM fines")
    fines_data = cursor.fetchall()
    with open('fines_export.csv', 'w', newline='') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow([col[0] for col in cursor.description])
        writer.writerows(fines_data)

    conn.close()
    return row


# ---------------------------------------------------------------------------
# Plate detection (OpenCV + Tesseract)
# ---------------------------------------------------------------------------
detected_plates = set()


def process_frame():
    """
    Capture from webcam, detect plate-shaped contours, run OCR, and match
    against the registered vehicle database. Returns True if a registered
    plate was detected and a fine was issued.
    """
    global detected_plates

    os.makedirs("captured_images", exist_ok=True)
    cap = cv2.VideoCapture(0)

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame = imutils.resize(frame, width=500)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            thresh = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY_INV, 11, 2
            )
            contours, _ = cv2.findContours(
                thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )

            for contour in contours:
                if cv2.contourArea(contour) <= 1000:
                    continue

                approx = cv2.approxPolyDP(
                    contour, 0.02 * cv2.arcLength(contour, True), True
                )
                if len(approx) != 4:
                    continue

                x, y, w, h = cv2.boundingRect(approx)
                aspect_ratio = w / float(h)

                # Filter contours by aspect ratio to approximate
                # Indian car (2.5–5.5) or bike (1.0–3.0) plates
                if not (2.5 <= aspect_ratio <= 5.5 or 1.0 <= aspect_ratio <= 3.0):
                    continue

                plate_roi = frame[y:y + h, x:x + w]
                config = '-l eng --oem 1 --psm 6'
                text = pytesseract.image_to_string(plate_roi, config=config).strip()

                if not text or text in detected_plates:
                    continue

                detected_plates.add(text)
                filename = os.path.join("captured_images", f"plate_{text}.jpg")
                cv2.imwrite(filename, plate_roi)
                print("Detected Number Plate:", text)

                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

                conn = sqlite3.connect(DATABASE)
                cursor = conn.cursor()
                cursor.execute("SELECT number_plate FROM vehicle_info")
                known_plates = [p[0] for p in cursor.fetchall()]
                conn.close()

                if text in known_plates:
                    result = issue_fine(text)
                    if result:
                        cap.release()
                        cv2.destroyAllWindows()
                        return True

            cv2.imshow("Detected Number Plate", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()

    return False


@app.route('/tracking')
def tracking():
    return render_template('tracking.html')


@app.route('/track')
def track():
    if process_frame():
        return render_template(
            'tracking.html',
            message='A registered number plate was detected and a fine notice has been sent to the owner.'
        )
    return render_template('tracking.html', message='No registered plate detected.')


@app.route('/fine_show', methods=['GET', 'POST'])
def fine_show():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM fines")
    data = cursor.fetchall()
    conn.close()
    return render_template('fineshow.html', result=data)


if __name__ == '__main__':
    app.run(port=600, debug=True)
