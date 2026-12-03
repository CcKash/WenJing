# **WenJing（问荆）**

---

## 项目简介
WenJing（问荆），本质上是“个人或小型研究环境的交易辅助编排器”， 而非云端多租户回测平台或通用券商适配框架。整体的框架设计并无参考相关机构的经验，而是在Windows API、特定客户端软件、通达信行情、飞书开放平台等支持下，提供数据获取、策略判定以及委托交易（GUI）的执行链。

项目主要基于Python，主要的功能为：①多接口自动行情获取（AKShare；BaoStock；PyTDX）；②日频扫描且分频监控；③UI自动化执行委托且仓位确认（国泰海通通财网上交易委托系统）；④飞书即时通信的推送与指令回调。运行参数与敏感凭证经由加密配置文件集中管理，源码按模块划分职责，具备可溯的端到端执行链。

需要强调的是,该项目的实现路径以第三方平台与外部依赖为主，无法与内嵌QMT、券商API等专业程序相媲美。若存在“高频”、“批量”以及“稳定”等需求，建议使用更加专业的算法程序，本项目建议用于个人的中低频自动化交易或者策略的简易实盘研究。本文或项目之中，涉及实盘交易、合规要求与风险控制之处，均应在充分理解软件行为及相关协议条款等基础上独立评估。

---

## 支持GUI
[国泰海通通财PC独立交易](https://www.gtht.com/download)

---

## 使用说明
使用指南：[中文指南](./Guide/Guide_CN.md) 
错误代码集：[错误代码集](./Guide/ErrorCode_CN.md) 
配置参数详解：[配置参数详解](./Guide/ConfigExplanation_CN.xlsx) 

1. 详细查看[中文指南](./Guide/Guide_CN.md)，配置运行环境和飞书开放平台。
2. 运行[Setting](./CodeFile/Setting.py)文件，配置AutoTrade.json的参数。
3. 检查并编写[Strategy](./CodeFile/Strategy.py)文件，制定策略。
4. 检查并编写[Start](./CodeFile/Start.py)文件，尝试运行测试。
5. [MsgBot](./CodeFile/MsgBot.py)文件中，可添加或修改@命令。

---

## 声明

---


## 特别鸣谢

[AkShare](https://github.com/akfamily/akshare)
[PyTDX](https://github.com/rainx/pytdx)
[BaoStock](https://baostock.com/)
[PyWinAuto](https://github.com/pywinauto/pywinauto)
[飞书开放平台](https://open.feishu.cn/)
[国泰海通通财PC独立交易](https://www.gtht.com/download)

