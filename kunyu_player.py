#!/usr/bin/env python3
# kunyu_player.py — 鲲宇专属播放器 UI

import pygame
import requests
import os
import sys
import time

# ===== 配置 =====
VOLUMIO_API = "http://192.168.3.220:3000/api/v1"
SCREEN_W, SCREEN_H = 1024, 600
BG_COLOR    = (18, 18, 40)
BG_COLOR2   = (28, 28, 55)      # 渐变底色（手动模拟）
BTN_COLOR   = (60, 100, 180)
BTN_HOVER   = (100, 150, 230)
BTN_ACTIVE  = (40, 200, 120)
TEXT_COLOR  = (230, 230, 255)
TITLE_COLOR = (255, 210, 80)
SUB_COLOR   = (150, 175, 215)
PROG_BG     = (50, 50, 80)
PROG_FG     = (80, 200, 120)
VOL_FG      = (80, 160, 220)

# ===== 中文字体路径（macOS / Linux 两套）=====
_FONT_CANDIDATES = [
    # macOS 系统自带
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/Library/Fonts/Arial Unicode MS.ttf",
    # Homebrew 安装的字体
    "/usr/local/share/fonts/NotoSansCJK-Regular.ttc",
    "/opt/homebrew/share/fonts/NotoSansCJK-Regular.ttc",
    # Linux
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
]

def find_font():
    for p in _FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None

# ===== Volumio API =====
def volumio_cmd(cmd, **kwargs):
    params = {"cmd": cmd}
    params.update(kwargs)
    try:
        r = requests.get(f"{VOLUMIO_API}/commands/", params=params, timeout=2)
        return r.json()
    except Exception:
        return {}

def get_state():
    try:
        return requests.get(f"{VOLUMIO_API}/getState", timeout=2).json()
    except Exception:
        return {}

def get_playlists():
    try:
        return requests.get(f"{VOLUMIO_API}/listplaylists", timeout=2).json()
    except Exception:
        return []

# ===== 绘制工具 =====
def draw_rounded_rect(surface, color, rect, radius=12, border=0, border_color=None):
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    if border and border_color:
        pygame.draw.rect(surface, border_color, rect, border, border_radius=radius)

def draw_text_center(surface, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    surface.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))

def draw_text(surface, font, text, color, x, y):
    surf = font.render(text, True, color)
    surface.blit(surf, (x, y))
    return surf.get_width()

def truncate_text(font, text, max_width):
    """超长文字末尾加省略号"""
    if font.size(text)[0] <= max_width:
        return text
    while len(text) > 1 and font.size(text + "...")[0] > max_width:
        text = text[:-1]
    return text + "..."

# ===== 按钮组件 =====
class Button:
    def __init__(self, x, y, w, h, text, icon=""):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.icon = icon          # 纯 ASCII 图标，不用 emoji
        self.hovered = False
        self.active = False       # 激活/按下状态

    def draw(self, surface, font):
        if self.active:
            color = BTN_ACTIVE
        elif self.hovered:
            color = BTN_HOVER
        else:
            color = BTN_COLOR
        draw_rounded_rect(surface, color, self.rect, radius=14,
                          border=2, border_color=(100, 140, 220))
        label = self.icon + " " + self.text if self.icon else self.text
        lsurf = font.render(label, True, TEXT_COLOR)
        surface.blit(lsurf, (
            self.rect.centerx - lsurf.get_width() // 2,
            self.rect.centery - lsurf.get_height() // 2
        ))

    def update_hover(self, pos):
        self.hovered = self.rect.collidepoint(pos)

    def is_clicked(self, pos):
        return self.rect.collidepoint(pos)

# ===== 主程序 =====
class KunyuPlayer:
    def __init__(self):
        pygame.init()

        # 尝试全屏；macOS 下权限或显示问题时退回窗口模式
        try:
            flags = pygame.FULLSCREEN | pygame.NOFRAME
            self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), flags)
        except Exception:
            self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))

        pygame.display.set_caption("Kunyu Player")
        try:
            pygame.mouse.set_visible(False)
        except Exception:
            pass

        # 字体初始化
        font_path = find_font()
        if font_path:
            mk = lambda sz: pygame.font.Font(font_path, sz)
        else:
            # 没找到中文字体，用系统默认；中文会显示为方块，但不会崩溃
            mk = lambda sz: pygame.font.SysFont(None, sz + 14)

        self.font_title = mk(44)
        self.font_lg    = mk(34)
        self.font_md    = mk(26)
        self.font_sm    = mk(20)
        self.font_xs    = mk(16)

        self.playlists = []
        self.playlist_buttons = []
        self.current_state = {}
        self.page = "home"          # "home" | "playlists"
        self.last_update = 0
        self.pl_scroll = 0          # 歌单列表滚动偏移（行数）

        # ---------- 底部控制按钮 ----------
        btn_y  = SCREEN_H - 88
        btn_h  = 64
        # 使用 ASCII 图标替代 emoji，避免 pygame 渲染崩溃
        self.btn_prev     = Button(30,  btn_y, 120, btn_h, "上一首",  "|<")
        self.btn_play     = Button(165, btn_y, 140, btn_h, "播放",    ">")
        self.btn_next     = Button(320, btn_y, 120, btn_h, "下一首",  ">|")
        self.btn_vol_down = Button(460, btn_y,  90, btn_h, "音量-",   "-")
        self.btn_vol_up   = Button(565, btn_y,  90, btn_h, "音量+",   "+")
        self.btn_shuffle  = Button(670, btn_y, 110, btn_h, "随机",    "~")
        self.btn_list     = Button(795, btn_y, 200, btn_h, "选歌单",  "#")
        self.ctrl_buttons = [
            self.btn_prev, self.btn_play, self.btn_next,
            self.btn_vol_down, self.btn_vol_up,
            self.btn_shuffle, self.btn_list,
        ]

        # 歌单页返回按钮
        self.btn_back = Button(20, 18, 110, 46, "返回", "<")

        self.load_playlists()

        # 背景渐变 surface（预生成）
        self._bg = self._make_bg()

    def _make_bg(self):
        """预生成渐变背景"""
        s = pygame.Surface((SCREEN_W, SCREEN_H))
        for y in range(SCREEN_H):
            t = y / SCREEN_H
            r = int(BG_COLOR[0] * (1 - t) + BG_COLOR2[0] * t)
            g = int(BG_COLOR[1] * (1 - t) + BG_COLOR2[1] * t)
            b = int(BG_COLOR[2] * (1 - t) + BG_COLOR2[2] * t)
            pygame.draw.line(s, (r, g, b), (0, y), (SCREEN_W, y))
        return s

    # -------- 加载歌单 --------
    def load_playlists(self):
        self.playlists = get_playlists()
        self._build_playlist_buttons()

    def _build_playlist_buttons(self):
        self.playlist_buttons = []
        cols, btn_w, btn_h, gap = 3, 280, 80, 16
        total_w = cols * btn_w + (cols - 1) * gap
        mx = (SCREEN_W - total_w) // 2
        start_y = 90
        for i, pl in enumerate(self.playlists):
            row, col = divmod(i, cols)
            # Volumio listplaylists 返回字符串列表，直接用
            name = pl if isinstance(pl, str) else pl.get("name", f"歌单{i + 1}")
            self.playlist_buttons.append(Button(
                mx + col * (btn_w + gap),
                start_y + row * (btn_h + gap),
                btn_w, btn_h, name
            ))

    # -------- 绘制主页 --------
    def draw_home(self):
        state = self.current_state
        is_playing = state.get("status") == "play"

        # 标题
        title_text = "Kunyu Player"
        draw_text_center(self.screen, self.font_title, title_text,
                         TITLE_COLOR, SCREEN_W // 2, 38)

        # 分隔线
        pygame.draw.line(self.screen, (60, 65, 110),
                         (40, 72), (SCREEN_W - 40, 72), 1)

        # 曲目信息区域
        raw_title  = state.get("title",  "未在播放")
        raw_artist = state.get("artist", "")
        raw_album  = state.get("album",  "")

        title_str  = truncate_text(self.font_lg, raw_title,  SCREEN_W - 160)
        artist_str = truncate_text(self.font_md, raw_artist, SCREEN_W - 160)
        album_str  = truncate_text(self.font_sm, raw_album,  SCREEN_W - 160)

        status_icon = ">> " if is_playing else "|| "
        draw_text(self.screen, self.font_lg,
                  status_icon + title_str, (210, 235, 255), 60, 90)
        if artist_str:
            draw_text(self.screen, self.font_md, artist_str, SUB_COLOR, 68, 138)
        if album_str:
            draw_text(self.screen, self.font_sm, album_str, (120, 145, 185), 68, 172)

        # ---- 进度条 ----
        seek     = state.get("seek", 0) or 0       # 毫秒
        duration = state.get("duration", 0) or 0   # 秒
        if isinstance(seek, str):
            try:
                seek = int(seek)
            except Exception:
                seek = 0
        seek_sec  = seek / 1000
        ratio = (seek_sec / duration) if duration > 0 else 0
        ratio = max(0.0, min(1.0, ratio))

        prog_x, prog_y, prog_w, prog_h = 60, 210, SCREEN_W - 120, 10
        draw_rounded_rect(self.screen, PROG_BG,
                          (prog_x, prog_y, prog_w, prog_h), radius=5)
        if ratio > 0:
            draw_rounded_rect(self.screen, PROG_FG,
                              (prog_x, prog_y, int(prog_w * ratio), prog_h), radius=5)
        # 进度点
        dot_x = prog_x + int(prog_w * ratio)
        pygame.draw.circle(self.screen, (180, 240, 180), (dot_x, prog_y + 5), 8)

        # 时间文字
        def fmt_time(sec):
            sec = int(sec)
            return f"{sec // 60}:{sec % 60:02d}"
        draw_text(self.screen, self.font_xs, fmt_time(seek_sec), SUB_COLOR,
                  prog_x, prog_y + 16)
        dur_str = fmt_time(duration)
        dur_surf = self.font_xs.render(dur_str, True, SUB_COLOR)
        self.screen.blit(dur_surf,
                         (prog_x + prog_w - dur_surf.get_width(), prog_y + 16))

        # ---- 音量条 ----
        vol = state.get("volume", 50)
        if isinstance(vol, str):
            try:
                vol = int(vol)
            except Exception:
                vol = 50
        vol_x, vol_y, vol_w, vol_h = 60, 256, SCREEN_W - 120, 8
        draw_rounded_rect(self.screen, PROG_BG,
                          (vol_x, vol_y, vol_w, vol_h), radius=4)
        draw_rounded_rect(self.screen, VOL_FG,
                          (vol_x, vol_y, int(vol_w * vol / 100), vol_h), radius=4)
        vol_label = self.font_xs.render(f"音量  {vol}%", True, (140, 185, 225))
        self.screen.blit(vol_label, (vol_x, vol_y + 14))

        # ---- 随机/单曲循环状态 ----
        random_on  = state.get("random", False)
        repeat_on  = state.get("repeat", False)
        status_txt = ""
        if random_on:
            status_txt += " [随机]"
        if repeat_on:
            status_txt += " [循环]"
        if status_txt:
            draw_text(self.screen, self.font_xs, status_txt.strip(),
                      (130, 200, 130), SCREEN_W - 200, 256 + 14)

        # 更新播放/暂停按钮文字
        self.btn_play.text = "暂停" if is_playing else "播放"
        self.btn_play.icon = "||" if is_playing else ">>"
        self.btn_shuffle.active = bool(random_on)

    # -------- 绘制歌单页 --------
    def draw_playlists(self):
        draw_text_center(self.screen, self.font_lg,
                         "-- 选一个开始听吧 --", TITLE_COLOR,
                         SCREEN_W // 2, 45)
        pygame.draw.line(self.screen, (60, 65, 110),
                         (40, 75), (SCREEN_W - 40, 75), 1)

        if not self.playlists:
            draw_text_center(self.screen, self.font_md, "暂无歌单，请先在 Volumio 中创建",
                             SUB_COLOR, SCREEN_W // 2, SCREEN_H // 2)
        else:
            for btn in self.playlist_buttons:
                # 只绘制在可视区域内的按钮
                if 75 < btn.rect.bottom < SCREEN_H - 100:
                    btn.draw(self.screen, self.font_md)

        self.btn_back.draw(self.screen, self.font_sm)

    # -------- 事件处理 --------
    def handle_click(self, pos):
        if self.page == "home":
            vol = self.current_state.get("volume", 50)
            if isinstance(vol, str):
                try:
                    vol = int(vol)
                except Exception:
                    vol = 50

            if self.btn_prev.is_clicked(pos):
                volumio_cmd("prev")
            elif self.btn_play.is_clicked(pos):
                cmd = "pause" if self.current_state.get("status") == "play" else "play"
                volumio_cmd(cmd)
            elif self.btn_next.is_clicked(pos):
                volumio_cmd("next")
            elif self.btn_vol_down.is_clicked(pos):
                volumio_cmd("volume", volume=max(0, vol - 10))
            elif self.btn_vol_up.is_clicked(pos):
                volumio_cmd("volume", volume=min(100, vol + 10))
            elif self.btn_shuffle.is_clicked(pos):
                new_random = not bool(self.current_state.get("random", False))
                volumio_cmd("setRandom", value="true" if new_random else "false")
            elif self.btn_list.is_clicked(pos):
                self.load_playlists()
                self.page = "playlists"

        elif self.page == "playlists":
            if self.btn_back.is_clicked(pos):
                self.page = "home"
                return
            for i, btn in enumerate(self.playlist_buttons):
                if btn.is_clicked(pos):
                    pl = self.playlists[i]
                    name = pl if isinstance(pl, str) else pl.get("name", "")
                    volumio_cmd("playplaylist", name=name)
                    self.page = "home"
                    break

    def handle_mouse_move(self, pos):
        """更新悬停状态"""
        if self.page == "home":
            for btn in self.ctrl_buttons:
                btn.update_hover(pos)
        elif self.page == "playlists":
            self.btn_back.update_hover(pos)
            for btn in self.playlist_buttons:
                btn.update_hover(pos)

    # -------- 主循环 --------
    def run(self):
        clock = pygame.time.Clock()
        running = True
        while running:
            now = time.time()
            if now - self.last_update > 2:
                self.current_state = get_state()
                self.last_update = now

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False      # ESC 退出（方便调试；部署时可改回 pass）
                    elif event.key == pygame.K_SPACE:
                        cmd = "pause" if self.current_state.get("status") == "play" else "play"
                        volumio_cmd(cmd)
                    elif event.key == pygame.K_RIGHT:
                        volumio_cmd("next")
                    elif event.key == pygame.K_LEFT:
                        volumio_cmd("prev")
                    elif event.key == pygame.K_UP:
                        vol = self.current_state.get("volume", 50)
                        volumio_cmd("volume", volume=min(100, int(vol) + 10))
                    elif event.key == pygame.K_DOWN:
                        vol = self.current_state.get("volume", 50)
                        volumio_cmd("volume", volume=max(0, int(vol) - 10))

                elif event.type == pygame.MOUSEMOTION:
                    self.handle_mouse_move(event.pos)

                elif event.type == pygame.MOUSEBUTTONDOWN:
                    self.handle_click(event.pos)

                elif event.type == pygame.FINGERDOWN:
                    # 触摸事件：x/y 是 0.0~1.0 的归一化坐标
                    pos = (int(event.x * SCREEN_W), int(event.y * SCREEN_H))
                    self.handle_click(pos)

            # 绘制
            self.screen.blit(self._bg, (0, 0))
            if self.page == "home":
                self.draw_home()
                for btn in self.ctrl_buttons:
                    btn.draw(self.screen, self.font_sm)
            else:
                self.draw_playlists()

            pygame.display.flip()
            clock.tick(30)

        pygame.quit()
        sys.exit(0)


if __name__ == "__main__":
    KunyuPlayer().run()
