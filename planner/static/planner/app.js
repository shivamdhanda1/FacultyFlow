const drawer = document.querySelector(".sidebar");
const toggle = document.querySelector(".drawer-toggle");
const shade = document.querySelector(".drawer-shade");
const smallScreen = window.matchMedia("(max-width: 800px)");

function setDrawer(open) {
  document.body.classList.toggle("drawer-open", open);
  toggle.setAttribute("aria-expanded", String(open));
  toggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
  drawer.inert = smallScreen.matches && !open;
  if (open) drawer.querySelector("a").focus();
}

function closeDrawer() {
  setDrawer(false);
  toggle.focus();
}

toggle.addEventListener("click", () => setDrawer(!document.body.classList.contains("drawer-open")));
shade.addEventListener("click", closeDrawer);
smallScreen.addEventListener("change", () => setDrawer(false));
document.addEventListener("keydown", (event) => {
  if (!document.body.classList.contains("drawer-open")) return;
  if (event.key === "Escape") closeDrawer();
  if (event.key === "Tab") {
    const links = drawer.querySelectorAll("a");
    const first = links[0];
    const last = links[links.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }
});
setDrawer(false);

// Normal links still work when JavaScript or the timetable API is unavailable.
const daySwitch = document.querySelector(".day-switch");
if (daySwitch) {
  let latestRequest = 0;
  const make = (tag, className, value) => {
    const el = document.createElement(tag);
    if (className) el.className = className;
    el.textContent = value || "";
    return el;
  };
  daySwitch.addEventListener("click", async (event) => {
    const link = event.target.closest("a");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const requestId = ++latestRequest;
    try {
      const response = await fetch(daySwitch.dataset.api + "?day=" + link.dataset.day);
      if (!response.ok) throw new Error("Schedule unavailable");
      const {results} = await response.json();
      if (requestId !== latestRequest) return;
      const list = document.querySelector(".session-list");
      const rows = results.slice(0, 4).map((item) => {
        const row = make("a", "session-row");
        row.href = item.edit_url;
        row.setAttribute("aria-label", "Edit " + item.course_title + ", " + item.start_time + ", " + item.group);
        const time = make("span", "session-time");
        time.append(make("strong", "", item.start_time), make("small", "", item.end_time));
        const info = make("span", "session-info");
        info.append(make("strong", "", item.course_title), make("small", "", item.faculty_name + " · " + item.room_name));
        row.append(time, make("span", "session-stripe color-" + item.color), info, make("span", "code-chip", item.course_code));
        return row;
      });
      if (!rows.length) rows.push(make("p", "dash-empty", "No meetings scheduled for this day."));
      list.replaceChildren(...rows);
      daySwitch.querySelector("[aria-current]")?.removeAttribute("aria-current");
      link.setAttribute("aria-current", "date");
      document.querySelector(".schedule-date").textContent = link.dataset.date;
      const count = results.length;
      document.querySelector(".schedule-panel .panel-bottom span").textContent =
        (count > 4 ? "Showing 4 of " : "") + count + (count === 1 ? " session" : " sessions");
      history.replaceState(null, "", link.href);
    } catch {
      if (requestId === latestRequest) location.assign(link.href);
    }
  });
}
