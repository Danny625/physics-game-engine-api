from __future__ import annotations

from typing import Optional
from functools import partial

import pygame

from angrybirds.constants import (
    ACCENT_GOLD,
    ASSET_DIR,
    BUTTON_FILL,
    DARK_TEXT,
    FLOOR_GREEN,
    FPS,
    FLOOR_Y,
    GRID_LINE,
    INIT_BIRD_X,
    INIT_BIRD_Y,
    PANEL_DARK,
    PANEL_FILL,
    PANEL_SOFT,
    PALETTE_CENTERS,
    SPRITE_SIZES,
    SPRITE_PATHS,
    TEXT_MUTED,
    TILE_SIZE,
    TRAJECTORY_BLUE,
    WHITE,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from angrybirds.engine import GameEngine
from angrybirds.levels import level_from_dict
from angrybirds.scores import Library, layout
from angrybirds.community import Run, Worker

# Sprite, label and corresponding engine menu or item key.
PALETTE = {
    "main": [
        ("bird_red", "Birds", "birds"),
        ("pig", "Pigs", "pigs"),
        ("box_wood", "Blocks", "blocks"),
    ],
    "birds": [
        ("bird_" + name, name.title(), name)
        for name in ("red", "yellow", "blue", "eagle")
    ],
    "pigs": [("pig", "Pig", "pig1")],
    "blocks": [
        ("box_wood", "Boxes", "boxes"),
        ("wheel_wood", "Wheels", "wheels"),
        ("column_wood", "Columns", "columns"),
    ],
    "boxes": [("box_wood", "Wood", "wood_box"), ("box_stone", "Stone", "stone_box")],
    "columns": [
        ("column_wood", "Wood", "wood_column"),
        ("column_stone", "Stone", "stone_column"),
    ],
    "wheels": [
        ("wheel_wood", "Wood", "wood_wheel"),
        ("wheel_stone", "Stone", "stone_wheel"),
    ],
}

PAGE_SIZE = 5
GREEN = (32, 122, 82)
RED = (174, 58, 63)


class PygameClient:
    def __init__(self, library=None) -> None:
        pygame.init()
        pygame.display.set_caption("Angry Birds - Physics Sandbox")
        width, height = pygame.display.get_desktop_sizes()[0]
        small = width < WINDOW_WIDTH or height < WINDOW_HEIGHT + 50
        flags = (
            pygame.SCALED | pygame.RESIZABLE
            if small and pygame.display.get_driver() != "dummy"
            else 0
        )
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT), flags)
        self.button_font = pygame.font.SysFont("arial", 21, bold=True)
        self.clock = pygame.time.Clock()
        self.micro_font = pygame.font.SysFont("arial", 18)
        self.tiny_font = pygame.font.SysFont("arial", 20)
        self.small_font = pygame.font.SysFont("arial", 24)
        self.medium_font = pygame.font.SysFont("arial", 34, bold=True)
        self.large_font = pygame.font.SysFont("arial", 52, bold=True)
        self.hero_font = pygame.font.SysFont("arial", 28, bold=True)
        self.library = library or Library()
        self.engine = GameEngine(self.library.levels(False))
        self.worker = Worker()
        self.player = self.library.player_name()
        self.name_input = ""
        self.rows = []
        self.community_rows = []
        self.more = False
        self.page = 0
        self.draft = None
        self.attempt = None
        self.finished = False
        self.assets = self._load_assets()
        self.buttons = []
        self.origin = ("home", 0)
        self.draft_name = ""
        self.running = True
        self.status_message = ""
        self._leave()

    def _load_assets(self) -> dict[str, pygame.Surface]:
        assets: dict[str, pygame.Surface] = {}
        for key, relative_path in SPRITE_PATHS.items():
            path = ASSET_DIR / relative_path
            if path.exists():
                assets[key] = pygame.image.load(str(path)).convert_alpha()

        if "bird_blue" not in assets:
            base_bird = assets.get("bird_yellow") or assets.get("bird_red")
            if base_bird is not None:
                assets["bird_blue"] = self._build_blue_bird_surface(base_bird)

        for key, size in SPRITE_SIZES.items():
            if key in assets:
                assets[key] = pygame.transform.smoothscale(assets[key], size)

        if "background" in assets:
            assets["background"] = pygame.transform.smoothscale(
                assets["background"], (WINDOW_WIDTH, WINDOW_HEIGHT)
            )
        if "title" in assets:
            assets["title"] = pygame.transform.smoothscale(assets["title"], (670, 225))
        if "home_button" in assets:
            assets["home_button"] = pygame.transform.smoothscale(
                assets["home_button"], (60, 60)
            )
        if "back_button" in assets:
            assets["back_button"] = pygame.transform.smoothscale(
                assets["back_button"], (60, 60)
            )
        return assets

    def _build_blue_bird_surface(self, surface: pygame.Surface) -> pygame.Surface:
        blue_surface = surface.copy()
        tint = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        tint.fill((70, 95, 255, 255))
        blue_surface.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        brighten = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        brighten.fill((35, 45, 125, 0))
        blue_surface.blit(brighten, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        return blue_surface

    def run(self) -> None:
        while self.running:
            self._handle_events()
            if not self.running:
                self._leave()
                break
            self.worker.poll()
            if not self.dialog and (
                self.mode == "level"
                or (self.mode == "builder" and self.engine.state.builder_playing)
            ):
                self.engine.tick()
                self._record_completed_score()
            if self.status_message_frames > 0:
                self.status_message_frames -= 1
            self._draw()
            pygame.display.flip()
            self.clock.tick(FPS)
        pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self.buttons.clear()
                self._handle_keydown(event)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._handle_mouse_down(*event.pos)
            elif event.type == pygame.MOUSEMOTION:
                self._handle_mouse_motion(*event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self._handle_mouse_up(*event.pos)

    def _leave(self):
        self.worker.cancel()
        self.mode = "home"
        self.attempt = None
        self.dialog = None
        self.status_message_frames = 0

    def _back(self):
        if self.dialog:
            self.dialog = None
        elif self.mode == "builder" and self.engine.state.builder_playing:
            self.engine.restore_builder_editor()
        elif self.mode == "builder" and self._dirty():
            self.dialog = "discard"
        elif self.mode == "load":
            self.mode = "builder"
        elif self.mode in (
            "level",
            "builder",
            "starting",
            "board",
            "published",
            "publishing",
        ):
            self._return_to_list()
        else:
            self._leave()

    def _return_to_list(self):
        mode, page = self.origin
        self._leave()
        if mode == "board":
            self.mode = "board"
            self.origin = ("community", page)
        elif mode == "community":
            self.mode = "community"
            self.page = page
            self._listed(self.community_rows)
        elif mode in ("personal", "story"):
            self._browse(mode, page)

    def _start_level(self, key):
        self.origin = (self.mode, 0)
        self._play(self.engine.levels[key], Run("local", key))

    def _play(self, level, attempt):
        self._leave()
        self.active_level = level
        self.engine.play(level)
        self.mode = "level"
        self.attempt = attempt
        self.finished = False

    def _replay(self):
        if self.mode == "builder":
            self.engine.restart_builder_play()
        elif self.attempt.mode == "community":
            self._ranked(self.attempt.key)
        else:
            self._play(self.active_level, self.attempt)

    def _ranked(self, key):
        if self.mode == "board":
            self.origin = ("board", self.page)
        elif self.mode != "level" or self.origin[0] != "board":
            self.origin = ("community", self.page)
        self._leave()
        self.mode = "starting"

        def ready(data):
            identity = str(data["id"])
            level = level_from_dict(
                dict(data["layout"], id=identity, name=data["name"])
            )
            self._play(level, Run("community", identity, data["token"]))

        self.worker.send(f"/levels/{key}/sessions", {"player": self.player}, ready)

    def _board(self, row):
        self.origin = ("community", self.page)
        self._leave()
        self.mode = "board"
        self.selected = row
        self.rows = []
        self.worker.send(f"/leaderboard/{row['id']}?limit=8", None, self._listed)

    def _browse(self, mode, page=0):
        if mode != "load":
            self._leave()
        self.dialog = None
        self.mode = mode
        self.page = max(0, page)
        self.rows = []
        self.more = False
        start = self.page * PAGE_SIZE
        if mode == "community":
            self.worker.send(
                f"/levels?limit={PAGE_SIZE+1}&offset={start}", None, self._listed
            )
        else:
            levels = self.engine.levels if mode == "story" else self.library.levels()
            self.page = min(self.page, max(0, (len(levels) - 1) // PAGE_SIZE))
            self._listed(list(levels.values())[self.page * PAGE_SIZE :])

    def _listed(self, rows):
        if self.mode == "community":
            self.community_rows = rows
        self.more = len(rows) > PAGE_SIZE
        self.rows = rows if self.mode == "board" else rows[:PAGE_SIZE]

    def _select(self, row, action):
        self.dialog = None
        self.selected = row
        if action == "delete":
            self.dialog = "delete"
        elif action == "edit":
            if self.mode == "load" and self._dirty():
                self.dialog = "load_confirm"
            else:
                self._start_builder(row)
        elif action == "publish":
            self.dialog = "confirm"
        elif action == "board":
            self._board(row)
        elif self.mode == "story":
            self._start_level(row.level_id)
        elif self.mode == "community":
            self._ranked(str(row["id"]))
        else:
            if not row.birds or not row.pigs:
                self.dialog = "incomplete"
                return
            self.origin = ("personal", self.page)
            self._play(row, Run("local", row.level_id))

    def _delete(self):
        self.library.delete(self.selected.level_id)
        if self.draft == self.selected.level_id:
            self.draft = None
            self.draft_name = ""
        self._browse(self.mode, self.page)

    def _publish(self):
        level = self.selected
        if not level.birds or not level.pigs:
            self.dialog = "incomplete"
            return
        self.origin = ("personal", self.page)
        self._leave()
        self.mode = "publishing"

        def published(data):
            self.mode = "published"
            self.published_id = data["id"]

        self.worker.send(
            "/levels",
            {"name": level.name, "author": self.player, "layout": layout(level)},
            published,
        )

    def _start_builder(self, level=None):
        if self.mode != "load":
            self.origin = (self.mode, self.page)
        self._leave()
        self.engine.start_builder()
        self.draft = None
        if level:
            self.draft = level.level_id
            self.engine.edit(level)
        self.saved = level is not None
        self.draft_name = level.name if level else ""
        self.baseline = layout(self.engine.export_builder_level())
        self.mode = "builder"
        self.attempt = Run("playtest", "builder")

    def _dirty(self):
        return layout(self.engine.export_builder_level()) != self.baseline

    def _playtest(self):
        state = self.engine.state
        if not state.birds_waiting or not state.pigs:
            self._set_status_message("Add a bird and a pig to playtest.")
            return
        self.status_message_frames = 0
        self.engine.begin_builder_play()

    def _open_save_dialog(self, mode="new"):
        levels = self.library.levels()
        self.dialog = "save"
        self.save_dialog_mode = mode
        if self.draft in levels:
            self.save_dialog_text = levels[self.draft].name
        else:
            names = {level.name for level in levels.values()}
            number = len(levels) + 1
            while f"Builder Level {number:02d}" in names:
                number += 1
            self.save_dialog_text = f"Builder Level {number:02d}"
        self.replace_text = True

    def _commit_save_dialog(self, mode=None):
        name = self.save_dialog_text.strip() or "Untitled Builder Level"
        level = self.engine.export_builder_level(name=name)
        replace = (mode or self.save_dialog_mode) == "replace"
        self.draft = self.library.save(level, self.draft if replace else None)
        self.draft_name = name
        self.saved = True
        self.baseline = layout(level)
        if self.origin[0] == "personal":
            self.origin = (
                "personal",
                list(self.library.levels()).index(self.draft) // PAGE_SIZE,
            )
        self.dialog = None
        self.status_message_frames = 0

    def _my_levels(self):
        self._browse(
            "personal", list(self.library.levels()).index(self.draft) // PAGE_SIZE
        )

    def _rename(self):
        self.dialog = "name"
        self.name_input = self.player
        self.replace_text = True

    def _apply_name(self):
        if self.name_input.strip():
            self.player = self.name_input.strip()
            self.library.set_player_name(self.player)
            self.dialog = None

    def _retry(self):
        if self.worker.failed:
            self.worker.send(*self.worker.failed)

    def _type(self, event):
        naming = self.dialog == "name"
        field = "name_input" if naming else "save_dialog_text"
        text = getattr(self, field)
        if event.key == pygame.K_RETURN:
            if naming:
                self._apply_name()
            else:
                self._commit_save_dialog()
            return
        if event.key == pygame.K_BACKSPACE:
            text = "" if self.replace_text else text[:-1]
        elif event.unicode and event.unicode.isprintable():
            if self.replace_text:
                text = ""
            if len(text) < (20 if naming else 28):
                text += event.unicode
        else:
            return
        self.replace_text = False
        setattr(self, field, text)

    def _handle_keydown(self, event):
        key = event.key
        if key == pygame.K_ESCAPE:
            if self.mode == "home" and not self.dialog:
                self.running = False
            else:
                self._back()
            return
        if self.dialog:
            if self.dialog in ("save", "name"):
                self._type(event)
            elif self.dialog == "help" and key == pygame.K_h:
                self._back()
            elif self.dialog == "confirm" and key == pygame.K_RETURN:
                self._publish()
            elif self.dialog == "details":
                if key == pygame.K_RETURN:
                    self._select(self.selected, "play")
                elif key == pygame.K_p and self.mode == "personal":
                    self._select(self.selected, "publish")
                elif key == pygame.K_l and self.mode == "community":
                    self._board(self.selected)
            return
        if key == pygame.K_t and self.worker.failed:
            self._retry()
            return
        index = key - pygame.K_1
        if self.mode == "home":
            if 0 <= index < len(self.engine.levels):
                self._start_level(sorted(self.engine.levels)[index])
            elif key == pygame.K_m:
                self._browse("personal")
            elif key == pygame.K_c:
                self._browse("community")
            elif key == pygame.K_b:
                self._start_builder()
            elif key == pygame.K_n:
                self._rename()
        elif self.mode in ("personal", "community", "story", "load"):
            if key == pygame.K_LEFT and self.page:
                self._browse(self.mode, self.page - 1)
            elif key == pygame.K_RIGHT and self.more:
                self._browse(self.mode, self.page + 1)
            elif self.mode == "load" and key == pygame.K_l:
                self._back()
            elif 0 <= index < len(self.rows):
                self.selected = self.rows[index]
                if self.mode == "load":
                    self._select(self.selected, "edit")
                elif self.mode == "story":
                    self._select(self.selected, "play")
                else:
                    self.dialog = "details"
        elif self.mode in ("level", "builder"):
            if key == pygame.K_h:
                self.dialog = "help"
            elif self.mode == "builder" and not self.engine.state.builder_playing:
                if key == pygame.K_p:
                    self._playtest()
                elif key == pygame.K_s:
                    self._open_save_dialog()
                elif key == pygame.K_l:
                    self._browse("load")
            elif key == pygame.K_SPACE:
                self.engine.activate_ability()
            elif key == pygame.K_r:
                self._replay()
            elif key == pygame.K_e and self.mode == "builder":
                self._back()

    def _handle_mouse_down(self, mouse_x, mouse_y):
        # Hit regions are registered alongside their labels as each screen draws.
        if self.mode == "builder":
            self.engine.set_builder_mouse(mouse_x, mouse_y)
        for label, rect, action in self.buttons:
            if rect.collidepoint(mouse_x, mouse_y):
                self.buttons.clear()
                if action:
                    action()
                    if self.mode == "builder" and not self.engine.state.builder_playing:
                        self.saved = not self._dirty()
                return
        if self.dialog or self.mode not in ("level", "builder"):
            return
        state = self.engine.state
        if state.won or state.lost:
            return
        if self.mode == "builder" and not state.builder_playing:
            return
        if state.flying:
            self.engine.activate_ability()
        else:
            self.engine.begin_drag(mouse_x, mouse_y)

    def _record_completed_score(self) -> None:
        state = self.engine.state
        run = self.attempt
        if self.mode != "level" or not state.won or self.finished:
            return
        self.finished = True
        score = max(0, state.score)
        if run.mode == "community":
            self.worker.send(
                "/scores",
                {"token": run.token, "score": score},
                lambda result: self._set_status_message(
                    "Top 8 run!" if result.get("ranked", True) else "Outside the top 8",
                    frames=600,
                ),
            )
        elif run.mode == "local" and self.library.record(run.key, score):
            self._set_status_message(f"New best for {state.level_name}: {score}")

    def _handle_mouse_motion(self, mouse_x: int, mouse_y: int) -> None:
        if self.dialog:
            return
        if self.mode == "level":
            if self.engine.state.dragging:
                self.engine.update_drag(mouse_x, mouse_y)
            return

        if self.mode == "builder":
            self.engine.set_builder_mouse(mouse_x, mouse_y)
            if self.engine.state.builder_playing and self.engine.state.dragging:
                self.engine.update_drag(mouse_x, mouse_y)

    def _handle_mouse_up(self, mouse_x: int, mouse_y: int) -> None:
        if self.dialog:
            return
        if self.mode == "level":
            self.engine.release_bird()
            return

        if self.mode == "builder":
            if self.engine.state.builder_playing:
                self.engine.release_bird()
            elif self.engine.state.dragging_palette_item:
                if not self.engine.place_builder_item(
                    self.engine.state.dragging_palette_item, mouse_x, mouse_y
                ):
                    self._set_status_message("Place items above the grass.")
                self.engine.finish_palette_drag()
                self.saved = not self._dirty()

    def _panel(self, rect, color=PANEL_DARK):
        rect = pygame.Rect(rect)
        pygame.draw.rect(self.screen, (28, 42, 68), rect.move(0, 5), border_radius=24)
        pygame.draw.rect(self.screen, color, rect, border_radius=24)
        pygame.draw.rect(self.screen, WHITE, rect, 2, border_radius=24)

    def _button(self, label, rect, action, color=BUTTON_FILL):
        rect = pygame.Rect(rect)
        self.buttons.append((label, rect, action))
        hover = action and rect.collidepoint(pygame.mouse.get_pos())
        if not action:
            color = (173, 185, 201)
        elif hover:
            color = pygame.Color(*color).lerp(WHITE, 0.15)
        pygame.draw.rect(self.screen, color, rect, border_radius=12)
        if hover:
            pygame.draw.rect(
                self.screen,
                PANEL_DARK if color[0] > 225 else WHITE,
                rect,
                2,
                border_radius=12,
            )
        ink = PANEL_DARK if color[0] > 220 or not action else WHITE
        self._blit_text(label, self.button_font, ink, rect.center)

    def _fit(self, text, width, font):
        if font.size(text)[0] <= width:
            return text
        while text and font.size(text + "...")[0] > width:
            text = text[:-1]
        return text + "..."

    def _draw(self):
        self.buttons.clear()
        if "background" in self.assets:
            self.screen.blit(self.assets["background"], (0, 0))
        else:
            self.screen.fill(PANEL_FILL)
        if self.mode == "home":
            self._draw_home()
        elif self.mode in ("level", "builder"):
            self._draw_game()
        elif self.worker.pending or self.worker.failed:
            self._draw_request()
        elif self.mode == "published":
            self._message(
                "Published!",
                f"{self.selected.name}   ·   Public level #{self.published_id}",
                [
                    ("My Levels", self._back),
                    ("Community", partial(self._browse, "community"), ACCENT_GOLD),
                ],
            )
        elif self.mode == "board":
            self._draw_board()
        else:
            self._draw_browser()
        if self.dialog:
            self._draw_dialog()

    def _draw_home(self):
        self._draw_sprite("title", 750, 172)
        self._panel((244, 310, 1012, 438))
        entries = [
            (
                "Play",
                "Five built-in levels",
                "bird_red",
                partial(self._browse, "story"),
            ),
            ("Level Builder", "Create a new level", "box_wood", self._start_builder),
            (
                "My Levels",
                "Play, edit or publish",
                "bird_blue",
                partial(self._browse, "personal"),
            ),
            (
                "Community",
                "Ranked play and scores",
                "pig",
                partial(self._browse, "community"),
            ),
        ]
        for i, (label, detail, sprite, action) in enumerate(entries):
            x, y = 276 + (i % 2) * 484, 342 + (i // 2) * 148
            r = pygame.Rect(x, y, 464, 128)
            self.buttons.append((label, r, action))
            hover = r.collidepoint(pygame.mouse.get_pos())
            fill = ACCENT_GOLD if i == 0 else PANEL_SOFT
            if hover:
                fill = (255, 221, 126) if i == 0 else PANEL_FILL
            pygame.draw.rect(self.screen, fill, r, border_radius=18)
            self._draw_scaled_sprite(sprite, (x + 66, y + 64), (82, 82))
            self._blit_text_left(label, self.medium_font, PANEL_DARK, (x + 126, y + 23))
            self._blit_text_left(detail, self.small_font, PANEL_DARK, (x + 126, y + 70))
        self._button("How to play", (276, 650, 185, 62), partial(self._open, "help"))
        self._blit_text(
            self._fit(f"Playing as {self.player}", 450, self.small_font),
            self.small_font,
            WHITE,
            (750, 681),
        )
        self._button("Change name", (1014, 650, 210, 62), self._rename)

    def _clear_field(self):
        self.engine.clear_builder_world()
        self.dialog = None

    def _open(self, dialog):
        self.dialog = dialog

    def _draw_browser(self):
        mode = self.mode
        title = {
            "personal": "My Levels",
            "community": "Community",
            "story": "Play",
            "load": "Load a draft",
        }[mode]
        # Center shorter lists without leaving a full page of blank rows.
        shift = 53 * (PAGE_SIZE - len(self.rows)) if self.rows else 72
        self._panel((128, 54 + shift, 1244, 792 - 2 * shift))
        self._button("Back", (164, 86 + shift, 126, 54), self._back)
        self._blit_text(title, self.large_font, ACCENT_GOLD, (750, 112 + shift))
        if mode == "personal" and self.rows:
            self._button(
                "New level",
                (1154, 86 + shift, 180, 54),
                self._start_builder,
                ACCENT_GOLD,
            )
        elif mode == "community":
            self._button("Change name", (1140, 86 + shift, 194, 54), self._rename)
        subtitle = {
            "personal": "Saved on this device   ·   Publish a copy to share it",
            "community": f"Playing as {self.player}   ·   Top 8 runs per level",
            "story": "Choose a level   ·   Beat your personal best",
            "load": "Open a saved level in the editor",
        }[mode]
        self._blit_text(subtitle, self.small_font, PANEL_FILL, (750, 174 + shift))
        if not self.rows:
            online = mode == "community"
            self._draw_scaled_sprite(
                "pig" if online else "box_wood", (750, 345), (104, 104)
            )
            self._blit_text(
                "No published levels yet" if online else "No saved levels yet",
                self.medium_font,
                WHITE,
                (750, 460),
            )
            hint = (
                "Publish a saved draft from My Levels."
                if online
                else "Build a layout and choose Save to keep it here."
            )
            self._blit_text(hint, self.small_font, PANEL_FILL, (750, 514))
            if mode == "load":
                label, action = "Back to editor", self._back
            elif online:
                label, action = "Refresh", partial(self._browse, "community")
            else:
                label, action = "Level Builder", self._start_builder
            self._button(label, (625, 570, 250, 60), action, ACCENT_GOLD)
        for i, row in enumerate(self.rows):
            y = 214 + shift + i * 106
            rect = pygame.Rect(164, y, 1172, 94)
            pygame.draw.rect(self.screen, PANEL_SOFT, rect, border_radius=16)
            if mode == "community":
                title = row["name"]
                details = f"By {row['author']}    ·    #{row['id']}"
                actions = [("Leaderboard", "board"), ("Play ranked", "play")]
                badge = str(self.page * PAGE_SIZE + i + 1)
            else:
                title = row.name
                details = f"{len(row.birds)} bird{'s' if len(row.birds)!=1 else ''}    ·    {len(row.pigs)} pig{'s' if len(row.pigs)!=1 else ''}    ·    Best {self.library.best(row.level_id):,}"
                badge = str(self.page * PAGE_SIZE + i + 1)
                if mode == "story":
                    actions = [("Play", "play")]
                elif mode == "load":
                    actions = [("Delete", "delete"), ("Load", "edit")]
                else:
                    actions = [
                        ("Delete", "delete"),
                        ("Publish", "publish"),
                        ("Edit", "edit"),
                        ("Play", "play"),
                    ]
            pygame.draw.circle(self.screen, PANEL_FILL, (220, y + 47), 32)
            self._blit_text(badge, self.hero_font, PANEL_DARK, (220, y + 47))
            self._blit_text_left(
                self._fit(title, 430 if mode == "personal" else 650, self.hero_font),
                self.hero_font,
                PANEL_DARK,
                (275, y + 10),
            )
            self._blit_text_left(
                self._fit(details, 435, self.tiny_font),
                self.tiny_font,
                TEXT_MUTED,
                (275, y + 53),
            )
            x = 1314
            for label, action in reversed(actions):
                width = 186 if mode == "community" else 134
                x -= width
                color = {
                    "play": GREEN,
                    "edit": BUTTON_FILL,
                    "delete": RED,
                    "publish": ACCENT_GOLD,
                }.get(action, BUTTON_FILL)
                self._button(
                    label,
                    (x, y + 20, width, 54),
                    partial(self._select, row, action),
                    color,
                )
                x -= 12
        if self.page or self.more:
            self._button(
                "Previous",
                (164, 762 - shift, 154, 52),
                partial(self._browse, mode, self.page - 1) if self.page else None,
            )
            self._blit_text(
                f"Page {self.page+1}", self.small_font, WHITE, (750, 788 - shift)
            )
            self._button(
                "Next",
                (1182, 762 - shift, 154, 52),
                partial(self._browse, mode, self.page + 1) if self.more else None,
            )
        elif self.rows:
            hint = {
                "story": "Drag back to aim. Release to launch.",
                "personal": "Editing a draft never changes a published copy.",
                "load": "Your original stays saved until you replace it.",
                "community": "Display names are public and unverified.",
            }[mode]
            self._blit_text(hint, self.tiny_font, PANEL_FILL, (750, 787 - shift))

    def _draw_board(self):
        shift = 28 * (8 - max(3, len(self.rows)))
        self._panel((295, 74 + shift, 910, 752 - 2 * shift))
        self._button("Back", (332, 107 + shift, 125, 54), self._back)
        self._blit_text(
            "Leaderboard", self.medium_font, ACCENT_GOLD, (750, 134 + shift)
        )
        self._blit_text(
            self._fit(self.selected["name"], 800, self.hero_font),
            self.hero_font,
            WHITE,
            (750, 200 + shift),
        )
        if not self.rows:
            self._blit_text(
                "No scores yet. Be the first to finish!",
                self.small_font,
                PANEL_FILL,
                (750, 446),
            )
        for i, row in enumerate(self.rows):
            y = 254 + shift + i * 56
            pygame.draw.rect(
                self.screen,
                ACCENT_GOLD if i == 0 else PANEL_SOFT,
                (356, y, 788, 48),
                border_radius=10,
            )
            self._blit_text(
                str(row["rank"]), self.button_font, PANEL_DARK, (400, y + 24)
            )
            self._blit_text_left(
                self._fit(row["player"], 472, self.small_font),
                self.small_font,
                PANEL_DARK,
                (462, y + 10),
            )
            self._blit_text(
                f"{row['score']:,}", self.button_font, PANEL_DARK, (1050, y + 24)
            )
        self._button(
            "Play ranked",
            (619, 732 - shift, 262, 58),
            partial(self._ranked, str(self.selected["id"])),
            GREEN,
        )

    def _actions(self, actions, y):
        width = 210
        x = 750 - (len(actions) * (width + 16) - 16) // 2
        for label, action, *colors in actions:
            self._button(label, (x, y, width, 56), action, *colors)
            x += width + 16

    def _message(self, title, detail, actions):
        self._panel((275, 266, 950, 368))
        self._blit_text(
            self._fit(title, 870, self.medium_font),
            self.medium_font,
            ACCENT_GOLD,
            (750, 350),
        )
        self._blit_text(
            self._fit(detail, 880, self.small_font), self.small_font, WHITE, (750, 438)
        )
        self._actions(actions, 526)

    def _draw_request(self):
        if self.worker.failed:
            self._message(
                (
                    "Could not publish"
                    if self.mode == "publishing"
                    else "Connection problem"
                ),
                self.worker.message,
                [("Back", self._back), ("Retry", self._retry, ACCENT_GOLD)],
            )
            return
        text = {
            "starting": "Starting ranked play",
            "publishing": "Publishing level",
            "board": "Loading scores",
            "community": "Opening Community",
        }[self.mode]
        hint = "The server may take a minute to wake up."
        if self.mode == "publishing":
            hint = "Leaving this screen will not stop a publication already sent."
        self._message(
            text,
            hint,
            [("Cancel" if self.mode != "publishing" else "Back", self._back)],
        )
        for i in range(5):
            active = pygame.time.get_ticks() // 160 % 5 == i
            pygame.draw.circle(
                self.screen,
                ACCENT_GOLD if active else BUTTON_FILL,
                (682 + 34 * i, 494),
                8,
            )

    def _shade(self):
        self.buttons.clear()
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((11, 22, 44, 158))
        self.screen.blit(overlay, (0, 0))

    def _draw_dialog(self):
        self._shade()
        cancel = ("Cancel", self._back)
        if self.dialog in ("save", "name"):
            saving = self.dialog == "save"
            self._panel((308, 216, 884, 468))
            self._blit_text(
                "Save level" if saving else "Display name",
                self.medium_font,
                ACCENT_GOLD,
                (750, 292),
            )
            hint = (
                "Type a title or keep the suggested name."
                if saving
                else "This name appears on published levels and scores."
            )
            self._blit_text(hint, self.small_font, PANEL_FILL, (750, 353))
            pygame.draw.rect(self.screen, WHITE, (380, 392, 740, 74), border_radius=12)
            value = self.save_dialog_text if saving else self.name_input
            input_font = (
                self.hero_font
                if self.hero_font.size(value)[0] <= 686
                else self.small_font
            )
            if not self.replace_text and pygame.time.get_ticks() % 1000 < 600:
                x = 405 + min(input_font.size(value)[0], 686)
                pygame.draw.line(self.screen, PANEL_DARK, (x, 411), (x, 447), 2)
            if self.replace_text:
                pygame.draw.rect(
                    self.screen,
                    PANEL_FILL,
                    (397, 407, min(700, input_font.size(value)[0] + 12), 44),
                    border_radius=4,
                )
            self._blit_text_left(
                self._fit(value, 686, input_font),
                input_font,
                PANEL_DARK,
                (403, 413),
            )
            actions = [cancel]
            if saving:
                actions.append(
                    ("Save new", partial(self._commit_save_dialog, "new"), GREEN)
                )
                if self.draft:
                    actions.append(
                        (
                            "Replace",
                            partial(self._commit_save_dialog, "replace"),
                            ACCENT_GOLD,
                        )
                    )
                    self._blit_text(
                        "Replacing a changed layout resets its personal best.",
                        self.tiny_font,
                        PANEL_FILL,
                        (750, 511),
                    )
            else:
                actions.append(
                    ("Done", self._apply_name if value.strip() else None, GREEN)
                )
            self._actions(actions, 568)
        elif self.dialog == "clear_field":
            self._message(
                "Clear the field?",
                "Remove all blocks and pigs. Your bird queue stays.",
                [cancel, ("Clear field", self._clear_field, RED)],
            )
        elif self.dialog == "delete":
            self._message(
                "Delete this draft?",
                f"{self.selected.name} and its personal best will be removed.",
                [cancel, ("Delete", self._delete, RED)],
            )
        elif self.dialog == "confirm":
            level = self.selected
            self._panel((290, 234, 920, 432))
            self._blit_text(
                "Publish a public copy?", self.medium_font, ACCENT_GOLD, (750, 317)
            )
            self._blit_text(
                self._fit(level.name, 810, self.hero_font),
                self.hero_font,
                WHITE,
                (750, 380),
            )
            self._blit_text(f"By {self.player}", self.tiny_font, WHITE, (750, 421))
            self._blit_text(
                "Each copy gets a new leaderboard. Your draft stays on this device.",
                self.small_font,
                PANEL_FILL,
                (750, 471),
            )
            self._actions([cancel, ("Publish", self._publish, GREEN)], 550)
        elif self.dialog == "incomplete":
            self._message(
                "Finish this level first",
                "Add at least one bird and one pig, then save the draft.",
                [
                    cancel,
                    ("Edit", partial(self._start_builder, self.selected), ACCENT_GOLD),
                ],
            )
        elif self.dialog == "load_confirm":
            self._message(
                "Load another draft?",
                "Your unsaved changes will be lost.",
                [
                    cancel,
                    (
                        "Discard and load",
                        partial(self._start_builder, self.selected),
                        RED,
                    ),
                ],
            )
        elif self.dialog == "discard":
            self._message(
                "Leave without saving?",
                "Changes since your last save will be lost.",
                [
                    cancel,
                    ("Discard", self._return_to_list, RED),
                    ("Save", self._open_save_dialog, GREEN),
                ],
            )
        elif self.dialog == "details":
            row = self.selected
            online = self.mode == "community"
            label, action = (
                ("Leaderboard", "board") if online else ("Publish", "publish")
            )
            self._message(
                row["name"] if online else row.name,
                "Ranked play" if online else "Personal draft",
                [
                    ("Back", self._back),
                    (label, partial(self._select, row, action)),
                    ("Play", partial(self._select, row, "play"), GREEN),
                ],
            )
        elif self.dialog == "help":
            self._panel((276, 145, 948, 610))
            self._blit_text("How to play", self.large_font, ACCENT_GOLD, (750, 228))
            for i, (title, detail) in enumerate(
                [
                    ("Aim", "Drag back from the slingshot and release to launch."),
                    (
                        "Abilities",
                        "Click during flight or press Space to use an ability.",
                    ),
                    (
                        "Birds",
                        "Red hits, yellow speeds up, blue splits and eagle dives.",
                    ),
                    (
                        "Builder",
                        "Pick birds, then drag pigs and blocks onto the field.",
                    ),
                    ("My Levels", "Play offline, edit a draft or publish a copy."),
                    ("Community", "Play a published copy to earn a ranked score."),
                ]
            ):
                self._blit_text_left(
                    title, self.button_font, ACCENT_GOLD, (330, 309 + i * 54)
                )
                self._blit_text_left(
                    detail, self.small_font, WHITE, (523, 305 + i * 54)
                )
            self._actions([("Close", self._back, ACCENT_GOLD)], 650)

    def _draw_game(self) -> None:
        state = self.engine.state
        pygame.draw.line(
            self.screen, FLOOR_GREEN, (0, FLOOR_Y), (WINDOW_WIDTH, FLOOR_Y), 4
        )
        if self.mode == "builder" and not state.builder_playing:
            self._draw_grid()

        if "sling" in self.assets:
            sling_rect = self.assets["sling"].get_rect(center=(200, 600))
            self.screen.blit(self.assets["sling"], sling_rect)

        if state.dragging and state.birds_waiting:
            bird = state.birds_waiting[0]
            pygame.draw.line(
                self.screen,
                (90, 49, 24),
                (INIT_BIRD_X, INIT_BIRD_Y),
                (bird.x, bird.y),
                10,
            )
            for point in state.trajectory[:-1]:
                pygame.draw.circle(
                    self.screen,
                    TRAJECTORY_BLUE,
                    (int(point[0]), int(point[1])),
                    4,
                )

        for bird in state.birds_in_flight:
            self._draw_sprite(bird.sprite_key, bird.x, bird.y)
        for bird in state.birds_waiting:
            self._draw_sprite(bird.sprite_key, bird.x, bird.y)
        for pig in state.pigs:
            self._draw_sprite(pig.sprite_key, pig.x, pig.y)
        for obj in state.objects:
            self._draw_sprite(obj.sprite_key, obj.x, obj.y, obj.angle)

        self._draw_game_hud(state)
        if self.mode == "builder" and not state.builder_playing:
            self._draw_builder_editor()
            if self.draft and self.saved and not self.status_message_frames:
                self._button(
                    "View My Levels",
                    (546, 40, 236, 54),
                    self._my_levels,
                    ACCENT_GOLD,
                )
        if state.won or state.lost:
            self._draw_overlay()
        elif self.status_message_frames:
            self._draw_status_message()

    def _draw_game_hud(self, state):
        editor = self.mode == "builder" and not state.builder_playing
        self._panel((22, 20, 378, 112), PANEL_SOFT)
        self._button("Back", (36, 49, 98, 52), self._back)
        queue = state.birds_waiting
        label = (
            f"Next · {queue[0].display_name}"
            if queue
            else ("Bird queue" if editor else "No birds left")
        )
        if len(queue) > 4:
            label = f"{len(queue)} birds queued"
        self._blit_text(label, self.button_font, PANEL_DARK, (267, 46))
        for i, bird in enumerate(queue[:4]):
            sprite, size = self._bird_preview_style(bird.bird_type)
            self._draw_scaled_sprite(sprite, (176 + 57 * i, 91), size)
        if not queue and editor:
            self._blit_text("Click Birds below", self.tiny_font, TEXT_MUTED, (267, 90))
        title = state.level_name
        if editor:
            title = self.draft_name or "Level Builder"
            actions = [("Save", self._open_save_dialog, GREEN)]
            if self.draft:
                actions.append(
                    ("Replace", partial(self._open_save_dialog, "replace"), BUTTON_FILL)
                )
            actions.append(("Load", partial(self._browse, "load"), BUTTON_FILL))
        else:
            actions = [("Replay", self._replay, BUTTON_FILL)]
            if state.builder_playing:
                actions.append(("Edit", self._back, GREEN))
            if state.birds_in_flight:
                bird = state.birds_in_flight[-1]
                if bird.bird_type != "red" and not bird.ability_used:
                    actions.append(("Ability", self.engine.activate_ability, GREEN))
        actions.append(("Help", partial(self._open, "help"), BUTTON_FILL))
        self._panel((938, 20, 540, 124), PANEL_SOFT)
        if editor:
            self._blit_text(
                self._fit(title, 496, self.hero_font),
                self.hero_font,
                PANEL_DARK,
                (1208, 52),
            )
        else:
            self._blit_text_left(
                self._fit(title, 230, self.button_font),
                self.button_font,
                PANEL_DARK,
                (962, 39),
            )
            info = f"Score {max(0,state.score):,}"
            if self.attempt.mode == "local":
                info += f"   ·   Best {self.library.best(state.level_id):,}"
            elif state.builder_playing:
                info += "   ·   Test"
            else:
                info += "   ·   Ranked"
            self._blit_text(info, self.tiny_font, TEXT_MUTED, (1326, 52))
        width = 512 // len(actions)
        for i, (label, fn, color) in enumerate(actions):
            self._button(label, (956 + i * width, 76, width - 8, 52), fn, color)

    def _draw_overlay(self):
        state = self.engine.state
        self._shade()
        self._panel((300, 200, 900, 500))
        self._blit_text(
            "You win!" if state.won else "Try again", self.large_font, WHITE, (750, 277)
        )
        stars = self._star_surface() if state.won else None
        if stars:
            stars = pygame.transform.smoothscale_by(stars, 0.74)
            self.screen.blit(stars, stars.get_rect(center=(750, 390)))
        self._blit_text(
            f"Score   {max(0,state.score):,}",
            self.medium_font,
            ACCENT_GOLD,
            (750, 493 if stars else 408),
        )
        actions = [("Back", self._back), ("Replay", self._replay, GREEN)]
        detail = self.status_message if self.status_message_frames else ""
        if state.builder_playing:
            detail = "Playtest · No score recorded"
            actions = [("Edit", self._back), ("Replay", self._replay, GREEN)]
        elif self.worker.pending:
            detail = "Submitting your score..."
        elif self.worker.failed:
            detail = self.worker.message
            actions.append(("Retry", self._retry, ACCENT_GOLD))
        elif self.attempt.mode == "community" and state.won:
            detail = self.status_message or "Score submitted"
            row = dict(id=self.attempt.key, name=state.level_name)
            actions.append(("Leaderboard", partial(self._board, row), ACCENT_GOLD))
        self._blit_text(
            self._fit(detail, 810, self.tiny_font),
            self.tiny_font,
            PANEL_FILL,
            (750, 548),
        )
        self._actions(actions, 597)

    def _star_surface(self) -> Optional[pygame.Surface]:
        score = self.engine.state.score
        one, two, three = self.engine.state.stars
        key: Optional[str] = None
        if score >= three:
            key = "three_star"
        elif score >= two:
            key = "two_star"
        elif score >= one:
            key = "one_star"
        if key is None:
            return None
        return self.assets.get(key)

    def _draw_grid(self) -> None:
        grid_surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        for y in range(0, WINDOW_HEIGHT, TILE_SIZE):
            pygame.draw.line(grid_surface, GRID_LINE, (0, y), (WINDOW_WIDTH, y), 1)
        for x in range(0, WINDOW_WIDTH, TILE_SIZE):
            pygame.draw.line(grid_surface, GRID_LINE, (x, 0), (x, WINDOW_HEIGHT), 1)
        self.screen.blit(grid_surface, (0, 0))

    def _bird_preview_style(
        self, bird_type: str, *, large: bool = False
    ) -> tuple[str, tuple[int, int]]:
        if bird_type == "red":
            return "bird_red", ((125, 125) if large else (60, 60))
        if bird_type == "blue":
            return "bird_blue", ((86, 86) if large else (48, 48))
        if bird_type == "eagle":
            return "bird_eagle", ((100, 66) if large else (58, 38))
        return "bird_yellow", ((100, 80) if large else (58, 44))

    def _palette_rects(self):
        return [pygame.Rect(x - 66, 726, 132, 148) for x, _ in PALETTE_CENTERS]

    def _draw_builder_editor(self):
        state = self.engine.state
        menu = state.builder_menu
        self._panel((20, 718, 740, 162), PANEL_SOFT)
        self._blit_text_left("Builder", self.hero_font, PANEL_DARK, (46, 741))
        hint = {
            "main": "Choose a category to start building.",
            "birds": "Click a bird to add it to the queue.",
            "blocks": "Choose a shape, then drag it into place.",
        }.get(menu, "Drag an item onto the field above the grass.")
        self._blit_text_left(hint, self.tiny_font, TEXT_MUTED, (205, 746))
        self._button(
            "Clear field",
            (45, 802, 210, 54),
            partial(self._open, "clear_field") if state.pigs or state.objects else None,
            RED,
        )
        self._button(
            "Clear birds",
            (275, 802, 210, 54),
            self.engine.clear_builder_birds if state.birds_waiting else None,
        )
        self._button("Playtest", (505, 802, 230, 54), self._playtest, GREEN)
        if menu != "main":
            self._button(
                "Blocks" if menu in ("columns", "boxes", "wheels") else "Tools",
                (784, 772, 105, 56),
                self.engine.pop_builder_menu,
            )
        # Palette choices share the same hit regions as ordinary buttons.
        if menu in ("main", "blocks"):
            select = self.engine.push_builder_menu
        elif menu == "birds":
            select = self.engine.add_builder_bird
        else:
            select = self.engine.begin_palette_drag
        for rect, (sprite, title, item) in zip(self._palette_rects(), PALETTE[menu]):
            self.buttons.append((title, rect, partial(select, item)))
            hover = rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(
                self.screen,
                ACCENT_GOLD if hover else PANEL_FILL,
                rect,
                border_radius=15,
            )
            pygame.draw.rect(self.screen, WHITE, rect, 2, border_radius=15)
            w, h = SPRITE_SIZES[sprite]
            scale = 85 / max(w, h)
            self._draw_scaled_sprite(
                sprite, (rect.centerx, 780), (int(w * scale), int(h * scale))
            )
            self._blit_text(title, self.button_font, PANEL_DARK, (rect.centerx, 847))
        self._draw_builder_drag_preview()

    def _draw_builder_drag_preview(self) -> None:
        item = self.engine.state.dragging_palette_item
        if item is None:
            return

        for sprite, _, key in PALETTE[self.engine.state.builder_menu]:
            if item == key:
                self._draw_scaled_sprite(
                    sprite,
                    self.engine.state.builder_mouse,
                    SPRITE_SIZES[sprite],
                    alpha=170,
                )
                break

    def _draw_sprite(
        self, sprite_key: str, x: float, y: float, angle: float = 0
    ) -> None:
        surface = self.assets.get(sprite_key)
        if surface is None:
            pygame.draw.circle(self.screen, DARK_TEXT, (int(x), int(y)), 20)
            return

        render_surface = surface
        if angle != 0:
            render_surface = pygame.transform.rotate(surface, -angle)
        rect = render_surface.get_rect(center=(int(x), int(y)))
        self.screen.blit(render_surface, rect)

    def _draw_scaled_sprite(
        self,
        sprite_key: str,
        center: tuple[float, float],
        size: tuple[int, int],
        *,
        alpha: Optional[int] = None,
    ) -> None:
        surface = self.assets.get(sprite_key)
        if surface is None:
            return
        render_surface = pygame.transform.smoothscale(surface, size)
        if alpha is not None:
            render_surface = render_surface.copy()
            render_surface.set_alpha(alpha)
        rect = render_surface.get_rect(center=(int(center[0]), int(center[1])))
        self.screen.blit(render_surface, rect)

    def _set_status_message(self, message: str, *, frames: int = 180) -> None:
        self.status_message = message
        self.status_message_frames = frames

    def _draw_status_message(self) -> None:
        if self.status_message_frames <= 0 or not self.status_message:
            return

        panel_rect = pygame.Rect(0, 0, 504, 48)
        panel_rect.midtop = (670, 40)
        panel = pygame.Surface((panel_rect.width, panel_rect.height), pygame.SRCALPHA)
        panel.fill((39, 52, 80, 215))
        self.screen.blit(panel, panel_rect.topleft)
        pygame.draw.rect(self.screen, WHITE, panel_rect, width=2, border_radius=18)
        self._blit_text(
            self._fit(self.status_message, 480, self.micro_font),
            self.micro_font,
            WHITE,
            panel_rect.center,
        )

    def _blit_text(
        self,
        text: str,
        font: pygame.font.Font,
        color: tuple[int, int, int],
        center: tuple[int, int],
    ) -> None:
        surface = font.render(text, True, color)
        rect = surface.get_rect(center=center)
        self.screen.blit(surface, rect)

    def _blit_text_left(
        self,
        text: str,
        font: pygame.font.Font,
        color: tuple[int, int, int],
        topleft: tuple[int, int],
    ) -> None:
        surface = font.render(text, True, color)
        rect = surface.get_rect(topleft=topleft)
        self.screen.blit(surface, rect)


def run() -> None:
    client = PygameClient()
    client.run()


if __name__ == "__main__":
    run()
