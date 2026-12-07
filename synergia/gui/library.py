"""Library page: every past run, newest first, with a thumbnail and its upload status."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from nicegui import run, ui

from synergia.config import CFG
from synergia.gui.components import is_busy, status_badge, media_url, rel, run_folder, run_preview
from synergia.publish import cleanup, find_video

LIMIT = 60


def all_runs() -> list[Path]:
    root = CFG.output.dir
    runs = [d for d in root.glob("*/*") if d.is_dir() and any(d.iterdir())] if root.is_dir() else []
    return sorted(runs, key=lambda d: d.name, reverse=True)


def _thumb(d: Path) -> None:
    png = next(iter(sorted(d.glob("*.png"))), None)
    if png:
        ui.image(media_url(png)).classes("w-full aspect-[9/16] rounded")
        return
    video = find_video(d)
    if video:   # first frame as a poster
        ui.html(f'<video src="{media_url(video)}#t=1" preload="metadata" muted '
                f'style="width:100%;aspect-ratio:9/16;object-fit:cover;border-radius:6px"></video>')
    else:
        ui.icon("image_not_supported", size="xl").classes("opacity-30")


def page() -> None:
    runs = all_runs()
    if not runs:
        ui.label("Nothing rendered yet. Make something on the Create page.").classes("opacity-60")
        return
    engines = ["All"] + sorted({d.parent.name for d in runs})
    with ui.row().classes("w-full items-center"):
        ui.label("Library").classes("text-xl font-semibold")
        ui.space()
        ui.button("Clean up", icon="cleaning_services", on_click=cleanup_dialog).props("outline")
    flt = ui.toggle(engines, value="All").props("no-caps")

    @ui.refreshable
    def grid() -> None:
        shown = [d for d in runs if flt.value == "All" or d.parent.name == flt.value][:LIMIT]
        with ui.grid().classes("w-full gap-4 grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6"):
            for d in shown:
                with ui.card().tight().classes("cursor-pointer hover:scale-[1.02] transition") \
                        .on("click", lambda _, d=d: ui.navigate.to(f"/run?path={quote(rel(d))}")):
                    _thumb(d)
                    with ui.card_section().classes("gap-1 p-2"):
                        ui.label(d.name.split("_", 2)[-1].replace("-", " ")) \
                            .classes("text-sm font-medium leading-tight line-clamp-2")
                        ui.label(f"{d.parent.name[:1]} · {d.name[:10]}").classes("text-xs opacity-50")
                        status_badge(d)
    flt.on_value_change(grid.refresh)
    grid()


def run_page(path: str = "") -> None:
    folder = run_folder(path)
    if folder is None:
        ui.label("That run folder doesn't exist.").classes("opacity-60")
        return
    ui.button("Library", icon="arrow_back", on_click=lambda: ui.navigate.to("/library")).props("flat")
    run_preview(folder)


def cleanup_dialog() -> None:
    """Free disk space: delete the folders of runs that are live everywhere they were posted, and
    old podcast downloads."""
    st: dict = {"videos": [], "unposted": [], "downloads": []}

    with ui.dialog() as dlg, ui.card().classes("w-[34rem] max-w-full gap-3"):
        ui.label("Clean up").classes("text-lg font-semibold")
        ui.label("Deletes the folders (video, slides, caption) of videos that are already live, so "
                 "they leave the Library and your PC. The posts stay on YouTube and Instagram, and "
                 "Synergia still remembers their topics so it won't repeat them. Videos that are "
                 "scheduled or waiting in the queue are never deleted.")             .classes("text-sm opacity-70")
        with ui.row().classes("items-center gap-2 no-wrap"):
            ui.label("Older than").classes("text-sm")
            days = ui.number(value=14, min=1, max=365, step=1, format="%d").props("dense outlined") \
                .classes("w-20")
            ui.label("days").classes("text-sm")
        ui.label("For posted videos: live for longer than that. Give yourself time to post them on "
                 "TikTok too, since Synergia can't see TikTok posts.") \
            .classes("text-xs opacity-60 -mt-2")
        videos_box = ui.checkbox("", value=True)
        unposted_box = ui.checkbox("", value=False)
        ui.label("Test renders, or videos you posted by hand (on TikTok, for example). Videos waiting "
                 "in the queue or in an Autopilot review are never included.") \
            .classes("text-xs opacity-60 -mt-2")
        dl_box = ui.checkbox("", value=True)
        ui.label("Podcast downloads are shared by every profile. If you clip one of those episodes "
                 "again, Synergia downloads it again.").classes("text-xs opacity-60 -mt-2")
        with ui.row().classes("w-full justify-end gap-2 pt-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat")
            go = ui.button("Free space", icon="delete_sweep")

    def total() -> int:
        n = sum(c.size for c in st["videos"]) if videos_box.value else 0
        n += sum(c.size for c in st["unposted"]) if unposted_box.value else 0
        return n + (cleanup.size_of(st["downloads"]) if dl_box.value else 0)

    def refresh() -> None:
        d = max(1, int(days.value or 1))
        st["videos"], st["downloads"] = cleanup.candidates(d), cleanup.old_downloads(d)
        st["unposted"] = cleanup.unposted(d)
        v, u, dl = st["videos"], st["unposted"], st["downloads"]
        videos_box.text = (f"{len(v)} posted video{'s' if len(v) != 1 else ''} "
                           f"({cleanup.human(sum(c.size for c in v))})")
        unposted_box.text = (f"{len(u)} video{'s' if len(u) != 1 else ''} never posted by Synergia, made "
                             f"more than {d} days ago ({cleanup.human(sum(c.size for c in u))})")
        dl_box.text = (f"{len(dl)} podcast download{'s' if len(dl) != 1 else ''} not used for {d} days "
                       f"({cleanup.human(cleanup.size_of(dl))})")
        videos_box.set_enabled(bool(v))
        unposted_box.set_enabled(bool(u))
        unposted_box.update()
        dl_box.set_enabled(bool(dl))
        videos_box.update()
        dl_box.update()
        update_button()

    def update_button() -> None:
        n = total()
        go.set_text(f"Free {cleanup.human(n)}" if n else "Nothing to clean")
        go.set_enabled(bool(n))

    async def do_clean() -> None:
        if is_busy():
            ui.notify("Something is rendering or uploading. Clean up when it's done.", type="warning")
            return
        go.props("loading")
        vids = (st["videos"] if videos_box.value else []) + (st["unposted"] if unposted_box.value else [])
        dls = st["downloads"] if dl_box.value else []

        def work() -> int:
            return sum(cleanup.clean(c) for c in vids) + cleanup.remove(dls)
        freed = await run.io_bound(work)
        dlg.close()
        ui.notify(f"Freed {cleanup.human(freed)}", type="positive")
        ui.navigate.reload()

    days.on_value_change(lambda: refresh())
    videos_box.on_value_change(lambda: update_button())
    unposted_box.on_value_change(lambda: update_button())
    dl_box.on_value_change(lambda: update_button())
    go.on_click(do_clean)
    refresh()
    dlg.open()
