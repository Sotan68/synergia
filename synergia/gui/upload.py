"""Upload page: pick videos, preview what YouTube and Instagram get, choose when, upload.

Both platforms share the "When?" choice: now, the next free slots, or a date. YouTube gets the time
as its own schedule; a scheduled Reel goes into the upload queue and the scheduled task posts it.
"""
from __future__ import annotations

from pathlib import Path

from nicegui import run, ui

from synergia.config import CFG
from synergia.gui.components import S, busy, is_busy, media_url, rel, run_folder, status_badge

NOW, NEXT, AT = "now", "next", "at"


def _not_configured() -> None:
    with ui.card().classes("max-w-2xl gap-2"):
        ui.label("YouTube isn't set up yet").classes("text-lg font-semibold")
        ui.label(f"Follow 'Uploading to YouTube' in README.md. It needs {CFG.youtube.client_secret}.")
        for step in ("Create a Google Cloud project and enable YouTube Data API v3.",
                     "Configure the consent screen as External and add yourself as a test user.",
                     "Create a Desktop app OAuth client and save its JSON as secrets/client_secret.json.",
                     "Reload this page."):
            ui.label(f"• {step}").classes("text-sm opacity-80")


def ig_connect_card(on_connected=None) -> None:
    """Paste an Instagram access token to connect the account (steps in README.md)."""
    from synergia.publish import instagram

    with ui.card().classes("w-full max-w-2xl gap-2"):
        ui.label("Connect Instagram").classes("text-lg font-semibold")
        ui.label("Posts your videos as Reels on a professional (Creator or Business) account. "
                 "Full steps: 'Posting to Instagram' in README.md.").classes("text-sm opacity-80")
        for step in ("On developers.facebook.com, create an app with the 'Manage messaging & content "
                     "on Instagram' use case.",
                     "In the app: API setup with Unified login (or, on older apps, with Instagram login) "
                     "→ Generate access tokens → Add account, and log in to your Instagram.",
                     "Click Generate token next to your account, copy it, and paste it below."):
            ui.label(f"• {step}").classes("text-sm opacity-80")
        token = ui.input("Access token", password=True, password_toggle_button=True) \
            .props("outlined dense").classes("w-full")
        account = ui.input("Instagram account ID (only if Synergia asks for it)") \
            .props("outlined dense").classes("w-full")

        async def connect() -> None:
            try:
                name = await run.io_bound(instagram.connect, token.value or "", account.value or "")
            except Exception as e:  # noqa: BLE001
                ui.notify(f"Couldn't connect: {e}", type="negative", multi_line=True)
                return
            ui.notify(f"Connected to @{name}. Videos you schedule from now on also post as Reels.",
                      type="positive", multi_line=True)
            if on_connected:
                on_connected()
            else:
                ui.navigate.reload()

        ui.button("Connect", icon="link", on_click=connect)


def _preview(folder: Path) -> None:
    from synergia import publish
    from synergia.publish import youtube
    from synergia.video import video_info

    post = publish.load_post(folder)
    sn = youtube.build_body(post, CFG.youtube.privacy)["snippet"]
    info = video_info(post.video)
    with ui.row().classes("w-full gap-4 items-start no-wrap max-md:flex-wrap"):
        ui.video(media_url(post.video)).style("width: 240px; max-width: 100%; border-radius: 12px")
        with ui.column().classes("gap-2 min-w-0 grow"):
            ui.label(sn["title"]).classes("text-lg font-semibold")
            ui.label(sn["description"] or "(no description)").classes("text-sm whitespace-pre-wrap opacity-80")
            ui.label(f"Tags: {', '.join(sn['tags']) or '-'}").classes("text-xs opacity-60")
            ui.label(f"{post.video.name} · {info['width']}x{info['height']} · {info['duration']:.1f}s") \
                .classes("text-xs opacity-60")
            for w in youtube.shorts_warnings(info):
                ui.label(f"Not a Short: {w}").classes("text-sm text-warning")
            prev = publish.read_ledger(folder).get("youtube")
            if prev:
                ui.label(f"Already uploaded on {prev.get('uploaded_at', '?')}: {prev.get('url')}") \
                    .classes("text-sm text-warning")
            from synergia.publish import instagram
            if instagram.is_configured():
                with ui.expansion("Instagram caption").classes("w-full text-sm").props("dense"):
                    ui.label(instagram.build_caption(post)) \
                        .classes("text-sm whitespace-pre-wrap opacity-80")
                for w in instagram.reel_warnings(info, post.video.stat().st_size):
                    ui.label(f"Instagram: {w}").classes("text-sm text-warning")
                ig = publish.read_ledger(folder).get("instagram")
                if ig:
                    ui.label(f"Already on Instagram since {ig.get('uploaded_at', '?')}: {ig.get('url')}") \
                        .classes("text-sm text-warning")
            ui.label("Title and description come from caption.txt. Edit it in the Library.") \
                .classes("text-xs opacity-40")


def page(run_path: str = "") -> None:
    from synergia import publish
    from synergia.publish import instagram, queue, task
    from synergia.publish import schedule as sch
    from synergia.publish import youtube

    ui.label("Upload").classes("text-xl font-semibold")
    yt_ok = youtube.is_configured()
    if not yt_ok:
        _not_configured()
        if not instagram.is_configured():
            ig_connect_card()
            return
    runs = publish.recent_runs(limit=30)
    if not runs:
        ui.label("No rendered videos in output/ yet.").classes("opacity-60")
        return

    pre = run_folder(run_path) if run_path else None
    selected: dict[Path, bool] = {d: d == pre for d in runs}
    if pre and pre not in selected:   # older than the list cut-off
        runs.insert(0, pre)
        selected[pre] = True
    focus = {"run": pre or runs[0]}

    with ui.row().classes("w-full gap-6 items-start no-wrap max-lg:flex-wrap"):
        with ui.card().classes("gap-1 w-full lg:w-[440px] shrink-0"):
            ui.label("Recent videos").classes("font-semibold")
            ui.label("Tick the ones to publish. Click a name to preview it.").classes("text-xs opacity-60")

            @ui.refreshable
            def run_list() -> None:
                for d in runs:
                    with ui.row().classes("w-full items-center gap-1 no-wrap"):
                        ui.checkbox(value=selected[d],
                                    on_change=lambda e, d=d: (selected.__setitem__(d, e.value),
                                                              when_box.refresh()))
                        ui.label(d.parent.name[:1]).classes("text-xs opacity-50 w-3")
                        ui.label(d.name.split("_", 2)[-1].replace("-", " ")) \
                            .classes("text-sm grow cursor-pointer truncate "
                                     + ("text-primary" if d == focus["run"] else "")) \
                            .on("click", lambda _, d=d: show(d))
                        status_badge(d)
            run_list()

        with ui.column().classes("grow gap-4 min-w-0"):
            preview_card = ui.card().classes("w-full")

            def show(d: Path) -> None:
                focus["run"] = d
                preview_card.clear()
                with preview_card:
                    try:
                        _preview(d)
                    except Exception as e:  # noqa: BLE001
                        ui.label(f"Can't preview {d.name}: {e}").classes("text-negative")
                run_list.refresh()

            dest = {"yt": yt_ok, "ig": instagram.is_configured()}
            task_st: dict = {}   # asked once per page (it runs PowerShell)

            def task_status() -> dict:
                if not task_st:
                    task_st.update(task.status() or {"installed": False})
                return task_st

            @ui.refreshable
            def when_box() -> None:
                ig_ok = instagram.is_configured()
                if not yt_ok and not ig_ok:
                    return
                picks = [d for d in runs if selected[d]]
                slot = sch.next_slot()
                opts = {NOW: "Now"}
                if slot:
                    opts[NEXT] = (f"Next free slot{'s, one per video' if len(picks) > 1 else ''} "
                                  f"(from {sch.fmt(slot)})")
                if len(picks) <= 1:
                    opts[AT] = "Pick a date and time"
                with ui.card().classes("w-full gap-2"):
                    ui.label(f"Publish · {len(picks)} selected").classes("font-semibold")
                    with ui.row().classes("items-center gap-4"):
                        ui.label("Where?").classes("text-sm opacity-70")
                        if yt_ok:
                            ui.checkbox(f"YouTube ({CFG.youtube.privacy} if now)", value=dest["yt"],
                                        on_change=lambda e: dest.__setitem__("yt", e.value))
                        if ig_ok:
                            ui.checkbox(f"Instagram @{instagram.username()}", value=dest["ig"],
                                        on_change=lambda e: dest.__setitem__("ig", e.value))
                    when = ui.radio(opts, value=NOW).props("inline")
                    with ui.row().classes("gap-2").bind_visibility_from(when, "value", value=AT):
                        day = ui.date_input("Date").props("outlined dense")
                        hour = ui.time_input("Time", value="18:00").props("outlined dense")
                    if yt_ok:
                        ui.label("YouTube: scheduled videos upload now as private and YouTube makes them "
                                 "public at that time, so your PC can be off.").classes("text-xs opacity-50")
                    if ig_ok:
                        ui.label("Instagram: scheduled Reels are posted by Synergia's scheduled task at "
                                 "that time, so the PC must be on then.").classes("text-xs opacity-50")
                        t = task_status()
                        if not t.get("installed") or t.get("outdated"):
                            with ui.row().classes("items-center gap-2"):
                                ui.label("The scheduled task isn't set up for your posting slots yet, so "
                                         "scheduled Reels wouldn't go out.").classes("text-sm text-warning")
                                ui.button("Install the scheduled task" if not t.get("installed")
                                          else "Update the scheduled task", icon="schedule",
                                          on_click=install_task).props("size=sm")
                    if yt_ok and not youtube.can_read_schedule():
                        with ui.row().classes("items-center gap-2"):
                            ui.label("Free slots only know about videos Synergia scheduled. Sign in again "
                                     "so it also sees ones scheduled in YouTube Studio.") \
                                .classes("text-sm text-warning")
                            ui.button("Sign in again", icon="login", on_click=allow_read).props("size=sm")
                    progress = ui.linear_progress(0, show_value=False).classes("w-full")
                    progress.visible = False
                    status = ui.label().classes("text-sm")
                    results = ui.column().classes("gap-1")

                    async def go() -> None:
                        if not picks:
                            ui.notify("Tick at least one video.", type="warning")
                            return
                        yt, ig = yt_ok and dest["yt"], ig_ok and dest["ig"]
                        if not yt and not ig:
                            ui.notify("Tick YouTube, Instagram or both.", type="warning")
                            return
                        at = None
                        if when.value == AT:
                            try:
                                at = sch.parse_when(f"{day.value} {hour.value}")
                            except ValueError as e:
                                ui.notify(f"Pick a valid future date and time ({e}).", type="warning")
                                return
                        await confirm_and_publish(picks, when.value, at, yt, ig, progress, status, results)

                    ui.button(f"Publish {len(picks) or ''}".strip(), icon="cloud_upload", on_click=go) \
                        .props("size=lg")

            async def allow_read() -> None:
                try:
                    await run.io_bound(youtube.sign_in)
                except Exception as e:  # noqa: BLE001
                    ui.notify(f"Sign-in failed: {e}", type="negative")
                    return
                sch.forget_remote()
                ui.notify("Signed in. Free slots now include everything scheduled on YouTube.",
                          type="positive")
                when_box.refresh()

            async def install_task() -> None:
                res = await busy("Setting up the scheduled task…", task.install)
                task_st.clear()
                if res:
                    ui.notify(f"Scheduled task on: {res}", type="positive")
                when_box.refresh()

            when_box()

            @ui.refreshable
            def ig_box() -> None:
                if not instagram.is_configured():
                    ig_connect_card(on_connected=lambda: (dest.__setitem__("ig", True), ig_box.refresh(),
                                                          when_box.refresh(), show(focus["run"])))
                    return
                with ui.row().classes("w-full items-center gap-2 px-1"):
                    ui.icon("check_circle", color="positive")
                    ui.label(f"Instagram connected: @{instagram.username()}").classes("text-sm grow")
                    ui.button("Disconnect", on_click=disconnect_ig).props("flat dense size=sm color=grey")

            async def disconnect_ig() -> None:
                with ui.dialog() as dlg, ui.card().classes("gap-2"):
                    ui.label("Disconnect Instagram?").classes("font-semibold")
                    ui.label("Scheduled Reels stop posting until you paste a token again.") \
                        .classes("text-sm")
                    with ui.row().classes("gap-2 pt-2"):
                        ui.button("Disconnect", on_click=lambda: dlg.submit(True)).props("color=negative")
                        ui.button("Cancel", on_click=lambda: dlg.submit(False)).props("flat color=grey")
                if await dlg:
                    instagram.disconnect()
                    dest["ig"] = False
                    ig_box.refresh()
                    when_box.refresh()
                    show(focus["run"])

            ig_box()
            show(focus["run"])

    async def confirm_and_publish(picks, mode, at, yt, ig, progress, status, results) -> None:
        if is_busy():
            ui.notify("Something is already running. Wait for it to finish.", type="warning")
            return
        if mode == NEXT and not sch.next_slot():
            ui.notify("No free slot found (check schedule_slots in config.toml).", type="warning")
            return
        where = " and ".join(x for x, on in (("YouTube", yt), ("Instagram", ig)) if on)
        when_txt = {NOW: "now", NEXT: "each at the next free slot",
                    AT: f"at {sch.fmt(at) if at else ''}"}[mode]
        again_yt = [d for d in picks if yt and publish.read_ledger(d).get("youtube")]
        again_ig = [d for d in picks if ig and publish.read_ledger(d).get("instagram")]
        with ui.dialog() as dlg, ui.card().classes("gap-2"):
            ui.label(f"Publish {len(picks)} video{'s' if len(picks) > 1 else ''} on {where} ({when_txt})?") \
                .classes("font-semibold")
            for d in picks:
                ui.label(f"• {d.name}").classes("text-sm")
            if ig and mode == NOW:
                ui.label("The Reels go public right away.").classes("text-sm opacity-70")
            for lst, name in ((again_yt, "YouTube"), (again_ig, "Instagram")):
                if lst:
                    ui.label(f"{len(lst)} of them {'is' if len(lst) == 1 else 'are'} already on {name} "
                             "and will be posted again.").classes("text-sm text-warning")
            with ui.row().classes("gap-2 pt-2"):
                ui.button("Publish", on_click=lambda: dlg.submit(True))
                ui.button("Cancel", on_click=lambda: dlg.submit(False)).props("flat color=grey")
        if not await dlg:
            return

        S.busy = True
        state = {"f": 0.0, "msg": ""}
        timer = ui.timer(0.3, lambda: (progress.set_value(state["f"]),
                                       state["msg"] and status.set_text(state["msg"])))
        results.clear()
        yt_stopped = ig_stopped = False
        try:
            for i, d in enumerate(picks, 1):
                name = f"{i}/{len(picks)} {d.name}"
                when = at if mode == AT else (sch.next_slot() if mode == NEXT else None)
                if mode == NEXT and when is None:
                    with results:
                        ui.label(f"✗ {d.name}: no free slot left").classes("text-sm text-negative")
                    break
                post = publish.load_post(d)
                yt_url = None
                if yt and not yt_stopped:
                    state["msg"] = f"YouTube {name}" + (f" → public {sch.fmt(when)}" if when else "")
                    state["f"] = 0.0
                    progress.visible = True
                    try:
                        res = await run.io_bound(youtube.upload, post, publish_at=when,
                                                 on_progress=lambda f: state.__setitem__("f", f))
                    except Exception as e:  # noqa: BLE001 — report and continue
                        with results:
                            ui.label(f"✗ YouTube {d.name}: {e}").classes("text-sm text-negative")
                        if isinstance(e, youtube.NotConfigured) or youtube.is_limit_error(e):
                            yt_stopped = True
                            with results:
                                ui.label("Stopped the YouTube uploads; the rest would fail the same way.") \
                                    .classes("text-sm opacity-60")
                    else:
                        yt_url = res["url"]
                        with results:
                            with ui.row().classes("gap-2 items-center"):
                                ui.label("✓ YouTube: scheduled for " + sch.fmt(when) if res.get("publish_at")
                                         else f"✓ YouTube: uploaded ({res['privacy']})") \
                                    .classes("text-sm text-positive")
                                ui.link(res["url"], res["url"], new_tab=True).classes("text-sm")
                            if res.get("schedule_dropped"):
                                ui.label("YouTube ignored the schedule (unaudited API projects can only "
                                         "upload private videos). Set it in YouTube Studio: Visibility → "
                                         "Schedule.").classes("text-xs text-warning")
                            elif not when and res["privacy"] != CFG.youtube.privacy:
                                ui.label(f"YouTube set it to {res['privacy']} instead of "
                                         f"{CFG.youtube.privacy}. Change it in YouTube Studio.") \
                                    .classes("text-xs text-warning")
                    progress.visible = False
                if ig and not ig_stopped:
                    if when:   # posted by the scheduled task at that time
                        queue.add_reel(d, when, yt_url)
                        with results:
                            ui.label(f"✓ Instagram: Reel scheduled for {sch.fmt(when)}") \
                                .classes("text-sm text-positive")
                        continue
                    state["msg"] = f"Instagram {name}: starting…"
                    try:
                        res = await run.io_bound(
                            instagram.publish, post,
                            on_status=lambda m, n=name: state.__setitem__("msg", f"Instagram {n}: {m}"))
                    except Exception as e:  # noqa: BLE001
                        with results:
                            ui.label(f"✗ Instagram {d.name}: {e}").classes("text-sm text-negative")
                        if isinstance(e, (instagram.NotConfigured, instagram.NeedsSignIn)) \
                                or instagram.is_limit_error(e):
                            ig_stopped = True
                            with results:
                                ui.label("Stopped the Instagram posts; the rest would fail the same way.") \
                                    .classes("text-sm opacity-60")
                        continue
                    with results:
                        with ui.row().classes("gap-2 items-center"):
                            ui.label("✓ Instagram: posted").classes("text-sm text-positive")
                            ui.link(res["url"], res["url"], new_tab=True).classes("text-sm")
            state["msg"] = "Done."
        finally:
            S.busy = False
            timer.cancel()
            progress.visible = False
            status.set_text(state["msg"] or "Done.")
            run_list.refresh()
            when_box.refresh()
