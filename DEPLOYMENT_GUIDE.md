# SSB Connect — Legacy MongoDB Deployment Guide

> This document describes the previous MongoDB deployment and is retained for
> rollback reference. New deployments must follow [SUPABASE_MIGRATION.md](SUPABASE_MIGRATION.md).

## Architecture Overview

| Layer | Technology | Platform |
|-------|-----------|----------|
| **Frontend** | React + Vite + TypeScript + Tailwind CSS | **Vercel** |
| **Backend** | Django + Daphne (ASGI) + Channels (WebSockets) | **Render** |
| **Database** | PostgreSQL | Render (managed) |
| **Cache** | Redis | Render (managed) |
| **Feed DB** | MongoDB Atlas | MongoDB Atlas (free tier) |
| **Media** | Cloudinary | Cloudinary (free tier) |
| **AI** | Groq API | Groq (free tier) |

---

## Pre-Deployment Checklist

Before you start deploying, make sure you have:

- [ ] **A GitHub repository** with your code pushed (Render & Vercel both deploy from GitHub)
- [ ] **A MongoDB Atlas account** with a cluster created and connection string ready
- [ ] **A Cloudinary account** (optional, for image uploads — free tier works fine)
- [ ] **A Groq API key** (optional, for AI features — free tier available)
- [ ] **A Render account** ([render.com](https://render.com))
- [ ] **A Vercel account** ([vercel.com](https://vercel.com))

---

## Step 1: Deploy Backend on Render

Render already has a **Blueprint** (`render.yaml`) configured at the root of your repo. This automates the entire backend setup including PostgreSQL and Redis.

### 1.1 Create Blueprint Deployment

1. Go to [dashboard.render.com](https://dashboard.render.com)
2. Click **New** → **Blueprint**
3. Connect your **GitHub repository**
4. Render will detect `render.yaml` and show you the services it will create:
   - `ssb-connect-db` — PostgreSQL database (free)
   - `ssb-connect-redis` — Redis cache (free, for WebSockets)
   - `ssb-connect-api` — Django/Daphne web service (free)
5. Click **Apply** and wait for the build (this takes ~5–10 minutes)

> **Note:** The first build may fail at `migrate` if the database is still being provisioned. If this happens, go to the service dashboard → **Manual Deploy** → **Clear build cache & deploy**.

### 1.2 Set Environment Variables (After First Deploy)

Once the Blueprint is applied, go to your **Web Service** (`ssb-connect-api`) → **Environment** tab and add these variables:

| Variable | Value | Required? | Notes |
|----------|-------|-----------|-------|
| `MONGO_URI` | `mongodb+srv://...` | **Yes** | Your MongoDB Atlas connection string. Get it from MongoDB Atlas → Database → Connect → Drivers → Python. |
| `MONGO_DB_NAME` | `ssb_connect_feed` | **Yes** | Already set by Blueprint, verify it exists. |
| `GROQ_API_KEY` | `gsk_...` | No | Required for AI features (PPDT/TAT/WAT evaluator, mentor). Get from [console.groq.com](https://console.groq.com). |
| `CLOUDINARY_CLOUD_NAME` | `...` | No | Required for image uploads. Get from Cloudinary Dashboard. |
| `CLOUDINARY_API_KEY` | `...` | No | From Cloudinary Dashboard → Settings → API. |
| `CLOUDINARY_API_SECRET` | `...` | No | From Cloudinary Dashboard → Settings → API. |
| `CORS_ALLOWED_ORIGINS` | `https://your-app.vercel.app` | **Yes** | Your Vercel frontend URL (set after Step 2). If you have multiple, comma-separate them. |
| `CSRF_TRUSTED_ORIGINS` | `https://your-app.vercel.app` | **Yes** | Same as above. Must include `https://`. |

**Important:** After adding these variables, click **Manual Deploy** → **Deploy latest commit** to apply them.

### 1.3 Verify Backend is Running

Once deployed, your API will be at:

```
https://<your-service-name>.onrender.com/api
```

Test these endpoints in your browser:

```
https://<your-service-name>.onrender.com/api/health/
https://<your-service-name>.onrender.com/api/profiles/
```

You should get a JSON response from `/health/` (e.g., `{"status":"ok"}`) and a profile list from `/profiles/` (may be empty `[]` initially).

---

## Step 2: Deploy Frontend on Vercel

The frontend already has `vercel.json` configured at the root.

### 2.1 Update the API URL

**Before deploying**, open `vercel.json` and update the API base URL to match your Render service URL:

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "buildCommand": "npm ci && npm run build",
  "outputDirectory": "dist",
  "framework": "vite",
  "env": {
    "VITE_API_BASE_URL": "https://<your-service-name>.onrender.com/api"
  },
  "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }]
}
```

Replace `<your-service-name>` with your actual Render service name (e.g., `ssb-connect-api` or whatever you named it).

> **Why?** Vite replaces `import.meta.env.VITE_API_BASE_URL` at **build time**, so we must set it before deployment.

### 2.2 Create Vercel Project

1. Go to [vercel.com/new](https://vercel.com/new)
2. Import your **GitHub repository**
3. Vercel should auto-detect the Vite framework. Verify these settings:
   - **Framework Preset:** Vite
   - **Build Command:** `npm run build` (or `npm ci && npm run build`)
   - **Output Directory:** `dist`
4. Click **Deploy**

### 2.3 Add Environment Variables in Vercel Dashboard (Optional)

If you prefer not to hardcode the API URL in `vercel.json`, you can also set it in the Vercel dashboard:

1. Go to your project → **Settings** → **Environment Variables**
2. Add:
   - **Key:** `VITE_API_BASE_URL`
   - **Value:** `https://<your-service-name>.onrender.com/api`
3. Re-deploy

> **Important:** In Vercel, environment variables are only available at **build time** for Vite. If you change them later, you must trigger a new deploy.

### 2.4 Update CORS/CSRF on Render

Once Vercel gives you a URL (e.g., `https://ssb-connect.vercel.app`), go back to Render and update:

| Variable | Value |
|----------|-------|
| `CORS_ALLOWED_ORIGINS` | `https://ssb-connect.vercel.app` |
| `CSRF_TRUSTED_ORIGINS` | `https://ssb-connect.vercel.app` |

Then re-deploy the backend.

---

## Step 3: Post-Deployment Verification

### 3.1 Test the Frontend

Visit your Vercel URL and test:
- [ ] Home page loads
- [ ] Register/Login works
- [ ] Profile creation works
- [ ] Feed/posts load (requires MongoDB)

### 3.2 Test WebSockets (Chat)

Open the chat feature and verify:
- [ ] Messages send and receive in real-time
- [ ] WebSocket connection shows as connected (check browser DevTools → Network → WS)

If WebSockets fail, check that `REDIS_URL` is correctly set in Render environment variables.

### 3.3 Test AI Features (if Groq key is set)

- [ ] PPDT evaluator
- [ ] TAT evaluator
- [ ] AI Mentor chat

---

## Environment Variables Quick Reference

### Backend (Render)

| Variable | Source | Example |
|----------|--------|---------|
| `DATABASE_URL` | Auto-generated by Render | `postgresql://...` |
| `REDIS_URL` | Auto-generated by Render | `redis://red-...:6379` |
| `SECRET_KEY` | Auto-generated by Render | `...` |
| `MONGO_URI` | MongoDB Atlas | `mongodb+srv://user:pass@cluster.mongodb.net/...` |
| `MONGO_DB_NAME` | Set manually | `ssb_connect_feed` |
| `CORS_ALLOWED_ORIGINS` | Your Vercel URL | `https://ssb-connect.vercel.app` |
| `CSRF_TRUSTED_ORIGINS` | Your Vercel URL | `https://ssb-connect.vercel.app` |
| `GROQ_API_KEY` | Groq Console | `gsk_...` |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary | `...` |
| `CLOUDINARY_API_KEY` | Cloudinary | `...` |
| `CLOUDINARY_API_SECRET` | Cloudinary | `...` |

### Frontend (Vercel / vercel.json)

| Variable | Value |
|----------|-------|
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com/api` |

---

## Common Issues & Troubleshooting

### Issue 1: CORS Errors in Browser Console

**Symptom:** `CORS policy: No 'Access-Control-Allow-Origin' header`

**Fix:**
1. Check `CORS_ALLOWED_ORIGINS` on Render includes your exact Vercel URL (with `https://`)
2. Check `CSRF_TRUSTED_ORIGINS` on Render includes your exact Vercel URL
3. Re-deploy the backend after updating these variables

### Issue 2: Render "Service Unavailable" on First Request

**Symptom:** API takes 30+ seconds, then times out

**Fix:** Render free tier services **spin down** after 15 minutes of inactivity. The first request wakes them up (~30–60s). This is expected behavior on the free tier.

**Tip:** Use a service like [UptimeRobot](https://uptimerobot.com) (free) to ping `/api/health/` every 10 minutes to keep the service alive.

### Issue 3: WebSocket Connection Fails

**Symptom:** Chat messages don't appear in real-time

**Fix:**
1. Check `REDIS_URL` is set correctly in Render environment variables
2. Check WebSocket URL in browser DevTools → Network → WS
3. Ensure the URL uses `wss://` (not `ws://`) in production

### Issue 4: MongoDB Connection Errors

**Symptom:** Feed/Posts show empty or API errors

**Fix:**
1. Verify `MONGO_URI` is set correctly
2. Ensure MongoDB Atlas allows connections from all IPs (or whitelist Render's IP ranges)
3. Atlas → Network Access → Add IP Address → `0.0.0.0/0` (for development/testing)

### Issue 5: Cloudinary Image Uploads Fail

**Symptom:** Images don't upload or show broken links

**Fix:**
1. Verify all three Cloudinary variables are set
2. Check Cloudinary Dashboard → Upload Settings → Upload Presets exist
3. Check that your Cloudinary account is on the **Free** tier (has limits but should work)

### Issue 6: `collectstatic` Fails During Build

**Symptom:** Render build fails with `ImproperlyConfigured: Set a strong SECRET_KEY`

**Fix:** This is a known issue during the first build. The `render.yaml` has a placeholder for `SECRET_KEY`. Render generates it automatically. If not, manually set a strong `SECRET_KEY` in the Render environment variables and re-deploy.

---

## Optional: Custom Domain Setup

### Vercel Custom Domain
1. Go to Vercel project → **Settings** → **Domains**
2. Add your domain (e.g., `ssb-connect.com`)
3. Follow Vercel's DNS instructions

### Render Custom Domain
1. Go to Render service → **Settings** → **Custom Domain**
2. Add your domain (e.g., `api.ssb-connect.com`)
3. Update DNS with Render's provided CNAME
4. Update `ALLOWED_HOSTS` or set `RENDER_EXTERNAL_HOSTNAME` to your custom domain

### Important: Update CORS/CSRF
After setting custom domains, update both `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` to include your new domain(s):

```
https://ssb-connect.com,https://api.ssb-connect.com,https://ssb-connect.vercel.app
```

---

## Security Checklist (Production)

- [ ] `SECRET_KEY` is a strong, random string (not the dev default)
- [ ] `DEBUG` is `False` (set automatically by `production.py`)
- [ ] `SECURE_SSL_REDIRECT` is enabled (set automatically by `production.py`)
- [ ] `CSRF_COOKIE_SECURE` and `SESSION_COOKIE_SECURE` are `True` (set automatically)
- [ ] HSTS is enabled (set automatically by `production.py`)
- [ ] CORS origins are restricted to your actual frontend URL(s) only
- [ ] `CORS_ALLOWED_ORIGINS` does NOT include `*` or `localhost` in production

---

## Next Steps / Improvements

1. **Add a database migration workflow**: Consider using Render's **Deploy Hooks** to run migrations separately from the web service build.

2. **Set up monitoring**: Use Render's built-in logs or integrate a service like Sentry for error tracking.

3. **Consider upgrading**: Render free tier has cold starts. If traffic grows, upgrade to a paid plan for better performance.

4. **Backup strategy**: Set up MongoDB Atlas backups and PostgreSQL backups (Render managed DBs include automatic backups on paid plans).

---

## Quick Commands (For Reference)

### Manual Backend Commands (if needed)

```bash
# Run migrations
cd backend && python manage.py migrate

# Collect static files
cd backend && python manage.py collectstatic --noinput

# Create superuser
cd backend && python manage.py createsuperuser

# Check deployment readiness
cd backend && python manage.py check --deploy
```

### Frontend Build (Local Testing)

```bash
# Build production bundle
npm run build

# Preview the production build locally
npm run preview
```

---

**Good luck with your deployment!** If you run into any specific errors, share the error logs and I can help debug.
