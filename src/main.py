import json
import random
import socket
import threading
import time
import flet as ft

# ==========================================
# Flet 1.0+ 兼容补丁：修复 border.all 被移除的问题
# ==========================================
if not hasattr(ft.border, 'all'):
    def _border_all(width, color):
        return ft.Border(
            top=ft.BorderSide(width, color),
            right=ft.BorderSide(width, color),
            bottom=ft.BorderSide(width, color),
            left=ft.BorderSide(width, color)
        )
    ft.border.all = _border_all
# ==========================================
ft.ElevatedButton = ft.Button

# ==================== 常量与配置 ====================
DEFAULT_PORT = 5555
MAX_ROUNDS = 12
MAX_HP = 25
MAX_MP = 12
START_HP = 20
START_MP = 1
START_SKILLS = 4
MAX_SKILLS = 9

C_BG = "#111215"
C_PANEL = "#181a1f"
C_ELEV = "#21242b"
C_CARD = "#24272f"
C_BORDER = "#4b5563"
C_TEXT = "#f3f4f6"
C_SUB = "#9ca3af"
C_HP = "#34d399"
C_MP = "#60a5fa"
C_WARN = "#fbbf24"
C_DANGER = "#f87171"
C_INTEL = "#a78bfa"

BOT_PERSONAS = [
    ("利奥", "Leo"),
    ("伊桑", "Ethan"),
    ("克洛伊", "Chloe"),
    ("诺亚", "Noah"),
    ("卢卡斯", "Lucas"),
    ("玛雅", "Maya"),
    ("利亚姆", "Liam"),
    ("佐伊", "Zoe"),
]

SKILL_DB = {
    "攻击": {"name": ("攻击", "Attack"), "tag": ("常规", "Normal"), "desc": ("造成等同当前\nMP 的伤害", "Damage equal\nto current MP"), "hex": "#93c5fd"},
    "重击": {"name": ("重击", "Heavy"), "tag": ("-2 MP", "-2 MP"), "desc": ("造成 MP + 3\n点爆发伤害", "Deal MP + 3\nburst damage"), "hex": "#fca5a5"},
    "冲击": {"name": ("冲击", "Shock"), "tag": ("常规", "Normal"), "desc": ("固定造成\n5 点伤害", "Deal fixed\n5 damage"), "hex": "#fcd34d"},
    "计划": {"name": ("计划", "Plan"), "tag": ("蓄能", "Charge"), "desc": ("MP +3\n(上限 12)", "Gain +3 MP\n(Max 12)"), "hex": "#c4b5fd"},
    "治疗": {"name": ("治疗", "Heal"), "tag": ("回复", "Heal"), "desc": ("回复 MP÷2+2\n点生命值", "Restore\nMP÷2 + 2 HP"), "hex": "#6ee7b7"},
    "爆破": {"name": ("爆破", "Blast"), "tag": ("换血/重铸", "Drain/Reforge"), "desc": ("换血(留敌5HP)\n敌≤5或己≥20重铸", "Drain (min 5 HP)\nReforge ≤5/≥20"), "hex": "#fdba74"},
    "掠夺": {"name": ("掠夺", "Steal"), "tag": ("干扰", "Disrupt"), "desc": ("偷取对手\n1 点 MP", "Steal 1 MP\nfrom opponent"), "hex": "#67e8f9"},
    "补给": {"name": ("补给", "Supply"), "tag": ("免费", "Free"), "desc": ("抽 2 张其他技能\n(不耗出招次数)", "Draw 2 skills\n(Free action)"), "hex": "#f9a8d4"},
    "侦察": {"name": ("侦察", "Scout"), "tag": ("免费", "Free"), "desc": ("2伤+窥2牌\n全明牌时抽1牌", "2 dmg + peek 2\nDraw 1 if all seen"), "hex": "#a5b4fc"},
}
SKILL_NAMES = list(SKILL_DB.keys())

EMOTES = [
    ("哈喽", "Hello there"), ("祝好运，玩开心", "Good luck, have fun"),
    ("打得不错！", "Well played!"), ("漂亮！", "Brilliant!"),
    ("哎哟", "Oops"), ("好痛！", "Ouch!"),
    ("你在打什么主意？", "What are you planning?"), ("该你了", "Your turn"),
    ("我们绝不投降！", "We will never surrender!"), ("GG！", "GG!"),
]

I18N = {
    "title": ("随 机 技 能 对 决", "RANDOM SKILL DUEL"),
    "nick": ("玩家昵称", "Nickname"),
    "easy": ("轻松", "Easy"), "normal": ("标准", "Normal"), "hard": ("高手", "Hard"),
    "ai": ("训练模式", "Training Mode"), "p2": ("本地双人", "Local 2P"),
    "host": ("创建房间", "Host Room"), "join": ("加入房间", "Join Room"),
    "sheet": ("技能简表", "Skill Sheet"), "menu": ("菜单", "Menu"),
    "surrender": ("投降", "Surrender"), "log": ("战报", "Log"),
    "emote": ("表情", "Emote"), "end_turn": ("结束回合 (+1 MP)", "End Turn (+1 MP)"),
    "again": ("再来一局", "Play Again"),
}

def tr(k, lang="zh"):
    return I18N.get(k, (k, k))[1 if lang == "en" else 0]

def sk_name(sk, lang="zh"):
    m = SKILL_DB.get(sk)
    return m["name"][1 if lang == "en" else 0] if m else sk

def get_local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"

def get_max_actions(r):
    return min(2, (r - 1) // 3 + 1)

def draw_skill(exclude=None):
    pool = [s for s in SKILL_NAMES if s != exclude] if exclude else SKILL_NAMES
    return random.choice(pool)

def can_demo_reforge(my_hp, opp_hp):
    return (opp_hp <= 5) or (my_hp >= 20)

def get_live_preview(sk, my_mp, my_hp=START_HP, opp_hp=START_HP, has_unk=True, lang="zh"):
    en = (lang == "en")
    if sk == "攻击": return f"{my_mp} DMG" if en else f"{my_mp} 伤"
    if sk == "重击": return f"{my_mp + 3} DMG" if en else f"{my_mp + 3} 伤"
    if sk == "冲击": return "5 DMG" if en else "5 伤"
    if sk == "计划": return f"+{min(3, MAX_MP - my_mp)} MP"
    if sk == "治疗": return f"+{(my_mp // 2) + 2} HP"
    if sk == "爆破":
        if can_demo_reforge(my_hp, opp_hp):
            return "Reforge" if en else "免费重铸"
        v = max(1, my_mp // 2)
        return f"{v}DMG/+{v}HP" if en else f"{v}伤/+{v}血"
    if sk == "掠夺": return "Steal 1 MP" if en else "偷 1 MP"
    if sk == "补给": return "+2 Skills" if en else "+2 技能"
    if sk == "侦察": return ("2DMG+Peek2" if has_unk else "2DMG+Draw1") if en else ("2伤+窥2牌" if has_unk else "2伤+抽1牌")
    return ""

# ==================== 核心状态机与 AI ====================
class GameState:
    def __init__(self, p1="玩家 1", p2="玩家 2", lang="zh"):
        self.names = [p1, p2]
        self.lang = lang
        self.reset()

    def reset(self):
        deck0, deck1 = SKILL_NAMES * 2, SKILL_NAMES * 2
        random.shuffle(deck0)
        random.shuffle(deck1)
        self.players = [
            {"hp": START_HP, "mp": START_MP, "skills": deck0[:START_SKILLS], "known": [False] * START_SKILLS, "new_flags": [False] * START_SKILLS},
            {"hp": START_HP, "mp": START_MP, "skills": deck1[:START_SKILLS], "known": [False] * START_SKILLS, "new_flags": [False] * START_SKILLS},
        ]
        self.first_player = random.choice([0, 1])
        self.active_player = self.first_player
        self.turns_played = 0
        self.actions_left = 1
        self.surrender_by = None
        self.last_draw = ""
        self.last_action_log = ""
        self.last_emote_banner = ""
        self.history_logs = []
        self.phase = "combat"
        self.begin_turn(first=True)

    @property
    def round_num(self):
        return (self.turns_played // 2) + 1

    @property
    def max_actions(self):
        return get_max_actions(self.round_num)

    def _log(self, t):
        self.history_logs.append(t)
        if len(self.history_logs) > 80:
            self.history_logs = self.history_logs[-80:]

    def begin_turn(self, first=False):
        p = self.active_player
        self.actions_left = self.max_actions
        self.players[p]["new_flags"] = [False] * len(self.players[p]["skills"])
        if first:
            fn = self.names[self.first_player]
            self.last_draw = "First skips Turn 1 draw" if self.lang == "en" else "先手首回合少抽 1 张"
            self.last_action_log = f"{fn} goes first" if self.lang == "en" else f"{fn} 先攻"
            self._log(f"[R1] {self.last_action_log}")
            return
        if len(self.players[p]["skills"]) < MAX_SKILLS:
            d = draw_skill()
            self.players[p]["skills"].append(d)
            self.players[p]["known"].append(False)
            self.players[p]["new_flags"].append(True)
            dn = sk_name(d, self.lang)
            self.last_draw = f"Drew: {dn}" if self.lang == "en" else f"抽牌：{dn}"
        else:
            self.last_draw = f"Hand Full ({MAX_SKILLS})" if self.lang == "en" else f"手牌已满 ({MAX_SKILLS})"

    def apply_skill(self, idx):
        p = self.active_player
        me, opp = self.players[p], self.players[1 - p]
        if not (0 <= idx < len(me["skills"])):
            return
        me["new_flags"] = [False] * len(me["skills"])
        sk = me["skills"].pop(idx)
        me["known"].pop(idx)
        me["new_flags"].pop(idx)
        consume, priv, pub = True, "", ""
        if sk == "攻击": opp["hp"] -= me["mp"]
        elif sk == "重击": opp["hp"] -= me["mp"] + 3; me["mp"] = max(0, me["mp"] - 2)
        elif sk == "冲击": opp["hp"] -= 5
        elif sk == "计划": me["mp"] += min(3, MAX_MP - me["mp"])
        elif sk == "治疗": me["hp"] += min((me["mp"] // 2) + 2, MAX_HP - me["hp"])
        elif sk == "爆破":
            if can_demo_reforge(me["hp"], opp["hp"]):
                ns = draw_skill(exclude="爆破")
                if len(me["skills"]) < MAX_SKILLS:
                    me["skills"].append(ns); me["known"].append(False); me["new_flags"].append(True)
                d = sk_name(ns, self.lang)
                consume = False
                priv = f"Reforged: [{d}]" if self.lang == "en" else f"爆破重铸：【{d}】"
                pub = "reforged [Blast]" if self.lang == "en" else "触发【爆破】重铸"
            else:
                dmg = max(1, me["mp"] // 2)
                opp["hp"] = max(5, opp["hp"] - dmg)
                me["hp"] += min(dmg, MAX_HP - me["hp"])
        elif sk == "掠夺":
            st = min(1, opp["mp"]); opp["mp"] -= st; me["mp"] += min(st, MAX_MP - me["mp"])
        elif sk == "补给":
            g = []
            for _ in range(2):
                if len(me["skills"]) >= MAX_SKILLS: break
                s = draw_skill(exclude="补给")
                me["skills"].append(s); me["known"].append(False); me["new_flags"].append(True)
                g.append(sk_name(s, self.lang))
            consume = False
            priv = (f"Drew: {', '.join(g)}" if g else "Hand full") if self.lang == "en" else (f"补给：{'、'.join(g)}" if g else "手牌已满")
        elif sk == "侦察":
            opp["hp"] -= 2; consume = False
            unk = [i for i, k in enumerate(opp["known"]) if not k]
            if unk:
                for i in random.sample(unk, min(2, len(unk))):
                    opp["known"][i] = True
            elif len(me["skills"]) < MAX_SKILLS:
                s = draw_skill(exclude="侦察")
                me["skills"].append(s); me["known"].append(False); me["new_flags"].append(True)
                d = sk_name(s, self.lang)
                priv = f"Scout bonus: [{d}]" if self.lang == "en" else f"侦察摸牌：【{d}】"
                pub = "triggered Scout draw" if self.lang == "en" else "侦察触发额外摸牌"

        pn, disp = self.names[p], sk_name(sk, self.lang)
        self.last_action_log = f"{pn} {pub}" if pub else (f"{pn} cast [{disp}]" if self.lang == "en" else f"{pn} 打出【{disp}】")
        self._log(f"[R{self.round_num}] {self.last_action_log}")
        if priv: self.last_draw = priv
        if consume: self.actions_left -= 1
        if me["hp"] <= 0 or opp["hp"] <= 0:
            self.phase = "ended"
        elif self.actions_left <= 0 or not me["skills"]:
            self.end_turn()

    def end_turn(self):
        p = self.active_player
        self.players[p]["new_flags"] = [False] * len(self.players[p]["skills"])
        self.players[p]["mp"] = min(MAX_MP, self.players[p]["mp"] + 1)
        self.turns_played += 1
        if self.players[0]["hp"] <= 0 or self.players[1]["hp"] <= 0 or self.turns_played >= MAX_ROUNDS * 2:
            self.phase = "ended"
            return
        self.active_player = 1 - p
        self.begin_turn(first=False)

    def surrender(self, p):
        self.surrender_by = p
        self.players[p]["hp"] = 0
        self.phase = "ended"

    def get_winner_info(self):
        en = (self.lang == "en")
        if self.surrender_by in (0, 1):
            w = 1 - self.surrender_by
            return w, (f"{self.names[self.surrender_by]} surrendered · {self.names[w]} Wins!" if en else f"{self.names[self.surrender_by]} 投降 · {self.names[w]} 获胜")
        hp0, hp1 = self.players[0]["hp"], self.players[1]["hp"]
        mp0, mp1 = self.players[0]["mp"], self.players[1]["mp"]
        if hp0 != hp1:
            w = 0 if hp0 > hp1 else 1
            return w, (f"{self.names[w]} Wins!" if en else f"{self.names[w]} 获胜")
        if mp0 != mp1:
            w = 0 if mp0 > mp1 else 1
            return w, (f"HP Tied · {self.names[w]} wins by MP" if en else f"血量相同 · {self.names[w]} 凭更高 MP 获胜")
        return None, ("Draw" if en else "平局")

    def to_snapshot(self, role):
        def m_sk(r):
            pd = self.players[r]
            return list(pd["skills"]) if role == r else [sk if pd["known"][i] else "???" for i, sk in enumerate(pd["skills"])]
        def m_new(r):
            pd = self.players[r]
            return list(pd["new_flags"]) if role == r else [False] * len(pd["skills"])
        w_idx, w_txt = self.get_winner_info() if self.phase == "ended" else (None, "")
        return {
            "phase": self.phase, "round_num": self.round_num, "active_player": self.active_player,
            "actions_left": self.actions_left, "max_actions": self.max_actions,
            "hp": [self.players[0]["hp"], self.players[1]["hp"]], "mp": [self.players[0]["mp"], self.players[1]["mp"]],
            "names": list(self.names), "skills": [m_sk(0), m_sk(1)],
            "known": [list(self.players[0]["known"]), list(self.players[1]["known"])],
            "new_flags": [m_new(0), m_new(1)], "winner_idx": w_idx, "winner_text": w_txt,
            "last_draw": self.last_draw if role == self.active_player else "",
            "last_action_log": self.last_action_log, "last_emote_banner": self.last_emote_banner,
            "history_logs": list(self.history_logs), "viewer_role": role,
        }

def ai_choose(ai_skills, ah, am, ph, pm, acts_left, r_num, unk_cnt=0, diff="normal"):
    if not ai_skills or acts_left <= 0: return None
    if diff == "easy" and random.random() < 0.45: return random.randrange(len(ai_skills))
    def sim(sk, a, b, c, d):
        if sk == "攻击": c -= b
        elif sk == "重击": c -= b + 3; b = max(0, b - 2)
        elif sk == "冲击": c -= 5
        elif sk == "计划": b += min(3, MAX_MP - b)
        elif sk == "治疗": a += min((b // 2) + 2, MAX_HP - a)
        elif sk == "爆破" and not can_demo_reforge(a, c):
            dm = max(1, b // 2); c, a = max(5, c - dm), a + min(dm, MAX_HP - a)
        elif sk == "掠夺":
            st = min(1, d); d, b = d - st, b + min(st, MAX_MP - b)
        elif sk == "侦察": c -= 2
        return a, b, c, d
    def eval_s(a, b, c, d, sp):
        if c <= 0: return 10000.0 - sp
        hw = 3.2 if a <= 9 else (2.3 if a <= 15 else 1.6)
        mw = 3.5 if (r_num >= MAX_ROUNDS - 1 and a == c) else max(0.3, min(1.8, (MAX_ROUNDS - r_num) * 0.25))
        return a * hw - c * (2.6 if c <= 10 else 2.0) + (b - d * 0.7) * mw - sp * 3.0
    best_s, best_i, lethal = eval_s(ah, am, ph, pm, 0), None, False
    def dfs(rem, a, b, c, d, acts, sp, first):
        nonlocal best_s, best_i, lethal
        if sp > 0:
            if c <= 0: lethal = True
            sc = eval_s(a, b, c, d, sp)
            if sc > best_s: best_s, best_i = sc, first
        if acts == 0 or c <= 0: return
        seen = set()
        for i in rem:
            sk = ai_skills[i]
            if sk in ("补给", "侦察") or sk in seen or (sk == "爆破" and can_demo_reforge(a, c)): continue
            seen.add(sk)
            na, nb, nc, nd = sim(sk, a, b, c, d)
            dfs([x for x in rem if x != i], na, nb, nc, nd, acts - 1, sp + 1, i if first is None else first)
    dfs(list(range(len(ai_skills))), ah, am, ph, pm, acts_left, 0, None)
    if not lethal:
        if "侦察" in ai_skills and (ph <= 2 or unk_cnt > 0 or len(ai_skills) <= 4): return ai_skills.index("侦察")
        if "补给" in ai_skills and len(ai_skills) <= MAX_SKILLS - 2: return ai_skills.index("补给")
        if "爆破" in ai_skills and can_demo_reforge(ah, ph) and len(ai_skills) <= 5: return ai_skills.index("爆破")
    return best_i

# ==================== LAN 联机通信 ====================
class JsonSocketPeer:
    def __init__(self, conn, on_msg, on_close):
        self.conn, self.on_msg, self.on_close, self.alive = conn, on_msg, on_close, True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        try:
            for line in self.conn.makefile("r", encoding="utf-8"):
                if not line: break
                if len(line) <= 8192:
                    self.on_msg(json.loads(line))
        except Exception:
            pass
        if self.alive:
            self.alive = False
            self.on_close()

    def send(self, obj):
        if not self.alive: return
        try:
            self.conn.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        except Exception:
            if self.alive:
                self.alive = False
                self.on_close()

    def close(self):
        self.alive = False
        try: self.conn.close()
        except Exception: pass

# ==================== Flet UI 主程序 ====================
def main(page: ft.Page):
    page.title = "Random Skill Duel"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = C_BG
    page.padding = 12
    page.scroll = ft.ScrollMode.AUTO

    state = {
        "lang": "zh", "diff": "normal", "nick": "", "mode": None,
        "game": None, "snap": None, "pass_pending": False,
        "srv_sock": None, "peer": None,
    }

    def open_dlg(dlg):
        if hasattr(page, "open"):
            page.open(dlg)
        else:
            page.overlay.append(dlg)
            dlg.open = True
            page.update()

    def close_dlg(dlg):
        if hasattr(page, "close"):
            page.close(dlg)
        else:
            dlg.open = False
            page.update()

    def cleanup_net():
        if state["peer"]:
            state["peer"].close()
            state["peer"] = None
        if state["srv_sock"]:
            try: state["srv_sock"].close()
            except Exception: pass
            state["srv_sock"] = None

    def broadcast_host():
        if state["mode"] == "host" and state["game"]:
            state["snap"] = state["game"].to_snapshot(0)
            if state["peer"]:
                state["peer"].send({"type": "state", "snap": state["game"].to_snapshot(1)})
            render_arena()

    def handle_action(act_type, idx=None, emote=None, from_role=0):
        if state["mode"] == "join":
            if state["peer"]:
                state["peer"].send({"type": act_type, "idx": idx, "emote": emote})
            return
        g = state["game"]
        if not g: return
        if act_type == "emote":
            g.last_emote_banner = f'{g.names[from_role]}: "{emote}"'
        elif g.phase == "combat":
            if act_type == "surrender":
                g.surrender(from_role)
            elif g.active_player == from_role:
                g.last_emote_banner = ""
                if act_type == "play" and idx is not None:
                    g.apply_skill(idx)
                elif act_type == "end":
                    g.end_turn()
                if state["mode"] == "2p" and g.phase == "combat" and g.active_player != from_role:
                    state["pass_pending"] = True
        if state["mode"] == "host":
            broadcast_host()
        else:
            role = g.active_player if state["mode"] == "2p" else 0
            state["snap"] = g.to_snapshot(role)
            render_arena()
            if state["mode"] == "ai" and g.phase == "combat" and g.active_player == 1:
                threading.Thread(target=run_ai_turn, daemon=True).start()

    def run_ai_turn():
        time.sleep(0.6)
        g = state["game"]
        if state["mode"] != "ai" or not g or g.phase != "combat" or g.active_player != 1:
            return
        ai, pl = g.players[1], g.players[0]
        unk = sum(1 for k in pl["known"] if not k)
        idx = ai_choose(ai["skills"], ai["hp"], ai["mp"], pl["hp"], pl["mp"], g.actions_left, g.round_num, unk, state["diff"])
        if idx is None: g.end_turn()
        else: g.apply_skill(idx)
        state["snap"] = g.to_snapshot(0)
        render_arena()
        if g.phase == "combat" and g.active_player == 1:
            run_ai_turn()

    # -------------------- 主菜单 --------------------
    def render_menu():
        cleanup_net()
        state["mode"] = None
        lang = state["lang"]
        li = 1 if lang == "en" else 0

        nick_tf = ft.TextField(value=state["nick"], label=tr("nick", lang), bgcolor=C_ELEV, border_color=C_BORDER, on_change=lambda e: state.update({"nick": e.control.value.strip()[:16]}))

        def set_diff(d):
            state["diff"] = d
            render_menu()

        diff_row = ft.Row([
            ft.ElevatedButton(
                tr(dk, lang), expand=True,
                bgcolor=C_WARN if state["diff"] == dk else C_ELEV,
                color=C_BG if state["diff"] == dk else C_SUB,
                on_click=lambda e, d=dk: set_diff(d),
            ) for dk in ("easy", "normal", "hard")
        ])

        def start_local(m):
            state["mode"] = m
            state["pass_pending"] = False
            p1 = state["nick"] or ("Player 1" if lang == "en" else "玩家 1")
            bot = random.choice(BOT_PERSONAS)[li]
            p2 = f"{bot} (AI)" if m == "ai" else ("Player 2" if lang == "en" else "玩家 2")
            state["game"] = GameState(p1, p2, lang)
            role = state["game"].active_player if m == "2p" else 0
            state["snap"] = state["game"].to_snapshot(role)
            render_arena()
            if m == "ai" and state["game"].active_player == 1:
                threading.Thread(target=run_ai_turn, daemon=True).start()

        def start_host(_):
            cleanup_net()
            state["mode"] = "host"
            ip = get_local_ip()
            wait_dlg = ft.AlertDialog(
                title=ft.Text(tr("host", lang)),
                content=ft.Text(f"IP: {ip}:{DEFAULT_PORT}\n" + ("Waiting for opponent..." if lang == "en" else "等待对手连接...")),
                actions=[ft.TextButton("Cancel", on_click=lambda e: (close_dlg(wait_dlg), cleanup_net()))],
            )
            open_dlg(wait_dlg)

            def accept_loop():
                try:
                    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    srv.bind(("0.0.0.0", DEFAULT_PORT))
                    srv.listen(1)
                    state["srv_sock"] = srv
                    conn, _ = srv.accept()
                    p1 = state["nick"] or ("Host" if lang == "en" else "房主")
                    state["game"] = GameState(p1, "Guest", lang)
                    def on_msg(msg):
                        if msg.get("type") == "hello":
                            state["game"].names[1] = msg.get("nick") or "Guest"
                            broadcast_host()
                        else:
                            handle_action(msg.get("type"), msg.get("idx"), msg.get("emote"), from_role=1)
                    state["peer"] = JsonSocketPeer(conn, on_msg, lambda: render_menu())
                    close_dlg(wait_dlg)
                    broadcast_host()
                except Exception:
                    pass
            threading.Thread(target=accept_loop, daemon=True).start()

        def start_join(_):
            ip_tf = ft.TextField(label="Host IP", value="192.168.1.")
            def do_join(_):
                host_ip = ip_tf.value.strip()
                close_dlg(join_dlg)
                def connect_th():
                    try:
                        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        s.settimeout(5)
                        s.connect((host_ip, DEFAULT_PORT))
                        s.settimeout(None)
                        state["mode"] = "join"
                        def on_msg(msg):
                            if msg.get("type") == "state":
                                state["snap"] = msg["snap"]
                                render_arena()
                        state["peer"] = JsonSocketPeer(s, on_msg, lambda: render_menu())
                        state["peer"].send({"type": "hello", "nick": state["nick"] or "Guest"})
                    except Exception:
                        pass
                threading.Thread(target=connect_th, daemon=True).start()
            join_dlg = ft.AlertDialog(
                title=ft.Text(tr("join", lang)),
                content=ip_tf,
                actions=[ft.TextButton("OK", on_click=do_join)],
            )
            open_dlg(join_dlg)

        skill_cards = [
            ft.Container(
                bgcolor=C_PANEL, border_radius=8, padding=10, width=165,
                content=ft.Column([
                    ft.Text(f"{m['name'][li]} [{m['tag'][li]}]", color=m["hex"], weight=ft.FontWeight.BOLD, size=13),
                    ft.Text(m["desc"][li].replace("\n", " "), color=C_SUB, size=11),
                ], spacing=4)
            ) for m in SKILL_DB.values()
        ]

        page.controls.clear()
        page.add(
            ft.Row([
                ft.ElevatedButton("中文 / EN", bgcolor=C_ELEV, color=C_MP, on_click=lambda e: (state.update({"lang": "en" if lang == "zh" else "zh"}), render_menu())),
                ft.Text(f"IP: {get_local_ip()}", color=C_HP, size=12),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Text(tr("title", lang), size=24, weight=ft.FontWeight.BOLD, color=C_TEXT, text_align=ft.TextAlign.CENTER),
            nick_tf,
            diff_row,
            ft.Row([
                ft.ElevatedButton(tr("ai", lang), expand=True, bgcolor="#2563eb", color=C_TEXT, on_click=lambda e: start_local("ai")),
                ft.ElevatedButton(tr("p2", lang), expand=True, bgcolor="#059669", color=C_TEXT, on_click=lambda e: start_local("2p")),
            ]),
            ft.Row([
                ft.ElevatedButton(tr("host", lang), expand=True, bgcolor=C_ELEV, color=C_TEXT, on_click=start_host),
                ft.ElevatedButton(tr("join", lang), expand=True, bgcolor=C_ELEV, color=C_TEXT, on_click=start_join),
            ]),
            ft.Text(tr("sheet", lang), size=14, color=C_SUB, weight=ft.FontWeight.BOLD),
            ft.Row(skill_cards, wrap=True, spacing=8, run_spacing=8),
        )
        page.update()

    # -------------------- 战场界面 --------------------
    def render_arena():
        snap = state["snap"]
        if not snap: return
        lang = state["lang"]
        li = 1 if lang == "en" else 0
        role = snap["viewer_role"]
        opp = 1 - role
        my_turn = (snap["phase"] == "combat" and snap["active_player"] == role)

        if state["mode"] == "2p" and state["pass_pending"] and snap["phase"] == "combat":
            page.controls.clear()
            page.add(ft.Container(
                expand=True, alignment=ft.alignment.center, padding=40,
                content=ft.Column([
                    ft.Text(f"请交给【{snap['names'][role]}】" if lang == "zh" else f"Pass to [{snap['names'][role]}]", size=22, weight=ft.FontWeight.BOLD),
                    ft.ElevatedButton("点击查看手牌" if lang == "zh" else "Tap to view hand", bgcolor=C_HP, color=C_BG, on_click=lambda e: (state.update({"pass_pending": False}), render_arena())),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=20)
            ))
            page.update()
            return

        def open_log(_):
            dlg = ft.AlertDialog(
                title=ft.Text(tr("log", lang)),
                content=ft.Column([ft.Text(t, size=12, color=C_SUB) for t in reversed(snap["history_logs"])], scroll=ft.ScrollMode.AUTO, height=300),
                actions=[ft.TextButton("OK", on_click=lambda e: close_dlg(dlg))],
            )
            open_dlg(dlg)

        def open_emote(_):
            def send_em(txt):
                close_dlg(dlg)
                handle_action("emote", emote=txt, from_role=role)
            dlg = ft.AlertDialog(
                title=ft.Text(tr("emote", lang)),
                content=ft.Row([ft.ElevatedButton(em[li], on_click=lambda e, t=em[li]: send_em(t)) for em in EMOTES], wrap=True, width=320),
            )
            open_dlg(dlg)

        opp_cards_str = " ".join(f"[{sk_name(s, lang)}]" if s != "???" else "[?]" for s in snap["skills"][opp])
        has_unk = any(not k for k in snap["known"][opp])

        hand_widgets = []
        for idx, sk in enumerate(snap["skills"][role]):
            meta = SKILL_DB[sk]
            is_new = snap["new_flags"][role][idx]
            is_known = snap["known"][role][idx]
            tag_txt = "NEW" if is_new else (("SEEN" if lang == "en" else "已暴露") if is_known else meta["tag"][li])
            tag_col = C_WARN if is_new else (C_INTEL if is_known else meta["hex"])
            prev = get_live_preview(sk, snap["mp"][role], snap["hp"][role], snap["hp"][opp], has_unk, lang)
            card = ft.Container(
                width=112, height=154, bgcolor=C_CARD if my_turn else C_PANEL,
                border=ft.border.all(2 if is_new else 1, meta["hex"] if is_new else C_BORDER),
                border_radius=10, padding=8, opacity=1.0 if my_turn else 0.5,
                on_click=(lambda e, i=idx: handle_action("play", idx=i, from_role=role)) if my_turn else None,
                content=ft.Column([
                    ft.Text(tag_txt, size=10, color=tag_col, weight=ft.FontWeight.BOLD),
                    ft.Text(meta["name"][li], size=15, color=C_TEXT, weight=ft.FontWeight.BOLD),
                    ft.Text(meta["desc"][li], size=10, color=C_SUB, text_align=ft.TextAlign.CENTER),
                    ft.Text(prev, size=11, color=meta["hex"], weight=ft.FontWeight.BOLD),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            )
            hand_widgets.append(card)

        stage_col = [ft.Text(snap["winner_text"] if snap["phase"] == "ended" else (snap["last_emote_banner"] or snap["last_action_log"]), size=15, weight=ft.FontWeight.BOLD)]
        if snap["phase"] == "ended" and state["mode"] in ("ai", "2p"):
            stage_col.append(ft.ElevatedButton(tr("again", lang), bgcolor=C_HP, color=C_BG, on_click=lambda e: (state["game"].reset(), state.update({"snap": state["game"].to_snapshot(state["game"].active_player if state["mode"] == "2p" else 0), "pass_pending": False}), render_arena())))
        elif snap["last_draw"]:
            stage_col.append(ft.Text(snap["last_draw"], size=12, color=C_WARN))

        page.controls.clear()
        page.add(
            ft.Row([
                ft.Text(f"R{snap['round_num']}/{MAX_ROUNDS} · {snap['names'][snap['active_player']]} · {snap['actions_left']}/{snap['max_actions']}", weight=ft.FontWeight.BOLD, size=13, color=C_HP),
                ft.Row([
                    ft.TextButton(tr("emote", lang), on_click=open_emote),
                    ft.TextButton(tr("log", lang), on_click=open_log),
                    ft.TextButton(tr("surrender", lang), on_click=lambda e: handle_action("surrender", from_role=role)),
                    ft.TextButton(tr("menu", lang), on_click=lambda e: render_menu()),
                ], spacing=0),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            ft.Container(
                bgcolor=C_PANEL, border_radius=10, padding=12,
                content=ft.Column([
                    ft.Row([
                        ft.Text(snap["names"][opp], weight=ft.FontWeight.BOLD, size=15),
                        ft.Text(f"{max(0, snap['hp'][opp])}/{MAX_HP} HP  ·  {snap['mp'][opp]}/{MAX_MP} MP", color=C_HP, weight=ft.FontWeight.BOLD),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.ProgressBar(value=max(0, min(1, snap["hp"][opp] / MAX_HP)), color=C_HP, bgcolor=C_ELEV),
                    ft.Text(f"手牌 ({len(snap['skills'][opp])}): {opp_cards_str}", size=11, color=C_INTEL),
                ], spacing=6),
            ),
            ft.Container(
                bgcolor=C_ELEV, border_radius=10, padding=12, alignment=ft.alignment.center,
                content=ft.Column(stage_col, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6),
            ),
            ft.Container(
                bgcolor=C_PANEL, border_radius=10, padding=12,
                content=ft.Column([
                    ft.Row([
                        ft.Text(snap["names"][role], weight=ft.FontWeight.BOLD, size=15),
                        ft.Text(f"{max(0, snap['hp'][role])}/{MAX_HP} HP  ·  {snap['mp'][role]}/{MAX_MP} MP", color=C_HP, weight=ft.FontWeight.BOLD),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.ProgressBar(value=max(0, min(1, snap["hp"][role] / MAX_HP)), color=C_HP, bgcolor=C_ELEV),
                    ft.Row([
                        ft.Text("点击卡牌出招" if my_turn else "等待对手...", size=12, color=C_SUB),
                        ft.ElevatedButton(tr("end_turn", lang), bgcolor=C_ELEV, color=C_WARN, disabled=not my_turn, on_click=lambda e: handle_action("end", from_role=role)),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ], spacing=6),
            ),
            ft.Row(hand_widgets, scroll=ft.ScrollMode.AUTO, spacing=10),
        )
        page.update()

    render_menu()

ft.run(main)
