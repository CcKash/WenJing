# **WenJing（问荆）**


> 作者：CcKash
> 邮箱：CcKash@outlook.com

---

## 项目简介


WenJing（问荆），本质上是“个人或小型研究环境的交易辅助编排器”， 而非云端多租户回测平台或通用券商适配框架。整体的框架设计并无参考相关机构的经验，而是在Windows API、特定客户端软件、通达信行情、飞书开放平台等支持下，提供数据获取、策略判定以及委托交易（GUI）的执行链。

项目主要基于Python，主要的功能为：①多接口自动行情获取（AKShare；BaoStock；PyTDX）；②日频扫描且分频监控；③UI自动化执行委托且仓位确认（国泰海通通财网上交易委托系统）；④飞书即时通信的推送与指令回调。运行参数与敏感凭证经由加密配置文件集中管理，源码按模块划分职责，具备可溯的端到端执行链。

需要强调的是,该项目的实现路径以第三方平台与外部依赖为主，无法与内嵌QMT、券商API等专业程序相媲美。若存在“高频”、“批量”以及“稳定”等需求，建议使用更加专业的算法程序，本项目建议用于个人的中低频自动化交易或者策略的简易实盘研究。本文或项目之中，涉及实盘交易、合规要求与风险控制之处，均应在充分理解软件行为及相关协议条款等基础上独立评估。

---

## 后续版本

正在开发中的内容，如下：

- 支持同花顺GUI

- 支持TuShare

- 外置策略文件

- 交互界面

---

## 支持GUI


[国泰海通通财PC独立交易](https://www.gtht.com/download)

---

## 使用说明


- 项目概览：[中文概览](./Guide/Overview1.0_CN.md)

- 使用指南：[中文指南](./Guide/Guide_CN.md)

- 错误代码集：[错误代码集](./Guide/ErrorCode_CN.md)

- 配置参数详解：[配置参数详解](./Guide/ConfigExplanation_CN.xlsx) 

1. 详细查看[中文指南](./Guide/Guide_CN.md)，配置运行环境和飞书开放平台。

2. 运行[Setting](./CodeFile/Setting.py)文件，配置AutoTrade.json的参数。

3. 检查并编写[Strategy](./CodeFile/Strategy.py)文件，制定策略。

4. 检查并编写[Start](./CodeFile/Start.py)文件，尝试运行测试。

5. [MsgBot](./CodeFile/MsgBot.py)文件中，可添加或修改@命令。

---

## 声明


1.[WenJing](https://github.com/CcKash/WenJing)提供的任何内容仅供个人研究使用；

2.[WenJing](https://github.com/CcKash/WenJing)提供的任何内容均不构成投资建议，亦不对因使用或误用所导致的直接或间接损失承担责任；

3.实盘与合规事项仍须在充分理解[WenJing](https://github.com/CcKash/WenJing)项目的软件行为及相关协议条款的基础上独立评估；

3.请遵守[WenJing](https://github.com/CcKash/WenJing)使用的开源协议；

4.国泰海通、飞书、通达信等名称仅用于描述兼容对象，不代表任何官方背书；

5.[WenJing](https://github.com/CcKash/WenJing)中出现的名称、商标及界面描述，仅用于客观说明兼容性或使用场景，不构成对任何第三方的推荐、担保或商业背书；

6.[WenJing](https://github.com/CcKash/WenJing)的行情与数据可能经由公开接口、类爬虫请求等方式获取，其实现方式、频率与合规边界由使用者自行对照各平台协议、服务条款及适用法律并自担责任；

7.GUI自动化对交易客户端的操作不属于券商官方API路径，由此产生纠纷均由使用者自行处理;

8.[WenJing](https://github.com/CcKash/WenJing)里使用但未能及时披露或说明的开发者权益，请联系本人及时更改;

9.若认为相关内容或者代码涉嫌不当引用，请联系[WenJing](https://github.com/CcKash/WenJing)项目作者以便及时更正或删除。

---

## 特别鸣谢


- [AkShare](https://github.com/akfamily/akshare)

- [PyTDX](https://github.com/rainx/pytdx)

- [BaoStock](https://baostock.com/)

- [PyWinAuto](https://github.com/pywinauto/pywinauto)

- [飞书开放平台](https://open.feishu.cn/)

- [国泰海通通财PC独立交易](https://www.gtht.com/download)