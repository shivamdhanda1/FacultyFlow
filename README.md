# FacultyFlow

FacultyFlow is a Django website for planning faculty workloads, allocating courses to rooms, and building a recurring weekly timetable. The deployed app uses PostgreSQL and authenticated JSON APIs. The portable local launcher also supports an offline SQLite demo.

## Start the website

Extract or clone the entire project folder before starting. You need Python 3.12 or newer. The GitHub checkout uses pip to download its local dependencies on first launch.

- **Windows** — Double-click **Start FacultyFlow.cmd**.
- **macOS or Linux** — Open a terminal in the project folder and run `python3 start.py`.

The launcher prepares Django, applies the database migrations, and opens FacultyFlow in your browser. Keep the terminal open while using the website. Press Ctrl+C there when you want to stop. The default address is `http://127.0.0.1:8000/`. If that port is busy, the launcher prints the address it selected.

## Try it in five minutes

1. Open **Overview**. Pick a weekday to see the first four meetings, then open **View timetable** for the complete week.
2. Open **Faculty workload**. Compare assigned hours with weekly capacity, or open a faculty member’s timetable. **Edit** lets you change their capacity.
3. Choose **Allocations**, then **New allocation**. Select a course, faculty member, room, and student cohort. Enter a weekday and the start and end times. Choose **Find available time** to find an opening for the same duration.
4. Save the allocation. Check the faculty member’s updated hours and find the new meeting in **Timetable**. Try entering an overlapping allocation to see which resource is already booked.
5. Switch between **Week** and **Agenda**, or filter by department, faculty, weekday, or search text. **Export CSV** downloads the matching meetings. Use the allocation’s edit page to reschedule or remove it.

## Scheduling rules

- One allocation represents one recurring class meeting. A course meeting on Monday and Wednesday needs two allocations.
- Teaching hours run from 08:00 through 18:00, Monday through Friday. Back-to-back classes are allowed.
- At each save, the server checks whether the instructor, room, or student cohort has another class during that interval. Cohort matching ignores capitalization and extra spaces.
- The slot finder checks the selected day first, then the rest of the week if needed. Its suggestion becomes a booking when you save it.
- Weekly workload equals the sum of a faculty member’s meeting durations. At 85% of capacity the directory shows **Near capacity**. Hours beyond the weekly limit are allowed and flagged **Over capacity**.
- Department workload is total assigned hours divided by the combined capacity of its faculty. The overview shows the four departments with the highest utilization.

## Data and implementation

The sample contains 8 faculty members, 10 courses, 6 rooms, and 28 meetings across 4 departments. It is seeded only when the planner tables are empty. You can add your own faculty, courses, rooms, and meetings through the website.

The standalone project stores its data in `db.sqlite3`. Stop the server before copying this file to make a backup. The PostgreSQL preview and the portable SQLite demo are independent databases.

| Project area | What it contains |
| --- | --- |
| `facultyflow/` | Django settings, URL routing, and WSGI entry point |
| `planner/models.py` | Faculty, course, room, and allocation models plus booking validation |
| `planner/services.py` | Teaching-hour calculations and available-time search |
| `planner/dashboard.py`, `planner/page_views.py` | Dashboard, workload directory, forms, timetable, and CSV export |
| `planner/templates/planner/` | Server-rendered pages and reusable navigation |
| `planner/static/planner/` | Responsive styles, navigation script, icons, and the supplied LPU campus photo |
| `planner/management/commands/seed_demo.py` | Repeatable sample data setup |
| `planner/tests.py` | Automated scheduling tests |

The launcher binds to the local computer. Local demo mode is for a trusted computer. Production mode requires a staff account for the website and API. The academic year label uses a July–June year, dates use Asia/Kolkata, and the timetable repeats each week.

### Run the checks

With the project’s Python environment active, run these commands from the folder containing `manage.py`.

```sh
python manage.py check
python manage.py test
```

See [Deployment and API guide](DEPLOYMENT.md) for PostgreSQL setup, staff access, and JSON examples.
