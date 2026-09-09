You are an expert DevOps engineer. I need to deploy my full-stack project to production: **backend on Render** and **frontend on Vercel**.

Please analyze the entire codebase and make all necessary production-ready code changes. The goal is to have a smooth, zero-error deployment experience.

---

## PROJECT OVERVIEW

**Frontend:** React + Vite + TypeScript + Tailwind CSS (root directory)
**Backend:** Django + Daphne (ASGI) + Django Channels + PostgreSQL + Redis + MongoDB (`backend/` directory)
**Current deployment configs:** `render.yaml` (Render Blueprint), `vercel.json` (Vercel config), `backend/Procfile`, `backend/Dockerfile`

---

## REQUIRED CHANGES — DO ALL OF THESE:

### 1. FIX `vercel.json` (Root Directory)

**Current issue:** The `VITE_API_BASE_URL` is hardcoded to `https://ssb-connect.onrender.com/api` which assumes a specific service name. Make it more robust and flexible.

**Changes to make:**
- Keep the Vite framework, build command, and output directory as-is
- **DO NOT hardcode the production API URL** in `vercel.json`. Instead, use a build-time environment variable approach
- Add a `root` field if needed (should be `.` since vercel.json is at root)
- Ensure SPA routing rewrite rule `/.*` → `/index.html` stays intact
- Add proper `headers` for CORS and security if needed
- The final `vercel.json` should look like:
```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "buildCommand": "npm ci && npm run build",
  "outputDirectory": "dist",
  "framework": "vite",
  "env": {
    "VITE_API_BASE_URL": "https://ssb-connect-api.onrender.com/api"
  },
  "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }]
}
```
- **IMPORTANT:** If the current hardcoded URL is `ssb-connect.onrender.com`, change it to `ssb-connect-api.onrender.com` to match the Render Blueprint service name, OR add a comment at the top of the file explaining that the user must update this URL after their Render service is created.

### 2. CREATE/UPDATE `vercel.json` Comments & Documentation

Add a comment at the top of `vercel.json` (as a JSON property note or separate file) explaining:
- After Render deploys, the user must update `VITE_API_BASE_URL` to their actual Render service URL
- This variable is only read at BUILD TIME, so changing it in Vercel dashboard requires a redeploy

### 3. CREATE `.env.example` IN ROOT (Frontend Environment Variables)

Create a new file `D:\Users\ssb_buddy\.env.example` at the project root with:
```
# Frontend Environment Variables (for Vercel / local development)
# Copy to .env for local development

# Backend API URL — update this after deploying to Render
VITE_API_BASE_URL=http://localhost:8001/api

# For production, set in Vercel dashboard or vercel.json:
# VITE_API_BASE_URL=https://your-render-service.onrender.com/api
```

### 4. UPDATE `src/services/api.ts` (Frontend API Client)

**Current issue:** Lines 16-20 and 24-27 have a hardcoded fallback to `https://ssb-connect.onrender.com/api`.

**Changes to make:**
- Keep the current env var resolution (`import.meta.env.VITE_API_BASE_URL`)
- Update the fallback/default production URL to match the Render Blueprint service name: `https://ssb-connect-api.onrender.com/api`
- **Add a prominent warning comment** explaining that this fallback URL must be updated after Render deployment
- Make the code more robust: if the env var is set, always use it; only fall back to the hardcoded URL if nothing else is available

### 5. FIX/VERIFY `render.yaml` (Render Blueprint)

**Current file is mostly correct, but verify:**
- The web service name `ssb-connect-api` should be consistent
- The `healthCheckPath` is `/api/health/` — verify this endpoint actually exists in Django
- The `buildCommand` runs: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate --noinput`
- The `startCommand` uses: `daphne -b 0.0.0.0 -p $PORT config.asgi:application`
- `PYTHON_VERSION` is set to `3.12.7`
- `DJANGO_SETTINGS_MODULE` is `config.settings.production`
- `ALLOWED_HOSTS` includes `.onrender.com`

**Add these improvements to `render.yaml`:**
- Add a comment block at the top explaining the deployment steps
- Ensure `rootDir: backend` is correct (yes, it points to the `backend/` folder)
- Make sure `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` have `sync: false` (already correct)
- Add `RENDER_EXTERNAL_HOSTNAME` to the env vars if not present (for custom domains)

### 6. VERIFY `backend/config/settings/production.py`

**Check these critical settings:**
- `DEBUG = False` (should already be set)
- `ALLOWED_HOSTS` includes `.onrender.com` and `.up.railway.app` (for future flexibility)
- `CSRF_TRUSTED_ORIGINS` includes `https://ssb-connect.onrender.com` and can be extended via env var
- `CORS_ALLOWED_ORIGINS` merges with `CSRF_TRUSTED_ORIGINS` (line 88)
- PostgreSQL connection uses `ssl_require=True` and `conn_health_checks=True`
- `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` are enabled
- HSTS is enabled with `SECURE_HSTS_SECONDS = 31536000`
- The `SECRET_KEY` validation logic is robust and won't break during Render's build phase

**If any of these are missing or wrong, fix them.**

### 7. VERIFY `backend/config/settings/base.py` CORS/CSRF DEFAULTS

**Lines 214-215:** `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` default to localhost. This is fine for development, but make sure `production.py` properly overrides them. Verify the override logic is correct.

### 8. CHECK `backend/config/asgi.py`

**Verify:**
- `configure_default_settings_module()` is called before any Django imports
- WebSocket routing includes `apps.chat.routing` and `apps.notifications.routing`
- `JwtAuthMiddlewareStack` is applied to WebSocket connections
- `ProtocolTypeRouter` correctly routes HTTP and WebSocket traffic

### 9. VERIFY `backend/config/api_urls.py` (Health Check)

**Check that the health check endpoint exists and is simple:**
```python
from django.http import JsonResponse

def health_check(_request):
    return JsonResponse({"status": "ok", "service": "ssb-connect-api"})
```

If it doesn't exist or is more complex, simplify it so Render's health checks pass quickly and reliably.

### 10. VERIFY `backend/Procfile`

Should contain:
```
web: daphne -b 0.0.0.0 -p $PORT config.asgi:application
```

If it's different, update it. This is the fallback for non-Blueprint deploys.

### 11. UPDATE `README.md` WITH DEPLOYMENT INSTRUCTIONS

Append a "Deployment" section to the existing README with:
- Step 1: Deploy backend via Render Blueprint (`render.yaml`)
- Step 2: Note the Render service URL
- Step 3: Update `vercel.json` with the actual Render API URL
- Step 4: Deploy frontend to Vercel
- Step 5: Update Render env vars (`CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`) with Vercel URL
- Step 6: Add `MONGO_URI`, `GROQ_API_KEY`, `CLOUDINARY_*` to Render env vars
- Step 7: Test everything

### 12. CREATE `DEPLOYMENT_CHECKLIST.md` (Optional but Recommended)

Create a markdown checklist file for the user to follow:
- [ ] Push code to GitHub
- [ ] Create MongoDB Atlas cluster & get connection string
- [ ] Deploy Render Blueprint
- [ ] Set Render environment variables (MONGO_URI, GROQ, Cloudinary, CORS)
- [ ] Update Vercel config with actual Render URL
- [ ] Deploy to Vercel
- [ ] Test registration, login, feed, chat, AI features
- [ ] Set up UptimeRobot for ping (keep Render service warm)

### 13. VERIFY `package.json` BUILD & START SCRIPTS

Ensure:
```json
"build": "vite build",
"start": "serve dist -s -l ${PORT:-4173}"
```

These are correct for Vercel (Vercel uses its own start logic, but this is good for local preview).

### 14. ADD `public/_redirects` OR VERIFY SPA ROUTING

For Vercel, `vercel.json` rewrites handle SPA routing. But also check if `netlify.toml` exists (I see it does). If the user might switch to Netlify, keep it. But for Vercel, `vercel.json` is what matters. **No changes needed** unless there's a conflict.

### 15. CHECK `backend/.env.example` IS COMPLETE

Verify it documents ALL required environment variables. If any are missing (like `RENDER_EXTERNAL_HOSTNAME`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`), add them.

---

## DEPLOYMENT FLOW CONTEXT (For Your Understanding)

The correct deployment order is:
1. **Backend first** → Deploy `render.yaml` to Render, get the service URL
2. **Update frontend config** → Set `VITE_API_BASE_URL` in `vercel.json` to the Render URL
3. **Frontend second** → Deploy to Vercel, get the frontend URL
4. **Update backend** → Set `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` in Render to the Vercel URL
5. **Test everything**

---

## IMPORTANT NOTES

- **Build-time vs Runtime:** Vite replaces `import.meta.env.VITE_*` at BUILD TIME. This means changing the env var in Vercel's dashboard AFTER deployment won't take effect until a new build is triggered. That's why `vercel.json` has the env var baked in.
- **Render cold starts:** Free tier services sleep after 15 min. The first request wakes them up (~30-60s). Consider using UptimeRobot (free) to ping `/api/health/` every 10 minutes.
- **MongoDB Atlas:** The free tier allows connections from `0.0.0.0/0`. In production, you should restrict this to Render's IP ranges, but for simplicity, `0.0.0.0/0` is fine for now.
- **CORS:** Render's `CORS_ALLOWED_ORIGINS` MUST exactly match the Vercel frontend URL (including `https://`). No trailing slashes. No wildcards.

---

## OUTPUT REQUIREMENTS

After making all changes, provide a summary of:
1. Every file you modified and what changed
2. Any files you created
3. Any settings that still need manual configuration (like the actual Render service URL)
4. The exact next steps the user should take

**DO NOT** break any existing functionality. Keep all existing features working. Only make deployment-related improvements.
