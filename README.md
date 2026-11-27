# Rakesh Yadav - Freelance Software Engineer | AI & Automation

Python (Flask + SQLite) freelance website for Rakesh Yadav - Software Engineer | Full Stack Web Developer | AI & Automation:
login/register, services and projects, a freelance page with enquiry form -> Google Form, and a private admin panel (users, enquiries, documents, personal vault).

**Menus:** the top bar holds the brand and the hamburger menu. The menu has Home, Work With Me and account actions
(Login for visitors, Admin panel and Log out when signed in).
**Colours:** green (primary), orange (accent / call to action), sky blue (links and info).

## 1. Setup (Windows / Mac / Linux)

```bash
cd rakesh_hub
python -m venv venv
# Windows:   venv\Scripts\activate
# Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Open `.env` and set at least: `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `CONTACT_EMAIL`, `CONTACT_PHONE`, `WHATSAPP_NUMBER`.

## 2. Run

```bash
python app.py
```
Open http://localhost:5000 . The first admin is created automatically from `.env`
(ADMIN_EMAIL / ADMIN_PASSWORD). Login, then change the password from My profile.

## 3. Use it
- Home and Work With Me need a signed-in account. Visitors can create a free account, then send an enquiry
  (max 5 per hour per visitor, plus a hidden spam trap).
- Home: hero, services (AI and LLM apps, automation, full stack web), why hire me, tech stack and GitHub projects.
- Work With Me page: contact buttons, services, how a project runs and the enquiry form.
- Admin panel -> Enquiries shows every enquiry (view, resend to Google Form, delete). Admin panel -> Users manages accounts.
- Admin panel -> My vault (DigiLocker style, admin only): upload personal files (PDF, images, Word, Excel, PowerPoint, TXT, CSV, ZIP),
  pick a category, search, view, download and delete. Files live in the `vault/` folder (not public) and each admin only sees their own files.
- Admin panel -> Documents (admin only): upload files or paste Drive/GitHub links, then view, download, print or delete them.
  These are not shown on the public pages.

## 4. Connect the enquiry form to your Google Form
1. Create a Google Form with 6 questions, all type **Short answer** (message can be **Paragraph**):
   Name, Email, Phone, Service, Budget, Message. (Do not use dropdowns; the text must match exactly.)
2. Form menu (three dots) -> **Get pre-filled link**. Type any dummy value in each field -> **Get link** -> copy it.
3. The link looks like:
   `https://docs.google.com/forms/d/e/1FAIpQLSd.../viewform?usp=pp_url&entry.111111=Name&entry.222222=Email...`
4. In `.env` set:
   - `GOOGLE_FORM_URL=https://docs.google.com/forms/d/e/1FAIpQLSd.../formResponse`
   - `GF_NAME=entry.111111`, `GF_EMAIL=entry.222222` ... one per question, in the order you typed values.
5. Restart the app. Submit a test enquiry; it appears in the Form's Responses tab.
   Failed or skipped ones show in Admin -> Enquiries with a **Resend** button.
   (Tip: in the Form's Responses tab, click the Sheets icon to also get a Google Sheet.)

## 5. Authentication features
- One animated page: Sign in / Create account (slide switch), Forgot password, Reset password.
- First-time visitors (per browser) see a welcome screen and land on Create account; returning visitors land on Sign in.
- Password strength meter, live validation, show/hide password, Caps Lock warning, Remember me (30 days), Terms + Privacy pages.
- Lockout: 5 wrong passwords for one email in 10 minutes blocks sign-in for that email.
- Forgot password: link valid 30 minutes, single use. Set `SMTP_*` in `.env` to email it. Without SMTP the link is **printed in the terminal** where `python app.py` runs (fine for testing).
  Gmail SMTP: `SMTP_HOST=smtp.gmail.com`, port 587, your address, and an App Password.
- Optional "Continue with GitHub / Google": create an OAuth app and put the keys in `.env`.
  Callback URLs: `http://localhost:5000/oauth/github/callback` and `http://localhost:5000/oauth/google/callback`
  (use your real domain in production). The buttons stay hidden until keys are set.
- Review the text in `templates/legal.html` (Terms / Privacy) and adjust it to your needs.

## 6. Deploy (optional)
```bash
gunicorn -w 2 -b 0.0.0.0:8000 app:app
```
Works on Render, Railway, a VPS (nginx + gunicorn), etc. Keep the `data/`, `uploads/` and `vault/` folders on
persistent storage, set a strong `SECRET_KEY`, and serve over HTTPS.

## Structure
```
app.py            all routes, auth, admin, Google Form sync
templates/        HTML pages (Jinja)
static/css,js     animated UI
data/app.db       SQLite database (auto-created)
uploads/          admin documents
vault/            private admin files (never served directly; back this folder up)
```
