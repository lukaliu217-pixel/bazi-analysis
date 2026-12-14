#!/usr/bin/env python3
"""
八字排盘核心计算引擎 (Zero-dependency Python 3)
功能：
- 高精度太阳黄经与二十四节气计算（用于精准判定年柱立春交节、月柱十二节交节与大运起运时间）
- 真太阳时换算（经度时差 + 均时差 Equation of Time）
- 四柱排盘（支持传统23点换日与早晚子时区分模式）
- 地支藏干（本气/中气/余气）、十神、十二长生、纳音、旬空（空亡）
- 常用神煞（天乙贵人、文昌、驿马、桃花、华盖、羊刃、禄神、将星、魁罡、天德/月德贵人等）
- 大运排布（顺逆判定、精确起运岁数与公历年份）与流年辅助
- 五行力量初步统计与月令旺衰状态

用法示例：
  python3 bazi_chart.py --date 1995-08-15 --time 14:30 --gender male
  python3 bazi_chart.py --date 1995-08-15 --time 14:30 --gender female --longitude 113.625 --tz 8 --format json
"""

import argparse
import datetime
import json
import math
import sys
from typing import Dict, List, Optional, Tuple

# ============================================================================
# 基础常量表
# ============================================================================

STEMS = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
BRANCHES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]

STEM_ELEMENT = ["木", "木", "火", "火", "土", "土", "金", "金", "水", "水"]
STEM_YINYANG = ["阳", "阴", "阳", "阴", "阳", "阴", "阳", "阴", "阳", "阴"]

BRANCH_ELEMENT = ["水", "土", "木", "木", "土", "火", "火", "土", "金", "金", "土", "水"]
BRANCH_YINYANG = ["阳", "阴", "阳", "阴", "阳", "阴", "阳", "阴", "阳", "阴", "阳", "阴"]

# 地支藏干（按 本气、中气、余气 顺序）
HIDDEN_STEMS = {
    "子": [("癸", "本气")],
    "丑": [("己", "本气"), ("癸", "中气"), ("辛", "余气")],
    "寅": [("甲", "本气"), ("丙", "中气"), ("戊", "余气")],
    "卯": [("乙", "本气")],
    "辰": [("戊", "本气"), ("乙", "中气"), ("癸", "余气")],
    "巳": [("丙", "本气"), ("庚", "中气"), ("戊", "余气")],
    "午": [("丁", "本气"), ("己", "中气")],
    "未": [("己", "本气"), ("丁", "中气"), ("乙", "余气")],
    "申": [("庚", "本气"), ("壬", "中气"), ("戊", "余气")],
    "酉": [("辛", "本气")],
    "戌": [("戊", "本气"), ("辛", "中气"), ("丁", "余气")],
    "亥": [("壬", "本气"), ("甲", "中气")],
}

# 五行生克索引：木0 火1 土2 金3 水4
ELEMENT_IDX = {"木": 0, "火": 1, "土": 2, "金": 3, "水": 4}

# 十神名称：(关系差, 同阴阳为True/异阴阳为False)
TEN_GODS_MAP = {
    (0, True): "比肩",
    (0, False): "劫财",
    (1, True): "食神",
    (1, False): "伤官",
    (2, True): "偏财",
    (2, False): "正财",
    (3, True): "七杀",
    (3, False): "正官",
    (4, True): "偏印",
    (4, False): "正印",
}

# 六十甲子纳音（每两年/两干支同纳音，共30组）
NAYIN_30 = [
    "海中金", "炉中火", "大林木", "路旁土", "剑锋金",
    "山头火", "涧下水", "城头土", "白蜡金", "杨柳木",
    "泉中水", "屋上土", "霹雳火", "松柏木", "长流水",
    "沙中金", "山下火", "平地木", "壁上土", "金箔金",
    "覆灯火", "天河水", "大驿土", "钗钏金", "桑柘木",
    "大溪水", "沙中土", "天上火", "石榴木", "大海水",
]

# 十二长生（阳干顺行，阴干逆行）
LIFE_STAGES = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]
# 各天干长生起始地支索引（子0..亥11）
LIFE_STAGE_START = {
    0: 11,  # 甲 -> 亥
    1: 6,   # 乙 -> 午（逆）
    2: 2,   # 丙 -> 寅
    3: 9,   # 丁 -> 酉（逆）
    4: 2,   # 戊 -> 寅（火土同宫）
    5: 9,   # 己 -> 酉（逆）
    6: 5,   # 庚 -> 巳
    7: 0,   # 辛 -> 子（逆）
    8: 8,   # 壬 -> 申
    9: 3,   # 癸 -> 卯（逆）
}

# 十二节气（仅含“节”，用于划分八字月令）
# (名称, 太阳黄经度, 月支索引[子0..亥11], 月序[寅0..丑11])
JIE_TERMS = [
    ("立春", 315.0, 2, 0),
    ("惊蛰", 345.0, 3, 1),
    ("清明", 15.0, 4, 2),
    ("立夏", 45.0, 5, 3),
    ("芒种", 75.0, 6, 4),
    ("小暑", 105.0, 7, 5),
    ("立秋", 135.0, 8, 6),
    ("白露", 165.0, 9, 7),
    ("寒露", 195.0, 10, 8),
    ("立冬", 225.0, 11, 9),
    ("大雪", 255.0, 0, 10),
    ("小寒", 285.0, 1, 11),
]

# 四季五行旺相休囚死（按月支）
SEASON_STATE = {
    "寅": {"木": "旺", "火": "相", "水": "休", "金": "囚", "土": "死"},
    "卯": {"木": "旺", "火": "相", "水": "休", "金": "囚", "土": "死"},
    "巳": {"火": "旺", "土": "相", "木": "休", "水": "囚", "金": "死"},
    "午": {"火": "旺", "土": "相", "木": "休", "水": "囚", "金": "死"},
    "申": {"金": "旺", "水": "相", "土": "休", "火": "囚", "木": "死"},
    "酉": {"金": "旺", "水": "相", "土": "休", "火": "囚", "木": "死"},
    "亥": {"水": "旺", "木": "相", "金": "休", "土": "囚", "火": "死"},
    "子": {"水": "旺", "木": "相", "金": "休", "土": "囚", "火": "死"},
    "辰": {"土": "旺", "金": "相", "火": "休", "木": "囚", "水": "死"},
    "未": {"土": "旺", "金": "相", "火": "休", "木": "囚", "水": "死"},
    "戌": {"土": "旺", "金": "相", "火": "休", "木": "囚", "水": "死"},
    "丑": {"土": "旺", "金": "相", "火": "休", "木": "囚", "水": "死"},
}


# ============================================================================
# 天文与节气计算（Jean Meeus 算法）
# ============================================================================

def datetime_to_jd(dt_utc: datetime.datetime) -> float:
    """UTC datetime 转儒略日 (JD)"""
    y = dt_utc.year
    m = dt_utc.month
    d = dt_utc.day + (
        dt_utc.hour + (dt_utc.minute + (dt_utc.second + dt_utc.microsecond / 1e6) / 60.0) / 60.0
    ) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + (a // 4)
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def jd_to_datetime_utc(jd: float) -> datetime.datetime:
    """儒略日 (JD) 转 UTC datetime"""
    jd += 0.5
    z = int(jd)
    f = jd - z
    if z < 2299161:
        a = z
    else:
        alpha = int((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - (alpha // 4)
    b = a + 1524
    c = int((b - 122.1) / 365.25)
    d = int(365.25 * c)
    e = int((b - d) / 30.6001)
    day_float = b - d - int(30.6001 * e) + f
    day = int(day_float)
    frac = day_float - day
    month = e - 1 if e < 14 else e - 13
    year = c - 4716 if month > 2 else c - 4715
    total_seconds = round(frac * 86400)
    base = datetime.datetime(year, month, day, tzinfo=datetime.timezone.utc)
    return base + datetime.timedelta(seconds=total_seconds)


def delta_t_seconds(year: float) -> float:
    """近似 ΔT (TT - UT1) 秒数，覆盖 1900-2100"""
    if year < 1900:
        return 0.0
    if year < 2005:
        t = year - 2000.0
        return 63.86 + 0.3345 * t - 0.060374 * t * t + 0.0017275 * t**3
    if year <= 2050:
        t = year - 2000.0
        return 62.92 + 0.32217 * t + 0.005589 * t * t
    t = year - 2000.0
    return -20.0 + 32.0 * ((year - 1820.0) / 100.0) ** 2 - 0.5628 * (2150.0 - year)


def solar_apparent_longitude(jd_ut: float) -> float:
    """计算太阳视黄经（度，0~360）"""
    year_approx = 2000.0 + (jd_ut - 2451545.0) / 365.25
    jde = jd_ut + delta_t_seconds(year_approx) / 86400.0
    t = (jde - 2451545.0) / 36525.0

    # 太阳平黄经 L0 与平近点角 M
    l0 = (280.46646 + 36000.76983 * t + 0.0003032 * t * t) % 360.0
    m = (357.52911 + 35999.05029 * t - 0.0001537 * t * t) % 360.0
    m_rad = math.radians(m)

    # 中心差 C
    c = (
        (1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(m_rad)
        + (0.019993 - 0.000101 * t) * math.sin(2 * m_rad)
        + 0.000289 * math.sin(3 * m_rad)
    )
    true_lon = l0 + c

    # 章动与光行差修正
    omega = math.radians(125.04 - 1934.136 * t)
    apparent_lon = true_lon - 0.00569 - 0.00478 * math.sin(omega)
    return apparent_lon % 360.0


def find_solar_term_jd(year: int, target_lon: float) -> float:
    """给定公历年份与目标黄经，求解该年对应节气的 UTC 儒略日"""
    # 估算初始月份：春分0°约3月21日
    days_from_vernal = ((target_lon) % 360.0) / 360.0 * 365.2422
    # 3月21日约为年内第80天
    est_day_of_year = 80.0 + days_from_vernal
    if est_day_of_year > 365.2422:
        est_day_of_year -= 365.2422
    jan1 = datetime.datetime(year, 1, 1, tzinfo=datetime.timezone.utc)
    jd = datetime_to_jd(jan1) + est_day_of_year - 1.0

    # 牛顿迭代收敛至 < 1e-7 天（约 0.01 秒）
    for _ in range(12):
        lon = solar_apparent_longitude(jd)
        diff = (target_lon - lon + 180.0) % 360.0 - 180.0
        if abs(diff) < 1e-7:
            break
        # 太阳日均黄经变化约 0.985647°/天
        jd += diff / 0.985647
    return jd


def equation_of_time_minutes(jd_ut: float) -> float:
    """计算均时差（真太阳时 - 平太阳时，单位：分钟）"""
    t = (jd_ut - 2451545.0) / 36525.0
    l0 = math.radians((280.46646 + 36000.76983 * t) % 360.0)
    m = math.radians((357.52911 + 35999.05029 * t) % 360.0)
    e = 0.016708634 - 0.000042037 * t
    eps = math.radians(23.439291 - 0.0130042 * t)
    y = math.tan(eps / 2.0) ** 2
    eot_rad = (
        y * math.sin(2 * l0)
        - 2 * e * math.sin(m)
        + 4 * e * y * math.sin(m) * math.cos(2 * l0)
        - 0.5 * y * y * math.sin(4 * l0)
        - 1.25 * e * e * math.sin(2 * m)
    )
    return math.degrees(eot_rad) * 4.0


def get_surrounding_jies(jd_ut: float, ref_year: int) -> Tuple[dict, dict]:
    """找到给定时刻前一个与后一个“节”（用于月柱与大运起运）"""
    candidates = []
    for y in (ref_year - 1, ref_year, ref_year + 1):
        for name, lon, branch_idx, month_order in JIE_TERMS:
            t_jd = find_solar_term_jd(y, lon)
            candidates.append({
                "name": name,
                "lon": lon,
                "branch_idx": branch_idx,
                "month_order": month_order,
                "jd": t_jd,
                "utc": jd_to_datetime_utc(t_jd),
            })
    candidates.sort(key=lambda x: x["jd"])

    prev_jie = None
    next_jie = None
    for i, item in enumerate(candidates):
        if item["jd"] <= jd_ut:
            prev_jie = item
        else:
            next_jie = item
            break
    return prev_jie, next_jie


# ============================================================================
# 八字核心推导函数
# ============================================================================

def get_ten_god(day_stem_idx: int, target_stem_idx: int) -> str:
    """计算目标天干相对于日主的十神"""
    day_el = ELEMENT_IDX[STEM_ELEMENT[day_stem_idx]]
    tgt_el = ELEMENT_IDX[STEM_ELEMENT[target_stem_idx]]
    diff = (tgt_el - day_el) % 5
    same_yy = (day_stem_idx % 2) == (target_stem_idx % 2)
    return TEN_GODS_MAP[(diff, same_yy)]


def get_sexagenary_index(stem_idx: int, branch_idx: int) -> int:
    """由天干(0-9)、地支(0-11)求六十甲子序号(0-59)"""
    for i in range(60):
        if i % 10 == stem_idx and i % 12 == branch_idx:
            return i
    raise ValueError(f"无效干支组合: {stem_idx}, {branch_idx}")


def get_nayin(stem_idx: int, branch_idx: int) -> str:
    return NAYIN_30[get_sexagenary_index(stem_idx, branch_idx) // 2]


def get_kongwang(stem_idx: int, branch_idx: int) -> List[str]:
    """计算该柱所在旬的空亡地支"""
    # 旬首地支索引 = (branch_idx - stem_idx) % 12
    xun_start_branch = (branch_idx - stem_idx) % 12
    kw1 = (xun_start_branch - 2) % 12
    kw2 = (xun_start_branch - 1) % 12
    return [BRANCHES[kw1], BRANCHES[kw2]]


def get_life_stage(day_stem_idx: int, branch_idx: int) -> str:
    """计算日主在某地支的十二长生状态"""
    start = LIFE_STAGE_START[day_stem_idx]
    if day_stem_idx % 2 == 0:  # 阳干顺行
        offset = (branch_idx - start) % 12
    else:  # 阴干逆行
        offset = (start - branch_idx) % 12
    return LIFE_STAGES[offset]


def gregorian_to_jdn(year: int, month: int, day: int) -> int:
    """公历年月日转儒略日数 (JDN)，用于精确计算日柱"""
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    return day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def compute_shensha(pillars: Dict[str, Tuple[int, int]]) -> Dict[str, List[str]]:
    """计算四柱常用神煞"""
    y_s, y_b = pillars["year"]
    m_s, m_b = pillars["month"]
    d_s, d_b = pillars["day"]
    h_s, h_b = pillars["hour"]

    result = {k: [] for k in ["year", "month", "day", "hour"]}

    # 天乙贵人（以日干、年干查四柱地支）
    tianyi_map = {
        0: [1, 7], 4: [1, 7], 6: [1, 7],  # 甲戊庚 -> 丑未
        1: [0, 8], 5: [0, 8],              # 乙己 -> 子申
        2: [11, 9], 3: [11, 9],            # 丙丁 -> 亥酉
        8: [3, 5], 9: [3, 5],              # 壬癸 -> 卯巳
        7: [2, 6],                         # 辛 -> 寅午
    }
    # 文昌贵人（以日干查）
    wenchang_map = {0: 5, 1: 6, 2: 8, 3: 9, 4: 8, 5: 9, 6: 11, 7: 0, 8: 2, 9: 3}
    # 禄神（以日干查）
    lushen_map = {0: 2, 1: 3, 2: 5, 3: 6, 4: 5, 5: 6, 6: 8, 7: 9, 8: 11, 9: 0}
    # 羊刃（以日干查，主要看阳干，阴干亦附参考）
    yangren_map = {0: 3, 1: 4, 2: 6, 3: 7, 4: 6, 5: 7, 6: 9, 7: 10, 8: 0, 9: 1}

    # 三合局查驿马、桃花、华盖、将星（以年支和日支查）
    def sanhe_group(b: int) -> str:
        if b in (8, 0, 4):
            return "申子辰"
        if b in (2, 6, 10):
            return "寅午戌"
        if b in (5, 9, 1):
            return "巳酉丑"
        return "亥卯未"

    yima_map = {"申子辰": 2, "寅午戌": 8, "巳酉丑": 11, "亥卯未": 5}
    taohua_map = {"申子辰": 9, "寅午戌": 3, "巳酉丑": 6, "亥卯未": 0}
    huagai_map = {"申子辰": 4, "寅午戌": 10, "巳酉丑": 1, "亥卯未": 7}
    jiangxing_map = {"申子辰": 0, "寅午戌": 6, "巳酉丑": 9, "亥卯未": 3}

    # 天德贵人（以月支查四柱天干/地支，此处按天干为主）
    tiande_stem_map = {
        2: 3, 4: 8, 5: 7, 7: 0, 8: 9, 10: 2, 11: 1, 1: 6  # 寅丁辰壬巳辛未甲申癸戌丙亥乙丑庚
    }
    # 月德贵人（以月支三合查天干）
    yuede_stem_map = {"寅午戌": 2, "申子辰": 8, "亥卯未": 0, "巳酉丑": 6}

    # 魁罡日
    kuigang_days = {(6, 4), (6, 10), (8, 4), (4, 10)}  # 庚辰、庚戌、壬辰、戊戌
    if (d_s, d_b) in kuigang_days:
        result["day"].append("魁罡")

    y_grp = sanhe_group(y_b)
    d_grp = sanhe_group(d_b)
    m_grp = sanhe_group(m_b)

    for pname, (ps, pb) in pillars.items():
        tags = result[pname]
        if pb in tianyi_map[d_s] or pb in tianyi_map[y_s]:
            tags.append("天乙贵人")
        if pb == wenchang_map[d_s]:
            tags.append("文昌贵人")
        if pb == lushen_map[d_s]:
            tags.append("禄神")
        if pb == yangren_map[d_s] and d_s % 2 == 0:
            tags.append("羊刃")
        if pb in (yima_map[y_grp], yima_map[d_grp]):
            tags.append("驿马")
        if pb in (taohua_map[y_grp], taohua_map[d_grp]):
            tags.append("桃花")
        if pb in (huagai_map[y_grp], huagai_map[d_grp]):
            tags.append("华盖")
        if pb in (jiangxing_map[y_grp], jiangxing_map[d_grp]):
            tags.append("将星")
        if m_b in tiande_stem_map and ps == tiande_stem_map[m_b]:
            tags.append("天德贵人")
        if ps == yuede_stem_map[m_grp]:
            tags.append("月德贵人")

    return result


def calculate_bazi(
    date_str: str,
    time_str: str,
    gender: str,
    tz_offset: float = 8.0,
    longitude: Optional[float] = None,
    late_zi_same_day: bool = False,
    dayun_count: int = 8,
    current_year: Optional[int] = None,
) -> dict:
    """主排盘入口函数"""
    year, month, day = map(int, date_str.strip().split("-"))
    time_parts = list(map(int, time_str.strip().split(":")))
    hour = time_parts[0]
    minute = time_parts[1] if len(time_parts) > 1 else 0
    second = time_parts[2] if len(time_parts) > 2 else 0

    tz_info = datetime.timezone(datetime.timedelta(hours=tz_offset))
    local_dt = datetime.datetime(year, month, day, hour, minute, second, tzinfo=tz_info)
    utc_dt = local_dt.astimezone(datetime.timezone.utc)
    jd_utc = datetime_to_jd(utc_dt)

    # 真太阳时计算（若提供经度）
    solar_time_info = {
        "enabled": longitude is not None,
        "longitude": longitude,
        "tz_offset": tz_offset,
        "standard_time": local_dt.strftime("%Y-%m-%d %H:%M:%S"),
    }
    if longitude is not None:
        lon_diff_min = (longitude - tz_offset * 15.0) * 4.0
        eot_min = equation_of_time_minutes(jd_utc)
        total_offset_min = lon_diff_min + eot_min
        solar_dt = local_dt + datetime.timedelta(minutes=total_offset_min)
        solar_time_info.update({
            "longitude_offset_min": round(lon_diff_min, 2),
            "eot_min": round(eot_min, 2),
            "total_offset_min": round(total_offset_min, 2),
            "true_solar_time": solar_dt.strftime("%Y-%m-%d %H:%M:%S"),
        })
        effective_dt = solar_dt
    else:
        effective_dt = local_dt

    # 1. 年柱（以立春 315° 交节时刻为准，使用 UTC 时刻精确比对）
    lichun_jd = find_solar_term_jd(year, 315.0)
    lichun_local = jd_to_datetime_utc(lichun_jd).astimezone(tz_info)
    bazi_year = year if jd_utc >= lichun_jd else year - 1
    year_stem = (bazi_year - 4) % 10
    year_branch = (bazi_year - 4) % 12

    # 2. 月柱（以前后十二节为准）
    prev_jie, next_jie = get_surrounding_jies(jd_utc, year)
    month_order = prev_jie["month_order"]
    month_branch = prev_jie["branch_idx"]
    month_stem = ((year_stem % 5) * 2 + 2 + month_order) % 10

    # 3. 日柱（2000-01-01 为戊午，六十甲子序号 54，JDN = 2451545）
    eff_date = effective_dt.date()
    eff_hour = effective_dt.hour
    is_late_zi = (eff_hour == 23)
    if is_late_zi and not late_zi_same_day:
        day_pillar_date = eff_date + datetime.timedelta(days=1)
    else:
        day_pillar_date = eff_date

    jdn = gregorian_to_jdn(day_pillar_date.year, day_pillar_date.month, day_pillar_date.day)
    day_sexagenary = (jdn - 2451545 + 54) % 60
    day_stem = day_sexagenary % 10
    day_branch = day_sexagenary % 12

    # 4. 时柱（五鼠遁）
    hour_branch = ((eff_hour + 1) // 2) % 12
    if is_late_zi and late_zi_same_day:
        # 晚子时日柱不变，但时干按次日五鼠遁推算
        next_day_stem = (day_stem + 1) % 10
        hour_stem = ((next_day_stem % 5) * 2 + hour_branch) % 10
    else:
        hour_stem = ((day_stem % 5) * 2 + hour_branch) % 10

    raw_pillars = {
        "year": (year_stem, year_branch),
        "month": (month_stem, month_branch),
        "day": (day_stem, day_branch),
        "hour": (hour_stem, hour_branch),
    }

    shensha = compute_shensha(raw_pillars)
    day_kongwang = get_kongwang(day_stem, day_branch)
    year_kongwang = get_kongwang(year_stem, year_branch)

    # 组装四柱详细信息
    pillars_detail = {}
    for key, label in [("year", "年柱"), ("month", "月柱"), ("day", "日柱"), ("hour", "时柱")]:
        s, b = raw_pillars[key]
        b_char = BRANCHES[b]
        hidden_list = []
        for h_char, h_role in HIDDEN_STEMS[b_char]:
            h_idx = STEMS.index(h_char)
            hidden_list.append({
                "stem": h_char,
                "element": STEM_ELEMENT[h_idx],
                "role": h_role,
                "ten_god": get_ten_god(day_stem, h_idx),
            })
        pillars_detail[key] = {
            "label": label,
            "ganzhi": STEMS[s] + b_char,
            "stem": STEMS[s],
            "branch": b_char,
            "stem_element": STEM_ELEMENT[s],
            "branch_element": BRANCH_ELEMENT[b],
            "stem_yinyang": STEM_YINYANG[s],
            "ten_god": "日主" if key == "day" else get_ten_god(day_stem, s),
            "hidden_stems": hidden_list,
            "nayin": get_nayin(s, b),
            "life_stage": get_life_stage(day_stem, b),
            "kongwang": get_kongwang(s, b),
            "is_in_day_kongwang": b_char in day_kongwang,
            "shensha": shensha[key],
        }

    # 5. 五行统计（天干 + 地支本气权重简析）
    element_counts_surface = {"木": 0, "火": 0, "土": 0, "金": 0, "水": 0}
    element_counts_with_hidden = {"木": 0.0, "火": 0.0, "土": 0.0, "金": 0.0, "水": 0.0}
    role_weight = {"本气": 1.0, "中气": 0.5, "余气": 0.3}
    for key in ("year", "month", "day", "hour"):
        p = pillars_detail[key]
        element_counts_surface[p["stem_element"]] += 1
        element_counts_surface[p["branch_element"]] += 1
        element_counts_with_hidden[p["stem_element"]] += 1.0
        for h in p["hidden_stems"]:
            # 月令地支权重加成 1.5 倍以便直观参考
            mult = 1.5 if key == "month" else 1.0
            element_counts_with_hidden[h["element"]] += role_weight[h["role"]] * mult

    element_counts_with_hidden = {k: round(v, 2) for k, v in element_counts_with_hidden.items()}
    missing_elements = [k for k, v in element_counts_surface.items() if v == 0]

    # 6. 大运计算
    gender_norm = gender.lower().strip()
    is_male = gender_norm in ("male", "m", "男", "乾造")
    is_yang_year = (year_stem % 2 == 0)
    is_forward = (is_male and is_yang_year) or (not is_male and not is_yang_year)

    if is_forward:
        diff_days = next_jie["jd"] - jd_utc
        ref_jie = next_jie
    else:
        diff_days = jd_utc - prev_jie["jd"]
        ref_jie = prev_jie

    # 3天 = 1岁，1天 = 4个月，1小时 = 5天
    start_years_exact = diff_days / 3.0
    start_y = int(start_years_exact)
    rem_months = (start_years_exact - start_y) * 12.0
    start_m = int(rem_months)
    start_d = int(round((rem_months - start_m) * 30.0))
    if start_d >= 30:
        start_d -= 30
        start_m += 1
    if start_m >= 12:
        start_m -= 12
        start_y += 1

    # 公历起运年份（按近似足岁推算）
    start_gregorian_year = year + start_y + (1 if (month + start_m) > 12 else 0)
    first_dayun_age = start_y + (1 if start_m >= 6 else 0)  # 虚岁/周岁常用取整参考
    if first_dayun_age < 1:
        first_dayun_age = 1

    dayun_list = []
    step = 1 if is_forward else -1
    for i in range(1, dayun_count + 1):
        dy_s = (month_stem + step * i) % 10
        dy_b = (month_branch + step * i) % 12
        dy_start_year = start_gregorian_year + (i - 1) * 10
        dy_start_age = first_dayun_age + (i - 1) * 10
        dayun_list.append({
            "index": i,
            "ganzhi": STEMS[dy_s] + BRANCHES[dy_b],
            "stem_ten_god": get_ten_god(day_stem, dy_s),
            "branch_element": BRANCH_ELEMENT[dy_b],
            "life_stage": get_life_stage(day_stem, dy_b),
            "nayin": get_nayin(dy_s, dy_b),
            "start_age": dy_start_age,
            "end_age": dy_start_age + 9,
            "start_year": dy_start_year,
            "end_year": dy_start_year + 9,
        })

    # 7. 流年参考（默认以当前年份前后展示）
    if current_year is None:
        current_year = datetime.datetime.now().year
    liunian_list = []
    for y in range(current_year - 1, current_year + 4):
        ls = (y - 4) % 10
        lb = (y - 4) % 12
        liunian_list.append({
            "year": y,
            "ganzhi": STEMS[ls] + BRANCHES[lb],
            "stem_ten_god": get_ten_god(day_stem, ls),
            "branch_element": BRANCH_ELEMENT[lb],
            "nayin": get_nayin(ls, lb),
        })

    return {
        "meta": {
            "gender": "乾造 (男)" if is_male else "坤造 (女)",
            "late_zi_mode": "早晚子时区分（23点不换日柱）" if late_zi_same_day else "传统子初换日（23点起算次日）",
            "solar_time": solar_time_info,
            "lichun_of_year": lichun_local.strftime("%Y-%m-%d %H:%M"),
            "prev_jie": {
                "name": prev_jie["name"],
                "time": prev_jie["utc"].astimezone(tz_info).strftime("%Y-%m-%d %H:%M"),
            },
            "next_jie": {
                "name": next_jie["name"],
                "time": next_jie["utc"].astimezone(tz_info).strftime("%Y-%m-%d %H:%M"),
            },
        },
        "day_master": {
            "stem": STEMS[day_stem],
            "element": STEM_ELEMENT[day_stem],
            "yinyang": STEM_YINYANG[day_stem],
            "month_season_state": SEASON_STATE[BRANCHES[month_branch]][STEM_ELEMENT[day_stem]],
            "day_kongwang": day_kongwang,
            "year_kongwang": year_kongwang,
        },
        "pillars": pillars_detail,
        "five_elements": {
            "surface_counts": element_counts_surface,
            "weighted_with_hidden": element_counts_with_hidden,
            "missing_surface_elements": missing_elements,
            "month_season_states": SEASON_STATE[BRANCHES[month_branch]],
        },
        "dayun": {
            "direction": "顺排" if is_forward else "逆排",
            "ref_jie": ref_jie["name"],
            "diff_days_to_jie": round(diff_days, 3),
            "start_age_exact": f"{start_y}岁{start_m}个月{start_d}天",
            "start_gregorian_year": start_gregorian_year,
            "pillars": dayun_list,
        },
        "liunian_preview": liunian_list,
    }


def format_markdown(data: dict) -> str:
    """将排盘结果格式化为清晰易读的 Markdown"""
    m = data["meta"]
    dm = data["day_master"]
    p = data["pillars"]
    fe = data["five_elements"]
    dy = data["dayun"]

    lines = []
    lines.append(f"## 八字命盘（{m['gender']}）")
    lines.append("")
    st = m["solar_time"]
    if st["enabled"]:
        lines.append(
            f"- **标准时间**：{st['standard_time']} (UTC{st['tz_offset']:+g})｜"
            f"**真太阳时**：{st['true_solar_time']}（经度 {st['longitude']}°，总校正 {st['total_offset_min']:+.1f} 分钟）"
        )
    else:
        lines.append(f"- **出生时间**：{st['standard_time']} (UTC{st['tz_offset']:+g})（未启用真太阳时校正）")
    lines.append(
        f"- **节气边界**：上一节 `{m['prev_jie']['name']}` ({m['prev_jie']['time']}) ｜ "
        f"下一节 `{m['next_jie']['name']}` ({m['next_jie']['time']})"
    )
    lines.append(
        f"- **日主**：**{dm['stem']}{dm['element']}**（{dm['yinyang']}{dm['element']}，生于{p['month']['branch']}月处于「{dm['month_season_state']}」态）｜"
        f"**日空亡**：{''.join(dm['day_kongwang'])} ｜ **年空亡**：{''.join(dm['year_kongwang'])}"
    )
    lines.append("")

    # 四柱主表
    lines.append("### 四柱排盘")
    lines.append("")
    lines.append("| 项目 | 年柱 | 月柱 | 日柱 | 时柱 |")
    lines.append("| :--- | :---: | :---: | :---: | :---: |")
    lines.append(f"| **十神** | {p['year']['ten_god']} | {p['month']['ten_god']} | **日主** | {p['hour']['ten_god']} |")
    lines.append(f"| **天干** | **{p['year']['stem']}** ({p['year']['stem_element']}) | **{p['month']['stem']}** ({p['month']['stem_element']}) | **{p['day']['stem']}** ({p['day']['stem_element']}) | **{p['hour']['stem']}** ({p['hour']['stem_element']}) |")
    lines.append(f"| **地支** | **{p['year']['branch']}** ({p['year']['branch_element']}) | **{p['month']['branch']}** ({p['month']['branch_element']}) | **{p['day']['branch']}** ({p['day']['branch_element']}) | **{p['hour']['branch']}** ({p['hour']['branch_element']}) |")

    def fmt_hidden(k: str) -> str:
        return "、".join(f"{h['stem']}({h['ten_god']})" for h in p[k]["hidden_stems"])

    lines.append(f"| **藏干** | {fmt_hidden('year')} | {fmt_hidden('month')} | {fmt_hidden('day')} | {fmt_hidden('hour')} |")
    lines.append(f"| **长生** | {p['year']['life_stage']} | {p['month']['life_stage']} | {p['day']['life_stage']} | {p['hour']['life_stage']} |")
    lines.append(f"| **纳音** | {p['year']['nayin']} | {p['month']['nayin']} | {p['day']['nayin']} | {p['hour']['nayin']} |")
    lines.append(f"| **神煞** | {'、'.join(p['year']['shensha']) or '-'} | {'、'.join(p['month']['shensha']) or '-'} | {'、'.join(p['day']['shensha']) or '-'} | {'、'.join(p['hour']['shensha']) or '-'} |")
    lines.append("")

    # 五行统计
    lines.append("### 五行分布参考")
    lines.append("")
    sc = fe["surface_counts"]
    wh = fe["weighted_with_hidden"]
    lines.append(
        f"- **干支明面计数**：木 {sc['木']}、火 {sc['火']}、土 {sc['土']}、金 {sc['金']}、水 {sc['水']}"
        + (f"（明面缺：{'、'.join(fe['missing_surface_elements'])}）" if fe["missing_surface_elements"] else "（五行俱全）")
    )
    lines.append(
        f"- **含藏干与月令加权**：木 {wh['木']}、火 {wh['火']}、土 {wh['土']}、金 {wh['金']}、水 {wh['水']}"
    )
    lines.append("")

    # 大运
    lines.append(f"### 大运排布（{dy['direction']}，出生后约 {dy['start_age_exact']} 起运，起运年份 {dy['start_gregorian_year']}）")
    lines.append("")
    lines.append("| 步序 | 大运干支 | 天干十神 | 长生 | 纳音 | 起止岁数 | 公历年份 |")
    lines.append("| :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for item in dy["pillars"]:
        lines.append(
            f"| 第{item['index']}步 | **{item['ganzhi']}** | {item['stem_ten_god']} | {item['life_stage']} | "
            f"{item['nayin']} | {item['start_age']}–{item['end_age']}岁 | {item['start_year']}–{item['end_year']} |"
        )
    lines.append("")

    # 流年
    lines.append("### 近期流年参考")
    lines.append("")
    ln_str = " ｜ ".join(
        f"{x['year']} **{x['ganzhi']}** ({x['stem_ten_god']})" for x in data["liunian_preview"]
    )
    lines.append(f"- {ln_str}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="八字排盘计算工具（零外部依赖）")
    parser.add_argument("--date", required=True, help="公历出生日期，格式 YYYY-MM-DD")
    parser.add_argument("--time", required=True, help="出生时间，格式 HH:MM 或 HH:MM:SS（24小时制）")
    parser.add_argument("--gender", required=True, help="性别：male/female 或 男/女")
    parser.add_argument("--tz", type=float, default=8.0, help="时区偏移（小时），默认 8.0（东八区）")
    parser.add_argument("--longitude", type=float, default=None, help="出生地经度（东经为正，如北京 116.407），提供时启用真太阳时")
    parser.add_argument("--late-zi-same-day", action="store_true", help="启用早晚子时区分（23:00-23:59 不换日柱，仅时柱按次日推算）")
    parser.add_argument("--dayun-count", type=int, default=8, help="输出大运步数，默认 8 步")
    parser.add_argument("--current-year", type=int, default=None, help="流年参考基准年份，默认系统当前年")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="输出格式，默认 markdown")

    args = parser.parse_args()
    result = calculate_bazi(
        date_str=args.date,
        time_str=args.time,
        gender=args.gender,
        tz_offset=args.tz,
        longitude=args.longitude,
        late_zi_same_day=args.late_zi_same_day,
        dayun_count=args.dayun_count,
        current_year=args.current_year,
    )

    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(result))


if __name__ == "__main__":
    main()
