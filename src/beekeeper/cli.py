"""Command line entry point: `beekeeper`."""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from beekeeper import __version__, growth, style
from beekeeper.episode import EpisodeError, load_cast, load_episode

DEFAULT_CAST = Path("characters/cast.yaml")
DEFAULT_OUT = Path("out")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="beekeeper",
        description="Episode factory: episode.yaml in, DE and UA reels out.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")
    validate = sub.add_parser("validate", help="check an episode.yaml (or its folder)")
    validate.add_argument("episode", type=Path)
    validate.add_argument("--cast", type=Path, default=DEFAULT_CAST)
    lever = sub.add_parser("growth", help="check growth.yaml, the levers the producer sets")
    lever.add_argument("--root", type=Path, default=Path("."))
    flavour = sub.add_parser(
        "flavour", help="check the flavoured lines: shares, мат, quoted (brain T17)"
    )
    flavour.add_argument("episode", type=Path)
    flavour.add_argument("--cast", type=Path, default=DEFAULT_CAST)
    flavour.add_argument(
        "--require", action="store_true", help="a new script: both marks (his, folk) present"
    )
    voices = sub.add_parser("voices", help="voice every spoken line (cached per line)")
    voices.add_argument("episode", type=Path)
    voices.add_argument("--cast", type=Path, default=DEFAULT_CAST)
    voices.add_argument(
        "--lang",
        choices=["de", "ua"],
        action="append",
        help="only this language (repeatable); default both",
    )
    voices.add_argument("--out", type=Path, default=DEFAULT_OUT)
    timing = sub.add_parser("timing", help="lay out lines in frames: timeline-<lang>.json")
    timing.add_argument("episode", type=Path)
    timing.add_argument("--cast", type=Path, default=DEFAULT_CAST)
    timing.add_argument(
        "--lang",
        choices=["de", "ua"],
        action="append",
        help="only this language (repeatable); default both",
    )
    timing.add_argument("--out", type=Path, default=DEFAULT_OUT)
    render = sub.add_parser("render", help="Remotion: timeline-<lang>.json -> reel_<lang>.mp4")
    _episode_args(render)
    render.add_argument("--force", action="store_true", help="render even if nothing changed")
    check = sub.add_parser("check", help="check reel_<lang>.mp4 against the output contract")
    _episode_args(check)
    post = sub.add_parser("post", help="feed text from the post block: post_<lang>.txt")
    _episode_args(post)
    beats = sub.add_parser(
        "beats", help="the director's script/v1.1 per language: script-<lang>.json (T51)"
    )
    _episode_args(beats)
    screens = sub.add_parser(
        "screens", help="the drawn phone and monitor close-ups with the episode's text (T50)"
    )
    _episode_args(screens)
    drawn_assets = sub.add_parser(
        "assets", help="assembly's assets-<lang>.yaml for the director's plan-<lang>.json (T52)"
    )
    _episode_args(drawn_assets)
    drawn_assets.add_argument("--assembly", type=Path, help="assembly's clone (its movements)")
    build = sub.add_parser(
        "build", help="voices -> timing -> render (classic or drawn) -> post -> check"
    )
    _episode_args(build)
    build.add_argument("--force", action="store_true", help="render even if nothing changed")
    build.add_argument(
        "--style",
        choices=["classic", "drawn"],
        help="build in this look over characters/style.yaml (a drawn pilot, T44)",
    )
    handoff = sub.add_parser(
        "handoff", help="give the DE reel to postpilot: release reel/<episode> (contract v2)"
    )
    handoff.add_argument("episode", type=Path)
    handoff.add_argument("--cast", type=Path, default=DEFAULT_CAST)
    handoff.add_argument("--out", type=Path, default=DEFAULT_OUT)
    handoff.add_argument(
        "--release-at",
        required=True,
        help="ISO 8601 with offset, e.g. 2026-12-01T08:00:00+01:00 (Berlin), or now",
    )
    sub.add_parser("factory", help="run the factory bot (systemd user service, docs/factory.md)")
    sub.add_parser("stats", help="write stats/<video>.json (stats/v1.2) for the producer")
    repack = sub.add_parser(
        "repack", help="ask for a new YouTube title and description of a released Short (T41)"
    )
    repack.add_argument("episode", help="released episode, e.g. 005-kobyli-lehshe")
    what = repack.add_mutually_exclusive_group(required=True)
    what.add_argument("--brief", help="what the new title and description aim at (<= 300)")
    what.add_argument("--undo", type=int, metavar="N", help="put back what edit N replaced")
    repack.add_argument("--reason", required=True, help="the numbers the change rests on")
    reply = sub.add_parser(
        "reply", help="ask for his reply to a viewer's comment under a released Short (T42)"
    )
    reply.add_argument("episode", help="released episode, e.g. 005-kobyli-lehshe")
    reply.add_argument("--comment", required=True, help="top-level comment (thread) id")
    reply.add_argument("--said", required=True, help="the comment's text, as written")
    reply.add_argument("--reason", required=True, help="why it deserves an answer")
    clean = sub.add_parser("temp-clean", help="empty ~/Desktop/temp (weekly timer, F7.2)")
    clean.add_argument("--dir", type=Path, default=None, help="folder to empty")
    clean.add_argument("--dry-run", action="store_true", help="only list what would go")
    return parser


def _episode_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("episode", type=Path)
    p.add_argument("--cast", type=Path, default=DEFAULT_CAST)
    p.add_argument(
        "--lang",
        choices=["de", "ua"],
        action="append",
        help="only this language (repeatable); default both",
    )
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)


def _episode_dir(episode: Path, cast: Path, out: Path) -> Path | None:
    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return None
    return out / f"{ep.id}-{ep.slug}"


def cmd_render(
    episode: Path, cast: Path, langs: list[str] | None, out: Path, force: bool = False
) -> int:
    from beekeeper.render import RenderError, render, render_cover

    ep_dir = _episode_dir(episode, cast, out)
    if ep_dir is None:
        return 1
    _fallback_path(ep_dir).unlink(missing_ok=True)  # a classic reel is not a fallback
    for lang in langs or ["de", "ua"]:
        for step in (render, render_cover):
            try:
                path, rendered = step(ep_dir, lang, force=force)
            except RenderError as e:
                print(e, file=sys.stderr)
                return 1
            print(f"ok: {lang} {'rendered' if rendered else 'unchanged'} -> {path}")
    return 0


def cmd_post(episode: Path, cast: Path, langs: list[str] | None, out: Path) -> int:
    from beekeeper.post import write_post, write_threads

    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    for lang in langs or ["de", "ua"]:
        path = write_post(ep, out / f"{ep.id}-{ep.slug}", lang)
        print(f"ok: {lang} post -> {path}")
        if lang == "de":
            threads = write_threads(ep, out / f"{ep.id}-{ep.slug}")
            if threads:
                print(f"ok: de threads post -> {threads}")
    return 0


def cmd_handoff(episode: Path, cast: Path, out: Path, release_at: str) -> int:
    from datetime import datetime

    from beekeeper.factory.calendar import BERLIN
    from beekeeper.factory.handoff import HandoffError, hand_off, tag
    from beekeeper.factory.telegram import load_env

    ep_dir = _episode_dir(episode, cast, out)
    if ep_dir is None:
        return 1
    try:
        now = datetime.now(BERLIN).replace(microsecond=0)
        when = now if release_at == "now" else datetime.fromisoformat(release_at)
    except ValueError:
        print(f"--release-at {release_at!r}: not an ISO 8601 datetime", file=sys.stderr)
        return 1
    import logging

    log_file = Path("work/handoff") / f"{ep_dir.name}.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_file, encoding="utf-8")],
    )
    print(f"log: {log_file}")
    token = os.environ.get("POSTPILOT_DISPATCH_TOKEN") or load_env().get("POSTPILOT_DISPATCH_TOKEN")
    try:
        outcome = hand_off(ep_dir, when, now, token=token)
    except HandoffError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    print(f"ok: {tag(ep_dir.name)} {outcome}, release_at {when.isoformat()}")
    return 0


def cmd_check(episode: Path, cast: Path, langs: list[str] | None, out: Path) -> int:
    from beekeeper.check import check_cover, check_reel, summary
    from beekeeper.render import cover_path, reel_path

    ep_dir = _episode_dir(episode, cast, out)
    if ep_dir is None:
        return 1
    status = 0
    for lang in langs or ["de", "ua"]:
        reel = reel_path(ep_dir, lang)
        found, info = check_reel(reel)
        found += check_cover(cover_path(ep_dir, lang))
        if found:
            print("\n".join(found), file=sys.stderr)
            status = 1
        else:
            print(f"ok: {lang} {summary(info)} -> {reel}")
    return status


def cmd_build(
    episode: Path,
    cast: Path,
    langs: list[str] | None,
    out: Path,
    force: bool = False,
    style_flag: str | None = None,
) -> int:
    try:
        look = style.pick(Path.cwd(), style_flag)
    except style.StyleError as e:
        print(str(e), file=sys.stderr)
        return 1
    if look.name == "drawn":
        return cmd_build_drawn(episode, cast, langs, out, force, look)
    steps = (
        lambda: cmd_voices(episode, cast, langs, out),
        lambda: cmd_timing(episode, cast, langs, out),
        lambda: cmd_render(episode, cast, langs, out, force),
        lambda: cmd_post(episode, cast, langs, out),
        lambda: cmd_check(episode, cast, langs, out),
    )
    for step in steps:
        status = step()
        if status != 0:
            return status
    return 0


def _fallback_path(ep_dir: Path) -> Path:
    from beekeeper.render import FALLBACK_FILE

    return ep_dir / FALLBACK_FILE


def cmd_build_drawn(
    episode: Path,
    cast: Path,
    langs: list[str] | None,
    out: Path,
    force: bool,
    look: style.Style,
) -> int:
    """voices -> timing -> per language drawn (classic on failure) -> post -> check (T53)."""
    from beekeeper import drawn
    from beekeeper.render import RenderError, render, render_cover

    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    heroes = sorted({line.who for line in ep.lines if line.who})
    missing = style.missing_drawn_art(Path.cwd(), heroes)
    if missing:
        print(
            f"beekeeper build: style drawn ({look.source}) has no drawn art yet:",
            file=sys.stderr,
        )
        print("\n".join(f"  {m}" for m in missing), file=sys.stderr)
        return 1
    for step in (cmd_voices, cmd_timing):
        if (status := step(episode, cast, langs, out)) != 0:
            return status
    ep_dir = out / f"{ep.id}-{ep.slug}"
    _fallback_path(ep_dir).unlink(missing_ok=True)
    fallbacks = []
    for lang in langs or ["de", "ua"]:
        try:
            for done in drawn.build(ep, ep_dir, lang, force=force):
                print(f"ok: {lang} drawn {done}")
            continue
        except drawn.DrawnError as e:
            fallbacks.append(f"{lang}: {e}")
            print(f"beekeeper build: {lang} drawn failed, building classic: {e}", file=sys.stderr)
        try:
            for step in (render, render_cover):
                path, _ = step(ep_dir, lang, force=True)
                print(f"ok: {lang} classic -> {path}")
        except RenderError as e:
            print(e, file=sys.stderr)
            return 1
    if fallbacks:
        _fallback_path(ep_dir).write_text("\n".join(fallbacks) + "\n", encoding="utf-8")
    for step in (cmd_post, cmd_check):
        if (status := step(episode, cast, langs, out)) != 0:
            return status
    return 0


def cmd_voices(episode: Path, cast: Path, langs: list[str] | None, out: Path) -> int:
    from beekeeper.voices import voice_episode
    from beekeeper.voices.cast import load_voices

    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    out_dir = out / f"{ep.id}-{ep.slug}" / "voices"
    clips = voice_episode(
        ep, load_voices(cast), out_dir, root=Path.cwd(), langs=langs or ["de", "ua"]
    )
    new = sum(1 for c in clips if not c.cached)
    print(f"ok: {len(clips)} clips ({new} new, {len(clips) - new} cached) in {out_dir}")
    return 0


def cmd_timing(episode: Path, cast: Path, langs: list[str] | None, out: Path) -> int:
    from beekeeper import timing
    from beekeeper.sfx import write_sfx
    from beekeeper.voices.cast import load_voices

    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    try:
        levers = growth.load(Path.cwd())
    except growth.GrowthError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    ep_dir = out / f"{ep.id}-{ep.slug}"
    voices = load_voices(cast)
    target = timing.target_range(ep.extra.get("target_length"))
    try:
        sfx_audio = write_sfx(timing.sfx_names(ep), ep_dir)
    except KeyError as e:
        print(f"{episode}: {e.args[0]}", file=sys.stderr)
        return 1
    status = 0
    for lang in langs or ["de", "ua"]:
        try:
            clips = timing.load_clips(ep_dir / "voices", lang)
            timing.check_clips(ep, clips, lang, ep_dir / "voices", voices, Path.cwd())
        except timing.TimingError as e:
            print("\n".join(e.problems), file=sys.stderr)
            status = 1
            continue
        tl = timing.build_timeline(
            ep,
            clips,
            lang,
            voices_dir=ep_dir / "voices",
            sfx_audio=sfx_audio,
            cover_s=levers.cover_s,
            end_card_s=levers.end_card_s,
        )
        path = timing.write_timeline(tl, ep_dir)
        seconds = tl["duration"] / tl["fps"]
        note = ""
        if target and not target[0] <= seconds <= target[1]:
            note = f"  (target {target[0]:g}-{target[1]:g} s)"
        print(f"ok: {lang} {seconds:.1f} s, {tl['duration']} frames -> {path}{note}")
    return status


def cmd_beats(episode: Path, cast: Path, langs: list[str] | None, out: Path) -> int:
    from beekeeper import beats

    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    status = 0
    for lang in langs or ["de", "ua"]:
        try:
            path = beats.write(ep, out / f"{ep.id}-{ep.slug}", lang)
        except beats.BeatsError as e:
            print("\n".join(e.problems), file=sys.stderr)
            status = 1
            continue
        print(f"ok: {lang} -> {path}")
    return status


def cmd_screens(episode: Path, cast: Path, langs: list[str] | None, out: Path) -> int:
    from beekeeper import screens

    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    ep_dir = out / f"{ep.id}-{ep.slug}"
    for lang in langs or ["de", "ua"]:
        folders = screens.write(ep, ep_dir, lang)
        names = ", ".join(f.name for f in folders) or "no screens"
        print(f"ok: {lang} {names} -> {ep_dir / f'places-{lang}.yaml'}")
    return 0


def cmd_assets(
    episode: Path, cast: Path, langs: list[str] | None, out: Path, assembly: Path | None
) -> int:
    from beekeeper import assets

    ep_dir = _episode_dir(episode, cast, out)
    if ep_dir is None:
        return 1
    try:
        plays = assets.played(assembly or assets.ASSEMBLY)
    except assets.AssetsError as e:
        print("\n".join(e.problems), file=sys.stderr)
        return 1
    status = 0
    for lang in langs or ["de", "ua"]:
        try:
            built = assets.write(ep_dir, lang, plays)
        except assets.AssetsError as e:
            print("\n".join(e.problems), file=sys.stderr)
            status = 1
            continue
        for note in built.notes:
            print(f"note: {lang} {note}")
        print(f"ok: {lang} -> {built.path}")
    return status


def cmd_validate(episode: Path, cast: Path) -> int:
    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        for problem in e.problems:
            print(problem, file=sys.stderr)
        print(f"{len(e.problems)} problem(s)", file=sys.stderr)
        return 1
    except FileNotFoundError as e:
        print(f"{e.filename}: file not found", file=sys.stderr)
        return 1
    speech = sum(1 for line in ep.lines if line.who)
    print(f"ok: {ep.id} {ep.slug}, {len(ep.lines)} lines ({speech} spoken)")
    return 0


def cmd_growth(root: Path) -> int:
    found = growth.check(root)
    if found:
        for problem in found:
            print(problem, file=sys.stderr)
        print(f"{len(found)} problem(s)", file=sys.stderr)
        return 1
    levers = growth.load(root)
    days = ",".join(str(d) for d in levers.weekdays)
    print(
        f"ok: release {days} {levers.release:%H:%M}, length {levers.min_s:g}-{levers.max_s:g} s, "
        f"briefs {sum(1 for v in levers.briefs.values() if v.strip())}"
    )
    return 0


def cmd_flavour(episode: Path, cast: Path, require: bool) -> int:
    from beekeeper.factory import flavour

    try:
        ep = load_episode(episode, load_cast(cast))
    except EpisodeError as e:
        for problem in e.problems:
            print(problem, file=sys.stderr)
        return 1
    rules = flavour.load_rules()
    found = flavour.check(ep, flavour.load_folk(), rules, require=require)
    for problem in found:
        print(problem, file=sys.stderr)
    if found:
        print(f"{len(found)} problem(s)", file=sys.stderr)
        return 1
    print(f"ok: {ep.id} {ep.slug}, {flavour.summary(ep, rules)}")
    return 0


def cmd_stats() -> int:
    from beekeeper.stats import StatsError, YouTube, export

    root = Path.cwd()
    try:
        result = export(YouTube(root), root)
    except StatsError as e:
        print(f"stats: {e}", file=sys.stderr)
        return 1
    for video in result.written:
        print(f"wrote: stats/{video}.json")
    for episode, reason in result.skipped.items():
        print(f"skipped: {episode}: {reason}")
    return 0


def cmd_temp_clean(folder: Path | None, dry_run: bool) -> int:
    from beekeeper.tempclean import TEMP, clean

    folder = folder or TEMP
    gone = clean(folder, dry_run=dry_run)
    verb = "would delete" if dry_run else "deleted"
    for path in gone:
        print(f"{verb}: {path}")
    print(f"{folder}: {verb} {len(gone)} item(s)")
    return 0


def cmd_reply(episode: str, comment: str, said: str, reason: str) -> int:
    """Only the request; the factory's worker writes, asks him and releases (T42)."""
    from datetime import UTC, datetime

    from beekeeper.factory import reply

    try:
        asked = reply.ask(
            Path("."),
            episode,
            comment=comment,
            said=said,
            reason=reason,
            today=datetime.now(UTC).date(),
        )
    except reply.ReplyError as e:
        print(f"beekeeper reply: {e}", file=sys.stderr)
        return 1
    print(asked.release_tag)
    return 0


def cmd_repack(episode: str, brief: str | None, undo: int | None, reason: str) -> int:
    """Only the request; the factory's worker writes, asks him and releases (T41)."""
    from beekeeper.factory import repack

    try:
        if undo:
            edit = repack.undo(Path("."), episode, undo, reason=reason)
        else:
            edit = repack.ask(Path("."), episode, brief=brief or "", reason=reason)
    except repack.RepackError as e:
        print(f"beekeeper repack: {e}", file=sys.stderr)
        return 1
    print(edit.release_tag)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return cmd_validate(args.episode, args.cast)
    if args.command == "growth":
        return cmd_growth(args.root)
    if args.command == "flavour":
        return cmd_flavour(args.episode, args.cast, args.require)
    if args.command == "voices":
        return cmd_voices(args.episode, args.cast, args.lang, args.out)
    if args.command == "timing":
        return cmd_timing(args.episode, args.cast, args.lang, args.out)
    if args.command == "render":
        return cmd_render(args.episode, args.cast, args.lang, args.out, args.force)
    if args.command == "check":
        return cmd_check(args.episode, args.cast, args.lang, args.out)
    if args.command == "post":
        return cmd_post(args.episode, args.cast, args.lang, args.out)
    if args.command == "assets":
        return cmd_assets(args.episode, args.cast, args.lang, args.out, args.assembly)
    if args.command == "screens":
        return cmd_screens(args.episode, args.cast, args.lang, args.out)
    if args.command == "beats":
        return cmd_beats(args.episode, args.cast, args.lang, args.out)
    if args.command == "build":
        return cmd_build(args.episode, args.cast, args.lang, args.out, args.force, args.style)
    if args.command == "handoff":
        return cmd_handoff(args.episode, args.cast, args.out, args.release_at)
    if args.command == "stats":
        return cmd_stats()
    if args.command == "reply":
        return cmd_reply(args.episode, args.comment, args.said, args.reason)
    if args.command == "repack":
        return cmd_repack(args.episode, args.brief, args.undo, args.reason)
    if args.command == "factory":
        from beekeeper.factory.service import main as factory_main

        return factory_main()
    if args.command == "temp-clean":
        return cmd_temp_clean(args.dir, args.dry_run)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
