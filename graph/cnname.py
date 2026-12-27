"""An English rendering of a Chinese company name, the way Chinese companies write their own: place and brand by sound, trade by meaning, "Co., Ltd." at the end. 新疆紫金锌业有限公司 -> Xinjiang Zijin Zinc Industry Co., Ltd.
It is Buckingham's rendering, never the company's official English name, and is written as such. key() makes two renderings comparable whatever words were chosen for the same trade."""
import re
from pypinyin import lazy_pinyin
FORM = [("股份有限公司", "Co., Ltd."), ("有限责任公司", "Co., Ltd."), ("集团有限公司", "Group Co., Ltd."), ("有限公司", "Co., Ltd."), ("股份公司", "Co., Ltd."), ("（有限合伙）", "(Limited Partnership)"), ("（普通合伙）", "(General Partnership)"), ("（特殊普通合伙）", "LLP"), ("合伙企业", "Partnership"), ("公司", "Company")]
WORD = {}
for l in """有色金属=Nonferrous Metals;新材料=New Materials;新能源=New Energy;电子商务=E-commerce;电子科技=Electronic Technology;电子技术=Electronic Technology;信息技术=Information Technology;信息科技=Information Technology;网络科技=Network Technology;网络技术=Network Technology;生物科技=Biotechnology;生物技术=Biotechnology;生物医药=Biopharmaceutical;生物制药=Biopharmaceutical;医疗器械=Medical Devices;医疗科技=Medical Technology;
集成电路=Integrated Circuit;微电子=Microelectronics;半导体=Semiconductor;光电=Optoelectronics;光伏=Photovoltaic;太阳能=Solar Energy;风电=Wind Power;风力发电=Wind Power;水电=Hydropower;热电=Thermal Power;发电=Power Generation;电力=Electric Power;电气=Electric;电器=Electric Appliance;电机=Motor;电源=Power Supply;电缆=Cable;线缆=Cable;光缆=Optical Cable;光纤=Optical Fiber;电线=Wire;电池=Battery;储能=Energy Storage;锂电=Lithium Battery;锂业=Lithium Industry;
铜业=Copper;锌业=Zinc Industry;铝业=Aluminum;铝箔=Aluminum Foil;钛业=Titanium Industry;镁业=Magnesium;镍业=Nickel;钨业=Tungsten;钼业=Molybdenum;硅业=Silicon Industry;工业硅=Industrial Silicon;钢铁=Iron & Steel;钢管=Steel Pipe;特钢=Special Steel;钢结构=Steel Structure;金属制品=Metal Products;金属=Metal;黄金=Gold;稀土=Rare Earth;矿业=Mining;矿产=Mineral;煤业=Coal;煤炭=Coal;煤矿=Coal Mine;焦化=Coking;钾盐=Potash;盐业=Salt;碳素=Carbon;炭素=Carbon;
石油化工=Petrochemical;石化=Petrochemical;石油=Petroleum;天然气=Natural Gas;燃气=Gas;油气=Oil & Gas;化工=Chemical;化学=Chemical;化肥=Fertilizer;农药=Pesticide;化纤=Chemical Fiber;纤维=Fiber;塑料=Plastic;塑胶=Plastic;橡胶=Rubber;轮胎=Tire;涂料=Coating;玻璃=Glass;陶瓷=Ceramics;水泥=Cement;建材=Building Materials;混凝土=Concrete;
纺织=Textile;棉业=Cotton Industry;棉花=Cotton;棉麻=Cotton and Linen;色纺=Color Spinning;服装=Garment;服饰=Apparel;制衣=Garment;鞋业=Footwear;箱包=Luggage;家纺=Home Textile;食品=Food;饮料=Beverage;乳业=Dairy;糖业=Sugar Industry;酒业=Liquor;茶业=Tea;粮油=Grain & Oil;油脂=Oils & Fats;饲料=Feed;牧业=Animal Husbandry;农牧=Agriculture & Husbandry;农业科技=Agricultural Technology;农业=Agriculture;种业=Seed;渔业=Fishery;水产=Aquatic Products;林业=Forestry;木业=Wood;纸业=Paper;包装=Packaging;印刷=Printing;打印=Printing;印务=Printing;家具=Furniture;家居=Home Furnishings;照明=Lighting;玩具=Toys;文具=Stationery;珠宝=Jewelry;
制药=Pharmaceutical;医药=Pharmaceutical;药业=Pharmaceutical;中药=Traditional Chinese Medicine;大药房=Pharmacy;医疗=Medical;医学=Medical;检验=Testing;检测=Testing;医院=Hospital;健康=Health;养老=Elderly Care;化妆品=Cosmetics;生物=Biological;
汽车零部件=Auto Parts;汽车部件=Auto Parts;汽车=Automobile;零部件=Parts;模具=Mould;模塑=Molding;精密=Precision;机械=Machinery;机电=Electromechanical;重工=Heavy Industry;装备=Equipment;设备=Equipment;机器人=Robot;智能制造=Intelligent Manufacturing;智能科技=Intelligent Technology;智能=Intelligent;自动化=Automation;数控=CNC;仪器=Instrument;仪表=Instrument;传感=Sensor;阀门=Valve;轴承=Bearing;船舶=Shipbuilding;造船=Shipbuilding;航空=Aviation;航天=Aerospace;轨道交通=Rail Transit;铁路=Railway;
科技=Technology;技术=Technology;电子=Electronics;软件=Software;信息=Information;数据=Data;网络=Network;通信=Communication;通讯=Communication;数字=Digital;数码=Digital;云计算=Cloud Computing;系统=System;系统集成=System Integration;互联网=Internet;物联网=Internet of Things;游戏=Games;
供应链管理=Supply Chain Management;供应链=Supply Chain;物流=Logistics;仓储=Warehousing;运输=Transportation;航运=Shipping;港口=Port;港务=Port;码头=Terminal;机场=Airport;高速公路=Expressway;公路=Highway;进出口贸易=Import & Export Trading;进出口=Import & Export;国际贸易=International Trade;商贸=Trading;贸易=Trading;商业=Commercial;商务=Commerce;零售=Retail;百货=Department Store;超市=Supermarket;连锁=Chain;销售=Sales;营销=Marketing;
房地产开发=Real Estate Development;房地产=Real Estate;置业=Real Estate;地产=Real Estate;物业管理=Property Management;物业服务=Property Services;物业=Property;建设工程=Construction Engineering;建设=Construction;建筑=Construction;建工=Construction Engineering;装饰=Decoration;工程=Engineering;设计=Design;园林=Landscape;水务=Water;水处理=Water Treatment;污水处理=Sewage Treatment;供水=Water Supply;环保科技=Environmental Technology;环保=Environmental Protection;环境=Environment;生态=Ecological;再生资源=Renewable Resources;资源=Resources;能源=Energy;节能=Energy Saving;
企业管理咨询=Enterprise Management Consulting;企业管理=Enterprise Management;投资管理=Investment Management;资产管理=Asset Management;股权投资=Equity Investment;创业投资=Venture Capital;投资控股=Investment Holding;投资发展=Investment Development;投资=Investment;控股=Holding;资本=Capital;基金管理=Fund Management;基金=Fund;金融=Financial;融资租赁=Financial Leasing;租赁=Leasing;小额贷款=Microcredit;融资担保=Financing Guarantee;担保=Guarantee;保险=Insurance;证券=Securities;期货=Futures;信托=Trust;银行=Bank;商业保理=Commercial Factoring;保理=Factoring;财务=Finance;管理=Management;咨询=Consulting;服务=Service;人力资源=Human Resources;
文化传媒=Culture Media;文化传播=Culture Communication;文化=Culture;传媒=Media;影视=Film & Television;广告=Advertising;教育=Education;体育=Sports;旅游=Tourism;酒店=Hotel;餐饮=Catering;
生产建设兵团=Production and Construction Corps;集团=Group;国际=International;实业=Industrial;工业=Industry;产业=Industry;制造=Manufacturing;制品=Products;产品=Products;材料=Materials;发展=Development;开发=Development;研究院=Research Institute;研究所=Research Institute;中心=Center;分公司=Branch;工业园=Industrial Park;物流园=Logistics Park;园区=Park;中国=China;香港=Hong Kong;澳门=Macao;台湾=Taiwan;内蒙古=Inner Mongolia;西藏=Tibet;陕西=Shaanxi;新加坡=Singapore;美国=USA;德国=Germany;日本=Japan;越南=Vietnam;泰国=Thailand;欧洲=Europe""".replace("\n", "").split(";"):
    a, b = l.split("="); WORD[a.strip()] = b
PLACE = "北京 天津 上海 重庆 河北 山西 辽宁 吉林 黑龙江 江苏 浙江 安徽 福建 江西 山东 河南 湖北 湖南 广东 海南 四川 贵州 云南 甘肃 青海 广西 宁夏 新疆 石家庄 唐山 秦皇岛 邯郸 保定 张家口 承德 沧州 廊坊 衡水 太原 大同 长治 晋城 晋中 运城 临汾 呼和浩特 包头 鄂尔多斯 乌海 赤峰 沈阳 大连 鞍山 抚顺 本溪 丹东 锦州 营口 盘锦 长春 哈尔滨 齐齐哈尔 大庆 牡丹江 南京 无锡 徐州 常州 苏州 南通 连云港 淮安 盐城 扬州 镇江 泰州 宿迁 江阴 宜兴 昆山 太仓 常熟 张家港 启东 杭州 宁波 温州 嘉兴 湖州 绍兴 金华 衢州 舟山 台州 丽水 义乌 慈溪 余姚 海宁 桐乡 合肥 芜湖 蚌埠 淮南 马鞍山 淮北 铜陵 安庆 黄山 滁州 阜阳 宿州 六安 亳州 池州 宣城 福州 厦门 莆田 三明 泉州 漳州 南平 龙岩 宁德 晋江 南昌 景德镇 萍乡 九江 新余 鹰潭 赣州 吉安 宜春 抚州 上饶 济南 青岛 淄博 枣庄 东营 烟台 潍坊 济宁 泰安 威海 日照 临沂 德州 聊城 滨州 菏泽 寿光 郑州 开封 洛阳 平顶山 安阳 鹤壁 新乡 焦作 濮阳 许昌 漯河 三门峡 南阳 商丘 信阳 周口 驻马店 武汉 黄石 十堰 宜昌 襄阳 鄂州 荆门 孝感 荆州 黄冈 咸宁 随州 长沙 株洲 湘潭 衡阳 邵阳 岳阳 常德 张家界 益阳 郴州 永州 怀化 娄底 广州 韶关 深圳 珠海 汕头 佛山 江门 湛江 茂名 肇庆 惠州 梅州 汕尾 河源 阳江 清远 东莞 中山 潮州 揭阳 云浮 南宁 柳州 桂林 梧州 北海 防城港 钦州 贵港 玉林 海口 三亚 成都 自贡 攀枝花 泸州 德阳 绵阳 广元 遂宁 内江 乐山 南充 眉山 宜宾 广安 达州 雅安 巴中 资阳 贵阳 六盘水 遵义 安顺 昆明 曲靖 玉溪 保山 昭通 丽江 拉萨 西安 铜川 宝鸡 咸阳 渭南 延安 汉中 榆林 安康 商洛 兰州 嘉峪关 金昌 白银 天水 武威 张掖 平凉 酒泉 庆阳 定西 西宁 银川 石嘴山 吴忠 乌鲁木齐 克拉玛依 吐鲁番 哈密 石河子 昌吉 库尔勒 阿克苏 喀什 和田 伊犁 塔城 阿勒泰 阿拉尔 五家渠 图木舒克".split()
ODD = {"乌鲁木齐": "Urumqi", "呼和浩特": "Hohhot", "哈尔滨": "Harbin", "克拉玛依": "Karamay", "吐鲁番": "Turpan", "哈密": "Hami", "喀什": "Kashgar", "和田": "Hetian", "阿拉尔": "Alar", "鄂尔多斯": "Ordos", "齐齐哈尔": "Qiqihar", "拉萨": "Lhasa", "厦门": "Xiamen", "六安": "Lu'an", "伊犁": "Yili", "阿勒泰": "Altay", "库尔勒": "Korla", "阿克苏": "Aksu"}
_p = lambda s: "".join(lazy_pinyin(s)).capitalize()
for x in PLACE: WORD.setdefault(x, ODD.get(x) or _p(x))
LONG = max(map(len, WORD)); HAN = re.compile(r"[\u4e00-\u9fff]")
def render(n):
    n = re.sub(r"\s+", "", n or "").replace("(", "（").replace(")", "）")
    if not HAN.search(n): return None
    end = ""
    for f, e in FORM:
        if n.endswith(f): n, end = n[:-len(f)], e; break
    if n.endswith("股份"): n = n[:-2]
    out, i, un = [], 0, ""
    def flush():
        nonlocal un
        if un: out.append(_p(un) if HAN.search(un) else un); un = ""
    while i < len(n):
        c = n[i]
        if c in "（）": flush(); out.append("(" if c == "（" else ")"); i += 1; continue
        if not HAN.match(c):
            if un and HAN.search(un): flush()
            un += c; i += 1; continue
        if un and not HAN.search(un): flush()
        for k in range(min(LONG, len(n) - i), 1, -1):
            w = n[i:i + k]
            if w in WORD and not (w in PLACE and i > 0 and un):   # a place name only at the start of a part, not inside a brand
                flush(); out.append(WORD[w]); i += k; break
        else: un += c; i += 1
    flush(); s = " ".join(out + ([end] if end else [])); return re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", s)).strip()
SAME = [("AUTOMOTIVE", "AUTOMOBILE"), ("ALUMINIUM", "ALUMINUM"), ("TRADE", "TRADING"), ("MATERIAL", "MATERIALS"), ("ELECTRONIC", "ELECTRONICS"), ("CLOTHING", "GARMENT"), ("APPAREL", "GARMENT"), ("INDUSTRY", ""), ("INDUSTRIAL", ""), ("INDUSTRIES", ""), ("TECHNOLOGIES", "TECHNOLOGY"), ("SCIENCE", ""), ("AND", ""), ("OF", ""), ("THE", ""), ("PHARMACEUTICALS", "PHARMACEUTICAL"), ("LOGISTIC", "LOGISTICS"), ("STORAGE", "WAREHOUSING"), ("SERVICES", "SERVICE"), ("PRODUCT", "PRODUCTS"), ("HOLDINGS", "HOLDING"), ("CHEMICALS", "CHEMICAL"), ("METALS", "METAL"), ("TEXTILES", "TEXTILE")]
_same = dict(SAME); END = {"CO", "LTD", "LIMITED", "COMPANY", "CORP", "CORPORATION", "INC", "LLC", "PLC", "STOCK", "JOINT", "SHARE"}
def key(e):   # the letters that count, without spaces: "Hubei Yinfeng Warehousing and Logistics Co., Ltd." and "HubeiYinfeng Storage Logistics" are one
    w = re.sub(r"[^A-Z0-9]+", " ", (e or "").upper().replace("'", "").replace("’", "")).split(); return "".join(_same.get(x, x) for x in w if x not in END)
