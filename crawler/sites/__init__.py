"""站点适配器注册表。

新增站点只需：
1. 在本目录新建 <key>.py，实现 KEY/NAME/HOME/targets()/parse_list()/detail_url()/parse_detail()
2. 在下面的 REGISTRY 里登记
"""
from __future__ import annotations

from . import ciweimao, qidian, qimao, sfacg

REGISTRY = {
    m.KEY: m for m in (qimao, qidian, ciweimao, sfacg)
}

# 已探测但暂未适配的站点（记录原因，供后续补）
PENDING = {
    "fanqie": "番茄小说：榜单/书库页有字体混淆反爬，书名笔画被替换，暂无法可靠提取元数据",
    "jjwxc": "晋江文学城：作品库页依赖 JS 渲染，需找静态入口或接口",
    "zongheng": "纵横中文网：书库列表走接口加载，详情页待验证",
    "17k": "17K小说网：书库入口页面结构调整中，未找到稳定列表页",
    "faloo": "飞卢小说网：书库列表 URL 需重新定位",
}
