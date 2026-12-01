import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.nasdaq.com",
    "Referer": "https://www.nasdaq.com/",
}

DAYS_AHEAD = 14

# 常见美股 / 中概股 / 热门 ETF 中文简介字典（零外部依赖，持续可扩充）
POPULAR_CN = {
    # 科技与半导体巨头
    "NVDA": "英伟达 | AI芯片与GPU算力龙头",
    "AAPL": "苹果 | 消费电子与软件生态巨头",
    "MSFT": "微软 | 云计算与企业软件巨头",
    "GOOGL": "谷歌A | 搜索广告与AI云计算巨头",
    "GOOG": "谷歌C | 搜索广告与AI云计算巨头",
    "AMZN": "亚马逊 | 全球电商与AWS云计算龙头",
    "META": "Meta | 全球社交网络与AI广告巨头",
    "TSLA": "特斯拉 | 电动车与自动驾驶龙头",
    "AVGO": "博通 | AI定制芯片与企业软件巨头",
    "AMD": "超威半导体 | CPU与AI加速芯片",
    "QCOM": "高通 | 移动通信与端侧AI芯片",
    "INTC": "英特尔 | 老牌x86处理器与晶圆代工",
    "MU": "美光科技 | 存储芯片 (DRAM/NAND)",
    "ARM": "Arm | 芯片架构IP授权龙头",
    "TSM": "台积电 | 全球晶圆代工绝对龙头",
    "ASML": "阿斯麦 | 全球EUV光刻机垄断龙头",
    "LRCX": "泛林集团 | 半导体刻蚀设备龙头",
    "AMAT": "应用材料 | 半导体制造设备龙头",
    "KLAC": "科磊 | 半导体检测设备龙头",
    "NXPI": "恩智浦 | 汽车与工业芯片龙头",
    "ADI": "亚德诺 | 高性能模拟芯片龙头",
    "TXN": "德州仪器 | 模拟与嵌入式芯片龙头",
    "MRVL": "迈威尔科技 | 数据中心互联与定制芯片",
    "SMCI": "超微电脑 | AI液冷服务器厂商",
    "PLTR": "Palantir | 大数据分析与AI国防软件",
    "CRM": "赛富时 | 全球CRM企业云软件龙头",
    "ORCL": "甲骨文 | 数据库与AI云基础设施",
    "ADBE": "奥多比 | 创意设计软件龙头",
    "NOW": "ServiceNow | 企业IT工作流云平台",
    "SNOW": "Snowflake | 云端数据仓库平台",
    "CRWD": "CrowdStrike | 云原生网络安全龙头",
    "PANW": "派拓网络 | 网络安全平台龙头",
    "NET": "Cloudflare | 边缘计算与CDN安全",
    "DDOG": "Datadog | 云应用监控与可观测性",
    "MDB": "MongoDB | 现代文档型数据库",
    "SHOP": "Shopify | 独立站电商SaaS龙头",
    "XYZ": "Block | 数字支付与Square生态",
    "PYPL": "PayPal | 全球第三方在线支付",
    "COIN": "Coinbase | 美国最大合规加密货币交易所",
    "HOOD": "Robinhood | 互联网零售券商与加密交易",
    "MSTR": "Strategy | 比特币持仓与企业软件",
    "NFLX": "奈飞 | 全球流媒体视频订阅龙头",
    "DIS": "迪士尼 | 影视娱乐与主题乐园巨头",
    "SPOT": "Spotify | 全球音乐流媒体龙头",
    "ROKU": "Roku | 流媒体电视平台",
    "UBER": "优步 | 全球网约车与外卖平台",
    "ABNB": "爱彼迎 | 全球民宿短租平台",
    "BKNG": "Booking | 全球在线旅游预订龙头",
    "DASH": "DoorDash | 美国外卖配送龙头",
    "ZM": "Zoom | 视频会议与企业协同通信",
    "EBAY": "eBay | 全球老牌C2C电商平台",
    "WDC": "西部数据 | 硬盘与闪存存储设备",
    "STX": "希捷科技 | 大容量机械硬盘龙头",
    "DELL": "戴尔科技 | PC与AI服务器基础设施",
    "HPQ": "惠普 | 个人电脑与打印设备",
    "IBM": "IBM | 企业级混合云与AI服务",
    "CSCO": "思科 | 网络通信设备龙头",
    "ACN": "埃森哲 | 全球IT咨询与外包服务",
    "ADP": "自动数据处理 | 企业薪酬与HR外包龙头",
    "INTU": "财捷 | 财税与小微企业财务软件",
    "LIN": "林德集团 | 全球最大工业气体供应商",
    "SITM": "SiTime | 硅基MEMS时钟芯片龙头",

    # 热门中概股
    "BABA": "阿里巴巴 | 国内电商与阿里云龙头",
    "JD": "京东 | 自营电商与供应链物流",
    "PDD": "拼多多 | 电商平台与跨境Temu",
    "BIDU": "百度 | 搜索引擎与自动驾驶/AI",
    "NTES": "网易 | 游戏研发与在线音乐/教育",
    "NIO": "蔚来 | 高端智能电动汽车与换电",
    "XPEV": "小鹏汽车 | 智能电动汽车与智驾",
    "LI": "理想汽车 | 增程与纯电家庭SUV",
    "BILI": "哔哩哔哩 | 年轻人视频社区与游戏",
    "TME": "腾讯音乐 | 在线音乐流媒体平台",
    "FUTU": "富途控股 | 港美股互联网券商",
    "TIGR": "老虎证券 | 跨境互联网券商",
    "YUMC": "百胜中国 | 肯德基与必胜客中国运营商",
    "HTHT": "华住集团 | 国内连锁酒店龙头",
    "TAL": "好未来 | 教育科技与学习服务",
    "EDU": "新东方 | 教育培训与东方甄选",
    "VIPS": "唯品会 | 品牌特卖折扣电商",
    "IQ": "爱奇艺 | 长视频流媒体平台",
    "WB": "微博 | 中文社交媒体平台",
    "ZTO": "中通快递 | 国内快递物流龙头",
    "BEKE": "贝壳 | 房产交易与居住服务平台",
    "LKNCY": "瑞幸咖啡 | 国内连锁咖啡龙头",
    "MNSO": "名创优品 | 潮流生活杂货零售",
    "BZ": "BOSS直聘 | 在线招聘平台",
    "TCOM": "携程集团 | 在线旅游预订龙头",

    # 金融与交易所
    "BRK.B": "伯克希尔B | 巴菲特旗下综合投资集团",
    "BRK.A": "伯克希尔A | 巴菲特旗下综合投资集团",
    "JPM": "摩根大通 | 美国资产规模最大银行",
    "BAC": "美国银行 | 美国大型零售与商业银行",
    "WFC": "富国银行 | 美国大型商业银行",
    "C": "花旗集团 | 全球跨国综合银行",
    "GS": "高盛 | 全球顶级投行与资管",
    "MS": "摩根士丹利 | 顶级投行与财富管理",
    "BLK": "贝莱德 | 全球最大资产管理公司",
    "SCHW": "嘉信理财 | 美国大型零售券商与资管",
    "V": "Visa | 全球支付清算网络龙头",
    "MA": "万事达 | 全球支付清算网络龙头",
    "AXP": "美国运通 | 高端信用卡与支付网络",
    "IBKR": "盈透证券 | 全球专业自动化券商",
    "CME": "芝商所 | 全球最大期货衍生品交易所",
    "NDAQ": "纳斯达克 | 科技股交易所与金融科技",
    "ICE": "洲际交易所 | 纽交所母公司与能源期货",
    "SPGI": "标普全球 | 信用评级与金融指数龙头",
    "MCO": "穆迪 | 全球三大信用评级机构之一",
    "PFG": "信安金融 | 养老金与保险资产管理",
    "NTRS": "北美信托 | 机构托管与财富管理银行",

    # 医疗健康
    "UNH": "联合健康 | 美国最大商业医保集团",
    "LLY": "礼来 | 减重药GLP-1与创新药巨头",
    "JNJ": "强生 | 创新药与医疗器械巨头",
    "PFE": "辉瑞 | 全球老牌大型制药企业",
    "MRK": "默沙东 | 肿瘤免疫药K药与疫苗巨头",
    "ABBV": "艾伯维 | 免疫学与肿瘤创新药巨头",
    "TMO": "赛默飞世尔 | 生命科学仪器与试剂龙头",
    "ABT": "雅培 | 医疗器械与诊断产品巨头",
    "ISRG": "直觉外科 | 达芬奇手术机器人龙头",
    "AMGN": "安进 | 生物技术与生物制药巨头",
    "GILD": "吉利德科学 | 抗病毒与肿瘤制药",
    "VRTX": "福泰制药 | 囊性纤维化与基因疗法",
    "REGN": "再生元 | 眼科与免疫生物制药",
    "MRNA": "Moderna | mRNA疫苗与疗法",
    "NVO": "诺和诺德 | 司美格鲁肽与糖尿病巨头",

    # 消费、零售与食品
    "WMT": "沃尔玛 | 全球最大连锁商超零售",
    "COST": "开市客 | 会员制仓储超市龙头",
    "HD": "家得宝 | 美国最大家居建材零售",
    "LOW": "劳氏 | 美国家居建材连锁零售",
    "TGT": "塔吉特 | 美国大型综合百货零售",
    "NKE": "耐克 | 全球运动鞋服龙头",
    "SBUX": "星巴克 | 全球连锁咖啡龙头",
    "MCD": "麦当劳 | 全球快餐连锁龙头",
    "KO": "可口可乐 | 全球软饮料巨头",
    "PEP": "百事可乐 | 饮料与休闲零食巨头",
    "PG": "宝洁 | 全球日用消费品巨头",
    "PM": "菲利普莫里斯 | 跨国烟草与新型烟草",
    "MO": "奥驰亚 | 美国本土烟草巨头",
    "CL": "高露洁 | 口腔护理与日化巨头",
    "MDLZ": "亿滋国际 | 奥利奥等全球零食巨头",
    "ROST": "罗斯百货 | 美国折扣服装零售连锁",
    "HLT": "希尔顿 | 全球连锁酒店集团",
    "MAR": "万豪国际 | 全球最大酒店管理集团",
    "KMB": "金佰利 | 纸巾与个人卫生护理巨头",
    "WEN": "温蒂汉堡 | 美国连锁快餐品牌",

    # 工业、能源、军工与通信
    "XOM": "埃克森美孚 | 美国最大石油天然气巨头",
    "CVX": "雪佛龙 | 全球综合油气能源巨头",
    "COP": "康菲石油 | 独立油气勘探生产龙头",
    "SLB": "斯伦贝谢 | 全球最大油田技术服务",
    "OXY": "西方石油 | 巴菲特重仓油气生产商",
    "BA": "波音 | 民航客机与防务航空巨头",
    "CAT": "卡特彼勒 | 全球工程机械龙头",
    "GE": "GE航空航天 | 航空发动机龙头",
    "HON": "霍尼韦尔 | 工业自动化与航空航天",
    "LMT": "洛克希德马丁 | 全球最大军工防务承包商",
    "RTX": "雷神技术 | 航空发动机与导弹防务",
    "DE": "迪尔股份 | 全球农业机械龙头",
    "UPS": "联合包裹 | 全球快递物流巨头",
    "FDX": "联邦快递 | 全球航空货运与快递",
    "UNP": "联合太平洋 | 美国大型铁路货运",
    "GM": "通用汽车 | 美国传统汽车制造巨头",
    "F": "福特汽车 | 美国老牌汽车制造商",
    "T": "AT&T | 美国大型电信运营商",
    "VZ": "威瑞森 | 美国最大无线通信运营商",
    "TMUS": "T-Mobile | 美国5G无线通信巨头",
    "CMCSA": "康卡斯特 | 有线电视与宽带通信",
    "NEE": "新纪元能源 | 美国最大新能源公用事业",
    "EXC": "爱克斯龙 | 美国核电与电力公用事业",
    "CHRW": "罗宾逊物流 | 全球第三方货运代理",

    # 热门指数与杠杆 ETF
    "SPY": "标普500指数ETF",
    "VOO": "先锋标普500指数ETF",
    "IVV": "安硕标普500指数ETF",
    "QQQ": "纳斯达克100指数ETF",
    "QQQM": "景顺纳指100迷你ETF",
    "IWM": "罗素2000小盘股ETF",
    "DIA": "道琼斯工业指数ETF",
    "TQQQ": "3倍做多纳斯达克100 ETF",
    "SQQQ": "3倍做空纳斯达克100 ETF",
    "SOXL": "3倍做多半导体指数ETF",
    "SOXS": "3倍做空半导体指数ETF",
    "TLT": "20年期以上美国国债ETF",
    "TMF": "3倍做多20年期以上美债ETF",
    "TMV": "3倍做空20年期以上美债ETF",
    "GLD": "SPDR黄金信托ETF",
    "SLV": "安硕白银信托ETF",
    "IBIT": "贝莱德比特币现货ETF",
    "ETHA": "贝莱德以太坊现货ETF",
    "ARKK": "方舟创新ETF (木头姐旗舰)",
    "UVXY": "1.5倍做多恐慌指数VIX ETF",
    "YINN": "3倍做多富时中国50 ETF",
    "YANG": "3倍做空富时中国50 ETF",
    "KWEB": "中概互联网指数ETF",
    "FXI": "安硕中国大盘股ETF",
}


def infer_cn_desc(symbol: str, name: str) -> str:
    """结合热门字典与英文命名规则，零依赖生成简短中文标签"""
    sym = symbol.upper().strip()
    if sym in POPULAR_CN:
        return POPULAR_CN[sym]

    n = (name or "").strip()
    if not n:
        return ""
    nu = n.upper()

    # 1. 杠杆/反向单股或指数 ETF (如 "2X Long AAOI Daily ETF" / "Tradr 2X Long CLSK Daily ETF")
    m_lev = re.search(r"(\d+(?:\.\d+)?)\s*X\s+(LONG|SHORT|BULL|BEAR)\s+([A-Z0-9.\-]+)", nu)
    if m_lev:
        mult = m_lev.group(1)
        direction = "做多" if m_lev.group(2) in ("LONG", "BULL") else "做空"
        target = m_lev.group(3)
        return f"{mult}倍{direction} {target} 杠杆ETF"

    m_lev2 = re.search(r"DAILY\s+([A-Z0-9.\-]+)\s+(BULL|BEAR)\s+(\d+(?:\.\d+)?)\s*X", nu)
    if m_lev2:
        target = m_lev2.group(1)
        direction = "做多" if m_lev2.group(2) == "BULL" else "做空"
        mult = m_lev2.group(3)
        return f"{mult}倍{direction} {target} 杠杆ETF"

    # 2. 优先股 / 存托凭证 / 债券类
    is_pref = any(k in nu for k in ("PREFERRED", "DEPOSITARY SHARES", "SUBORDINATED", "SENIOR NOTES", "DEBENTURES", "PERPETUAL"))
    is_bank = any(k in nu for k in ("BANCORP", "BANK", "FINANCIAL", "INSURANCE", "TRUSTCO", "SAVINGS", "CREDIT", "CAPITAL"))

    if is_pref and is_bank:
        return "银行 / 金融优先股"
    if is_pref:
        return "优先股 / 固收证券"

    # 3. 基金 / ETF / REIT
    if any(k in nu for k in ("ETF", "INCOME FUND", "STRATEGIES FUND", "INVESTMENT TRUST")):
        return "ETF / 封闭式基金"
    if any(k in nu for k in ("REIT", "REALTY", "PROPERTIES")):
        return "房地产信托 (REIT)"

    # 4. 常见行业关键词归类
    if is_bank:
        return "区域银行 / 金融服务"
    if any(k in nu for k in ("BIOLOGICS", "THERAPEUTICS", "PHARMA", "BIOSCIENCES", "MEDICAL", "HEALTH", "ONCOLOGY")):
        return "生物医药 / 医疗健康"
    if any(k in nu for k in ("SEMICONDUCTOR", "MICRO", "SILICON", "SOFTWARE", "TECHNOLOGIES", "SYSTEMS", "CYBER", "CLOUD")):
        return "科技 / 半导体 / 软件"
    if any(k in nu for k in ("ENERGY", "OIL", "GAS", "PETROLEUM", "SOLAR", "POWER", "RESOURCES", "MINING", "GOLD")):
        return "能源 / 资源矿业"
    if any(k in nu for k in ("SHIPPING", "LOGISTICS", "CARRIERS", "AIRLINES", "TRANSPORT", "MARINE")):
        return "航运 / 交运物流"
    if "BDC" in nu or "INVESTMENT CORP" in nu:
        return "商业发展公司 (BDC高息股)"

    return ""


def fetch_nasdaq_calendar(endpoint: str, date_str: str = "") -> dict:
    url = f"https://api.nasdaq.com/api/calendar/{endpoint}"
    if date_str:
        url += f"?date={date_str}"
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        res.raise_for_status()
        return res.json().get("data") or {}
    except Exception as e:
        print(f"[WARN] Fetch {endpoint} {date_str} failed: {e}")
        return {}


def parse_us_date(s: str) -> str:
    if not s or s == "N/A":
        return ""
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def main():
    with open("scripts/holidays.json", "r", encoding="utf-8") as f:
        holidays = json.load(f)

    events = {}
    today = datetime.now(timezone.utc).date()
    valid_dates = {(today + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(DAYS_AHEAD)}

    # 1. 按天抓取全市场分红 (Ex-Date)
    for d_str in sorted(valid_dates):
        div_data = fetch_nasdaq_calendar("dividends", d_str)
        div_rows = (div_data.get("calendar") or {}).get("rows") or []
        divs = []
        for r in div_rows:
            sym = (r.get("symbol") or "").strip()
            if not sym:
                continue
            cname = (r.get("companyName") or "").strip()
            divs.append({
                "s": sym,
                "n": cname,
                "cn": infer_cn_desc(sym, cname),
                "amt": r.get("dividend_Rate"),
                "pay": r.get("payment_Date") or ""
            })
        if divs:
            events.setdefault(d_str, {"dividends": [], "splits": []})["dividends"] = divs
        print(f"{d_str}: {len(divs)} dividends")
        time.sleep(0.4)

    # 2. 拆/合股只抓 1 次，按 executionDate 精准分配到生效日
    split_data = fetch_nasdaq_calendar("splits")
    split_rows = split_data.get("rows") or []
    split_count = 0
    for r in split_rows:
        sym = (r.get("symbol") or "").strip()
        exec_date = parse_us_date(r.get("executionDate") or "")
        if not sym or exec_date not in valid_dates:
            continue
        cname = (r.get("name") or "").strip()
        events.setdefault(exec_date, {"dividends": [], "splits": []})["splits"].append({
            "s": sym,
            "n": cname,
            "cn": infer_cn_desc(sym, cname),
            "ratio": r.get("ratio") or "",
            "pay": r.get("payableDate") or ""
        })
        split_count += 1
    print(f"Total matched splits in next {DAYS_AHEAD} days: {split_count}")

    os.makedirs("data", exist_ok=True)
    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "holidays": holidays,
        "events": dict(sorted(events.items())),
    }

    with open("data/market_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, separators=(",", ":"))

    print("Saved data/market_data.json successfully.")


if __name__ == "__main__":
    main()
