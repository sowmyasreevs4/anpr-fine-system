# Automatic Number Plate Recognition (ANPR) — Vehicle Fine Management System

A final year engineering project that detects vehicle number plates from a live video feed using computer vision and OCR, matches them against a registered vehicle database, and automatically emails a fine notice to the owner.

> **Status:** Prototype / proof of concept. Built as part of a final year academic project at Easwari Engineering College, Chennai.

**[View the live project showcase →](https://sowmyasreevs4.github.io/anpr-fine-system/)**
*(A static walkthrough with real screenshots — the live webcam detection pipeline runs locally only; see the showcase page for why.)*

## Overview

Traffic violation enforcement is largely manual in most systems. This project explores a lightweight, low-cost approach to automating the detection → identification → notification pipeline using open-source tools: OpenCV for image processing, Tesseract for character recognition, and Flask for the web interface.

The system:
1. Captures a live video feed and detects plate-shaped regions using contour and aspect-ratio filtering
2. Extracts the plate text using Tesseract OCR
3. Checks the extracted plate number against a SQLite database of registered vehicles
4. If matched, automatically emails a fine notice to the registered owner and logs the fine

## Tech stack

| Layer | Technology |
|---|---|
| Backend / Web framework | Flask (Python) |
| Image processing | OpenCV (`cv2`), `imutils` |
| OCR | Tesseract (`pytesseract`) |
| Database | SQLite3 |
| Notifications | SMTP (`smtplib`, `email`) |
| Frontend | HTML, CSS (Jinja2 templates) |

## Project structure

```
anpr-project/
├── app.py                      # Flask app: routes, OCR pipeline, email logic
├── requirements.txt
├── .env.example                 # Template for required environment variables
├── .gitignore
├── templates/                   # HTML pages (Jinja2)
│   ├── base.html
│   ├── index.html
│   ├── register.html
│   ├── login.html
│   ├── data.html                # Vehicle registration form
│   ├── tracking.html            # Live detection trigger
│   └── fineshow.html            # Table of issued fines
├── static/css/style.css
├── sample_data/
│   └── vehicle_info_sample.csv  # Fictional sample data — see note below
└── docs/
    └── project_report.pdf       # Full academic writeup / literature review
```

## Setup

**Requirements:** Python 3.9+, [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) installed locally, a webcam.

```bash
git clone https://github.com/<your-username>/anpr-fine-system.git
cd anpr-fine-system
pip install -r requirements.txt
cp .env.example .env   # then fill in your own values — see below
python app.py
```

The app runs at `http://localhost:600`.

### Environment variables

This project loads all configuration and credentials from environment variables (see `.env.example`) — **no secrets are hardcoded**. At minimum, set:
- `FLASK_SECRET_KEY` — any random string
- `SMTP_SENDER_EMAIL` / `SMTP_SENDER_PASSWORD` — only required if you want email notifications to actually send (use a Gmail [App Password](https://support.google.com/accounts/answer/185833), never your real account password)
- `TESSERACT_CMD` — only needed on Windows

## ⚠️ Privacy & data note

The original prototype was tested with real names and emails collected for demo purposes. **`sample_data/vehicle_info_sample.csv` in this repo contains entirely fictional placeholder data** (`example.com` emails, dummy phone numbers) — no real personal information is included in this repository.

If you fork or run this project, do not commit real personal data (names, emails, phone numbers, license IDs) to a public repository.

## My contribution

This was a team project (4 members, including academic supervision). I contributed across the stack — the Flask backend and routing, database schema, integrating the OCR pipeline with the vehicle-matching logic, and the SMTP email notification flow.

## Limitations & future work

- **OCR accuracy**: Tesseract's accuracy drops on angled, dirty, or non-standard plates — a deep learning-based approach (e.g. YOLO for plate localization) would improve this significantly, as explored in the accompanying [project report](docs/project_report.pdf)
- **Indian plate standardization**: Indian number plates vary widely in font, spacing, and layout, which affects detection consistency — plate size/format-specific tuning is a planned improvement
- **Repeat offenders**: currently every match issues a flat fine; a planned enhancement is to escalate fine amounts for repeat offenders based on historical records in the `fines` table
- **Security**: this is a prototype — production use would need password hashing, HTTPS, and rate-limiting on the login/register routes

## Academic reference

The `docs/project_report.pdf` includes a full literature review comparing this approach against existing ANPR methodologies (YOLOv4/v7, CNN-based approaches, template matching, etc.) and covers performance evaluation metrics relevant to ANPR systems generally.

## Enabling the live showcase page

This repo includes a static showcase site in `docs/` (screenshots, pipeline overview, tech stack) that can be hosted for free with GitHub Pages:

1. Push this repo to GitHub
2. Go to **Settings → Pages**
3. Under "Build and deployment", set **Source** to "Deploy from a branch"
4. Set **Branch** to `main` and folder to `/docs`, then **Save**
5. After a minute, your page will be live at `https://<your-username>.github.io/<repo-name>/`

The GitHub links inside `docs/index.html` and this README already point to `sowmyasreevs4/anpr-fine-system` — if you rename the repo, update those links to match.

