# Deploy FacultyFlow with PostgreSQL

The included Render Blueprint creates a free Django web service and a free managed PostgreSQL database for a temporary demo. Render's free database expires after 30 days. The web service sleeps when idle.

1. Put the contents of the extracted `facultyflow` folder in a Git repository. Keep `manage.py` and `render.yaml` at the repository root.
2. In Render, create a **Blueprint** and select that repository. Review the web service and private database, then apply the Blueprint.
3. Render installs the production dependencies and collects static files. On startup it migrates the database, creates the first staff account and seeds the fictional schedule once, then starts Gunicorn. The health endpoint is `/healthz/`.
4. After the deployment shows **Live**, open the web service's **Environment** page and reveal `DJANGO_BOOTSTRAP_PASSWORD` privately. Sign in at the HTTPS service URL as `facultyflow-admin` using that value. Save the password securely and remove the bootstrap variable from the service environment, keeping `DJANGO_SECRET_KEY` and `DATABASE_URL` intact. Django stores a hash of the password in PostgreSQL.
5. Check the timetable and reload the page to verify that your changes persist. Use the free service for fictional demo records.

Open **Profile** to update your account details or change your password. To add a teammate, sign in as the workspace owner and open **Profile → Invite a user**. Share the sign-up address and one-time code privately. Each code expires after 24 hours and grants staff access to one new account.

For other hosting providers, supply `DATABASE_URL`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, and your exact hostname in `DJANGO_ALLOWED_HOSTS`. Use a Linux Python host, a database user with migration privileges, and the build, migration, and start commands in `render.yaml`. Terminate TLS at a trusted proxy. The Render configuration recognizes Render's forwarded protocol header. Configure the equivalent explicitly for another proxy. For a remote database that requires TLS, use its supplied connection URL and SSL settings.

The production configuration requires PostgreSQL. It stores accounts, sessions, faculty, rooms, courses, and meetings in that database. Deleting the database removes that data. Use your hosting provider’s backup facility for institutional records.

## Run against your own PostgreSQL locally

Create a database and an account that owns it. Activate a Python 3.12+ virtual environment in the project folder. Install the production dependencies, set `DATABASE_URL` to your PostgreSQL connection string in the environment, then run the following.

```sh
python -m pip install -r requirements-production.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

The seed command is optional. Set `DJANGO_REQUIRE_LOGIN=1` and run `python manage.py createsuperuser` to exercise staff sign-in locally. For tests on PostgreSQL, use a separate development database account with permission to create a temporary test database.

## JSON API

The API uses Django session authentication in production. Sign in at `/accounts/login/`. Same-origin clients send the session cookie with requests and the current `csrftoken` cookie value in the `X-CSRFToken` header for writes. Use `Content-Type: application/json` for POST and PATCH. The dashboard uses the timetable endpoint when you change the selected weekday.

| Path under `/api/v1/` | Methods | Purpose |
| --- | --- | --- |
| `/` (the API root) | GET | Discover endpoints |
| `faculty/` | GET, POST | List faculty or create a member with name, department, and weekly_capacity |
| `courses/` | GET, POST | List courses or create one with code, title, department, and color |
| `rooms/` | GET, POST | List rooms or create one with name and seats |
| `allocations/` | GET, POST | List meetings or schedule a recurring meeting |
| `allocations/<id>/` | GET, PATCH, DELETE | Read, reschedule, or remove a meeting |
| `timetable/?day=2` | GET | Read Wednesday’s timetable. Omit day for the complete week |
| `workloads/` | GET | Read teaching hours, capacity, percentage, and status for each member |

For example, to schedule a Wednesday meeting, POST the following JSON to `/api/v1/allocations/`, substituting the IDs from your own catalogs.

```json
{
  "course": 1,
  "faculty": 1,
  "room": 1,
  "group": "CSE 2A",
  "weekday": 2,
  "start_time": "15:00",
  "end_time": "16:00"
}
```

Weekdays run from 0 (Monday) to 4 (Friday). Successful creates return HTTP 201 and the saved record ID. Invalid fields or an occupied slot return 422 with field errors. A conflict discovered during the database write returns 409. Deletion returns 204. Resource lists use a JSON object with a `results` array. Production API reads require a signed-in staff account.

The sample records are fictional. The supplied LPU campus photograph is used for the dashboard banner.

Hosting reference: [Render’s Django deployment guide](https://render.com/docs/deploy-django).
