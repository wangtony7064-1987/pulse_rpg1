# -*- coding: utf-8 -*-
import random, json, os
import streamlit as st
from dataclasses import dataclass, field, asdict
from typing import Dict, List

# -----------------------------
# 数据结构
# -----------------------------
MERIDIANS_ORDER = ["前胸", "双臂", "后背", "头部"]

MERIDIAN_SKILLS = {
    "前胸": ["护体光脉", "脉心爆裂"],
    "双臂": ["脉冲拳", "裂脉斩"],
    "后背": ["背脉冲击波", "背脉之翼"],
    "头部": ["灵识冲击", "幻象干扰"],
}

SKILL_BASE = {
    "护体光脉": {"type": "def", "shield": 8, "cost": 6},
    "脉心爆裂": {"type": "atk", "dmg": 20, "cost": 18, "unstable": True},
    "脉冲拳": {"type": "atk", "dmg": 10, "cost": 6},
    "裂脉斩": {"type": "atk", "dmg": 14, "cost": 9},
    "背脉冲击波": {"type": "atk", "dmg": 18, "cost": 12},
    "背脉之翼": {"type": "util", "cost": 8},
    "灵识冲击": {"type": "atk", "dmg": 12, "cost": 10, "stun": 0.25},
    "幻象干扰": {"type": "util", "cost": 10, "weaken": 0.3},
}

STAGES = ["初脉境", "聚脉境", "背脉境", "灵脉境", "四脉合一", "天脉境"]
SAVE_FILE = "save.json"

# -----------------------------
# 角色类
# -----------------------------
@dataclass
class MeridianState:
    opened: bool = False
    stability: float = 0.3
    xp: int = 0

@dataclass
class Character:
    name: str
    max_hp: int = 100
    hp: int = 100
    max_qi: int = 50
    qi: int = 50
    base_atk: int = 6
    base_def: int = 2
    meridians: Dict[str, MeridianState] = field(default_factory=lambda: {
        k: MeridianState() for k in MERIDIANS_ORDER
    })
    bag_skills: List[str] = field(default_factory=list)
    stage_index: int = 0
    resonance: bool = False

    def alive(self): return self.hp > 0
    @property
    def stage(self): return STAGES[self.stage_index]

# -----------------------------
# 敌人类
# -----------------------------
@dataclass
class Enemy:
    name: str
    hp: int
    atk: int
    deff: int
    stun: bool = False
    weaken_factor: float = 0.0
    alive: bool = True

# -----------------------------
# 存档
# -----------------------------
def save_game(hero: Character, log_list: List[str]):
    data = asdict(hero)
    for k,v in hero.meridians.items():
        data["meridians"][k] = asdict(v)
    data["log_list"] = log_list
    with open(SAVE_FILE,"w",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)

def load_game():
    if not os.path.exists(SAVE_FILE):
        return None, []
    with open(SAVE_FILE,"r",encoding="utf-8") as f:
        data = json.load(f)
    hero = Character(name=data["name"])
    hero.__dict__.update({k:v for k,v in data.items() if k!="meridians" and k!="log_list"})
    for k,m in data["meridians"].items():
        hero.meridians[k] = MeridianState(**m)
    log_list = data.get("log_list", [])
    return hero, log_list

# -----------------------------
# 游戏逻辑
# -----------------------------
def cultivate(hero: Character):
    gain = random.randint(6,12)
    hero.qi = min(hero.max_qi, hero.qi+gain)
    hero.hp = min(hero.max_hp, hero.hp+5)
    return f"你静坐修炼，灵息+{gain}，生命微微恢复。"

def open_meridian(hero: Character, name: str):
    if name not in MERIDIANS_ORDER:
        return "无效脉络。"
    idx = MERIDIANS_ORDER.index(name)
    for pre in MERIDIANS_ORDER[:idx]:
        if not hero.meridians[pre].opened:
            return f"必须先开启『{pre}』脉络。"
    m = hero.meridians[name]
    if m.opened: return f"{name}已开启。"
    m.opened = True
    hero.bag_skills.extend(MERIDIAN_SKILLS[name])
    hero.max_hp += 10
    hero.hp = hero.max_hp
    return f"成功开启{name}！获得技能：{', '.join(MERIDIAN_SKILLS[name])}"

def try_resonance(hero: Character):
    if not all(m.opened for m in hero.meridians.values()):
        return "四脉未全部开启，无法共鸣。"
    if hero.resonance:
        return "已处于四脉共鸣状态。"
    chance = 0.7
    if random.random()<chance:
        hero.resonance = True
        hero.stage_index = 4
        hero.max_hp += 40
        hero.hp = hero.max_hp
        hero.max_qi += 30
        hero.qi = hero.max_qi
        return "四脉共鸣成功！战力大幅提升。"
    else:
        hero.hp = max(1, hero.hp-20)
        return "共鸣失败，脉络失衡，受到伤害。"

# -----------------------------
# 战斗系统
# -----------------------------
def battle(hero: Character, enemy: Enemy, log_list: List[str]):
    log_list.append(f"⚔ 战斗开始：{hero.name} VS {enemy.name}")
    while hero.alive() and enemy.hp>0:
        skill_options = hero.bag_skills.copy()
        skill_options.insert(0,"普攻")
        choice = st.selectbox(f"选择技能攻击 {enemy.name}", skill_options, key=random.random())
        if choice:
            if choice=="普攻":
                dmg = max(1, hero.base_atk - enemy.deff)
                enemy.hp = max(0, enemy.hp-dmg)
                log_list.append(f"你使用普攻，对{enemy.name}造成 {dmg} 伤害")
            else:
                info = SKILL_BASE[choice]
                cost = info.get("cost",6)
                if hero.qi<cost:
                    log_list.append("灵息不足，技能失败")
                else:
                    hero.qi -= cost
                    if info["type"]=="atk":
                        dmg = int(info.get("dmg",10)+hero.base_atk)
                        dmg = max(1,dmg-enemy.deff)
                        enemy.hp = max(0,enemy.hp-dmg)
                        log_list.append(f"你使用{choice}，造成{dmg}伤害")
                    elif info["type"]=="def":
                        heal = info.get("shield",8)
                        hero.hp = min(hero.max_hp,hero.hp+heal)
                        log_list.append(f"你使用{choice}，回复{heal}生命")
        if enemy.hp>0:
            dmg = max(1, enemy.atk - hero.base_def)
            hero.hp = max(0, hero.hp-dmg)
            log_list.append(f"{enemy.name}攻击，造成{dmg}伤害")
        if hero.hp<=0:
            log_list.append(f"× 你被{enemy.name}击败")
            return False
        if enemy.hp<=0:
            log_list.append(f"◎ 你战胜了{enemy.name}！")
            return True
        st.button("继续回合")  # 手机滚动操作

# -----------------------------
# Streamlit界面
# -----------------------------
st.set_page_config(page_title="脉络修炼RPG", page_icon="⚡")
st.title("⚡ 脉络修炼RPG（手机/电脑通用）")

if "hero" not in st.session_state:
    hero, log_list = load_game()
    if hero:
        st.session_state.hero = hero
        st.session_state.log_list = log_list
        st.success("已加载存档")
    else:
        st.session_state.hero = Character("林烬")
        st.session_state.log_list = []
        st.info("新修炼者诞生")

hero = st.session_state.hero

# 页面顶部显示状态
st.subheader(f"角色：{hero.name} ｜ 境界：{hero.stage}")
st.write(f"HP {hero.hp}/{hero.max_hp} ｜ QI {hero.qi}/{hero.max_qi}")
st.write("已开脉络：" + "、".join([k for k,v in hero.meridians.items() if v.opened]) or "无")
st.write("技能：" + ("、".join(hero.bag_skills) if hero.bag_skills else "无"))

# 修炼/开脉/共鸣
if st.button("修炼"):
    st.write(cultivate(hero))

meridian_choice = st.selectbox("选择脉络开启", MERIDIANS_ORDER)
if st.button("开启脉络"):
    st.write(open_meridian(hero, meridian_choice))

if st.button("尝试四脉共鸣"):
    st.write(try_resonance(hero))

# 战斗
st.markdown("---")
st.subheader("挑战敌人")
enemy_options = ["林狂","石傀","宗门危机","天下大会"]
enemy_choice = st.selectbox("选择敌人", enemy_options)

if st.button("开始战斗"):
    if enemy_choice=="林狂":
        e = Enemy("林狂",hp=80,atk=10,deff=3)
    elif enemy_choice=="石傀":
        e = Enemy("石傀",hp=90,atk=11,deff=4)
    elif enemy_choice=="宗门危机":
        e = Enemy("黑甲修士",hp=120,atk=13,deff=5)
    else:
        e = Enemy("域内魁首",hp=140,atk=15,deff=6)
    st.session_state.log_list = []
    battle(hero,e,st.session_state.log_list)

# 显示战斗日志
st.text_area("战斗日志", value="\n".join(st.session_state.log_list), height=300)

# 保存进度
if st.button("保存进度"):
    save_game(hero, st.session_state.log_list)
    st.success("已保存存档")
