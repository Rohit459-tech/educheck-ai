# EDUCHECK AI

Smart Homework. Honest Learning. Better Education.

A local website for students, teachers, and parents. Homework files and the database stay on this computer. Teachers approve every mark before a student or parent can see it.

## Run it

Open two terminals in `EDUCHECK-AI`.

Backend (http://localhost:5000):

```bash
cd backend
pip install -r requirements.txt
python app.py
```

Frontend (http://localhost:5173):

```bash
cd frontend
npm install
npm run dev
```

The first backend start creates `database/educheck.db`, sample classes, and sample homework files in `uploads/`.

## Sample accounts

Password for every sample account: `password123`

| Role | Name | Email |
| --- | --- | --- |
| Teacher | Priya Sharma | teacher@educheck.ai |
| Student | Aarav Mehta | student@educheck.ai |
| Student | Diya Kapoor | diya@educheck.ai |
| Student | Rohan Iyer | rohan@educheck.ai |
| Parent | Anil Mehta (linked to Aarav) | parent@educheck.ai |
| Parent | Meera Kapoor (linked to Diya) | meera@educheck.ai |

## Optional Gemini key

The site works without an API key. Suggestions are then labelled **Demo evaluation mode** and are a local comparison with the teacher's model answer. They are not described as Gemini results.

1. Put the key in `backend/.env` (this is the file the Flask app reads):

```
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.8-flash
```

2. Stop the Flask process and start `python app.py` again from the `backend` folder.

The React site never receives the key. A teacher clicks **Suggest marks** on a submission, and Flask asks Gemini for a suggested mark, the mistakes, a simple explanation, and an improvement note. Uploaded PNG, JPG, and PDF files are sent to Gemini with the teacher's model answer and rubric. The teacher still edits and approves the mark.

If the key is missing, suggestions stay in labelled demo mode. If the key is rejected, the quota is used up, or Gemini cannot be reached, the review page shows that error and does not store the failed request as a Gemini mark.

## Image text

PDF text is read with `pypdf`. Photos use Tesseract if it is installed and on your PATH. With a Gemini key, **Suggest marks** can also read the uploaded image or PDF directly when OCR text is missing.

## What is stored

- SQLite database: `database/educheck.db`
- Uploads: `uploads/` (PNG, JPG, PDF, maximum 8 MB)
- Passwords are hashed. Roles are checked on every API route.

Delete `database/educheck.db` and restart the backend if you want the sample school rebuilt from scratch.

## Deploy

Nothing here is deployed for you. Push the `EDUCHECK-AI` folder as the Git repository root, then use the settings below. If the repository root is the parent `eduai` folder instead, prefix every root directory with `EDUCHECK-AI/`.

### Render — Flask API

| Setting | Value |
| --- | --- |
| Root directory | `backend` |
| Language | Python |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn --bind 0.0.0.0:$PORT --workers 1 --timeout 120 app:app` |

The start command is also in `backend/Procfile`. Python 3.12.8 is pinned in `backend/runtime.txt`. Gunicorn imports `app.py`, which creates the SQLite file and sample data on startup. One worker is used because SQLite and the upload folder are not safe to share across several processes.

Environment variables on Render:

| Name | Value |
| --- | --- |
| `JWT_SECRET` | A long random string. Do not use the local default. |
| `GEMINI_API_KEY` | Optional. Leave empty for labelled demo evaluations. |
| `GEMINI_MODEL` | `gemini-3.8-flash` if you set a key. |
| `CORS_ORIGINS` | The exact Vercel address, such as `https://your-site.vercel.app`. |
| `DATABASE_PATH` | Optional. Example: `/var/data/educheck.db` on an attached disk. |
| `UPLOAD_DIR` | Optional. Example: `/var/data/uploads` on the same disk. |

Render’s normal disk is erased when the service restarts or redeploys. Without `DATABASE_PATH` and `UPLOAD_DIR` on a persistent disk, accounts, marks, and uploaded files disappear on the next deploy. Attach a disk, mount it at `/var/data`, and set those two variables.

`pytesseract` is installed, but the Tesseract program itself is not. Photo OCR on Render will say Tesseract is missing. PDF text extraction and Gemini file reading still work.

### Vercel — React site

| Setting | Value |
| --- | --- |
| Root directory | `frontend` |
| Framework | Vite |
| Install command | `npm install` |
| Build command | `npm run build` |
| Output directory | `dist` |

Environment variable, set before the first build:

| Name | Value |
| --- | --- |
| `VITE_API_BASE_URL` | The Render API address, with no slash at the end, such as `https://educheck-ai.onrender.com` |

Vite copies that value into the site during the build. Changing it later requires a new Vercel deployment. Locally, the same name in `frontend/.env` can stay `http://localhost:5000`. `frontend/vercel.json` sends every page path to `index.html` so student, teacher, and parent routes open after a refresh.

After both services are up, set Render’s `CORS_ORIGINS` to the Vercel address and redeploy the API if a browser request is blocked. Preview addresses ending in `.vercel.app` are already allowed.
