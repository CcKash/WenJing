# WenJing（问荆）项目概览

> 为方便有意愿的开发者快速了解项目，因此使用AI Copilot对项目进行整合。
> 整合撰写 - By：Copilot
> 审核修改 - By：CcKash

---

## 1. 项目概述


[WenJing](https://github.com/CcKash/WenJing)是面向Windows桌面环境的A股自动化监控与交易程序。程序通过国泰海通通财客户端UI执行登录、查询和委托；通过AkShare、BaoStock和通达信接口获取股票列表、交易日历及行情；由策略模块筛选日线候选并执行分钟级买卖信号；同时支持飞书群消息通知和命令触发。

程序包含两个入口：
- **[Start](../CodeFile/Start.py)文件**：读取加密配置，初始化交易、行情、策略和消息引擎，启动定时任务和飞书机器人。
- **[Start](../CodeFile/Setting.py)文件**：交互式创建、查看和编辑配置，并调用 [ConfigModel](../CodeFile/ConfigModel.py)文件加密保存。

交易端UI控件名称、客户端版本及账户状态会影响自动化结果。程序执行交易委托前应先在受控环境验证配置与客户端行为。

---

## 2. 项目体系
### 2.1 体系图

```mermaid
flowchart LR
    Operator["使用者"]

    subgraph Config["配置管理"]
        Setting["Setting.py<br/>交互式配置"]
        ConfigModel["ConfigModel.py<br/>PBKDF2 & Fernet"]
        ConfigFile["CodeFile/autoTrade.json<br/>加密配置"]
        Operator --> Setting
        Setting --> ConfigModel
        ConfigModel <--> ConfigFile
    end

    subgraph Runtime["自动交易（运行）"]
        Start["Start.py<br/>入口；初始化；调度"]
        Strategy["Strategy.py<br/>筛选；信号；下单编排"]
        Data["DataModel.py<br/>股票数据；交易日历"]
        Trade["TradeModel.py<br/>国泰海通UI"]
        Msg["MsgModel.py<br/>格式化输出；日志；飞书推送"]
        Bot["MsgBot.py<br/>飞书长连接；指令分发"]
        Start --> Strategy
        Start --> Data
        Start --> Trade
        Start --> Msg
        Start --> Bot
        Strategy --> Data
        Strategy --> Trade
        Strategy --> Msg
        Bot --> Trade
        Bot --> Start
        Bot --> Msg
    end

    subgraph External["外部系统 & 数据源"]
        AK["AkShare"]
        BS["BaoStock"]
        TDX["通达信"]
        GTHT["国泰海通UI<br/>Windows客户端"]
        Feishu["飞书API<br/>长连接"]
    end

    Data --> AK
    Data --> BS
    Data --> TDX
    Trade <--> GTHT
    Msg --> Feishu
    Bot <--> Feishu

    subgraph Files["本地数据"]
        Save["SaveFile<br/>股票列表；交易日历；账户快照；操作台账"]
        Temp["TempFile<br/>日线扫描结果；日志"]
    end
    Data <--> Save
    Trade --> Save
    Strategy <--> Save
    Start --> Temp
    Msg --> Temp
    Strategy --> Temp
```

### 2.2 模块职责


| 模块 | 职责 | 主要交互 |
|---|---|---|
| [Start](../CodeFile/Start.py) | 初始化所有引擎；启动登录；注册日线扫描/买入/卖出/清理任务；启动机器人 | 其他运行时模块；`schedule`线程 |
| [Strategy](../CodeFile/Strategy.py) | 计算日线候选；分钟买入/卖出信号；编排数据读取和交易委托；记录操作结果 | `DataModel`；`TradeModel`；TA-Lib；CSV |
| [DataModel](../CodeFile/DataModel.py) | 股票列表；日线/分钟/实时行情；交易日历；通达信节点管理 | AkShare；BaoStock；pytdx；`SaveFile` |
| [TradeModel](../CodeFile/TradeModel.py) | 以WindowsUIAutomation登录客户端；读取持仓/委托/资金；买卖和撤单 | pywinauto；pywin32；国泰海通客户端 |
| [MsgModel](../CodeFile/MsgModel.py) | 统一格式化消息；可选写日志和向飞书发送通知 | requests；飞书API；`TempFile` |
| [MsgBot](../CodeFile/MsgBot.py) | 接收飞书群消息；执行黑名单/前缀检查；分派查询或任务命令 | lark-oapi；`TradeModel`；`Start.py`；回调 |
| [ConfigModel](../CodeFile/ConfigModel.py) | 加密配置的读写；密文格式校验 | cryptography；`autoTrade.json` |
| [Setting](../CodeFile/Setting.py) | 配置向导；分组编辑；敏感值遮罩；保存确认 | `ConfigModel.py` |

- 需要注意的是，[Setting](../CodeFile/Setting.py)是独立交互程序，不由自动交易主入口自动启动。

---

## 3. 项目流程
### 3.1 主程序逻辑图


```mermaid
flowchart TD
    A["启动Start.py"] --> B["创建SaveFile；TempFile"]
    B --> C["提示输入autoTrade.json密码"]
    C --> D{"密文解密与JSON解析成功？"}
    D -- 否且为密码错误 --> C
    D -- 否且为其他错误 --> E["抛出错误并停止初始化"]
    D -- 是 --> F["创建消息；交易；行情；策略引擎"]
    F --> G["根据saveTemp_D参数清理文件"]
    G --> H["登录国泰海通客户端"]
    H --> I["确认环境；获取主窗口；刷新账户快照"]
    I --> J["注册定时任务"]
    J --> K["每秒运行待执行任务（后台线程）"]
    J --> L["启动飞书机器人长连接"]
    K --> M["00:05 日线扫描任务"]
    K --> N["09:30 分钟买入监控"]
    K --> O["09:30 分钟卖出监控"]
    K --> P["18:00 临时文件清理"]
```

- 定时器按每天的墙上时钟注册任务。
- 任务函数自身按交易日历判断是否执行。
- 分钟监控在交易日循环运行，午间（11:30–13:00）休眠，下午（15:00）退出。间隔由`start.monitorPeriod_M`参数控制。
- 若需要在盘中启动分钟买卖任务，需要@机器人执行。

### 3.2 策略逻辑图


```mermaid
flowchart TD
    A["交易日（00:05）taskScanDayBuy"] --> B["读取交易日历；确认交易日"]
    B --> C["获取A股市场股票列表；排除指定类别/名称"]
    C --> D["依次读取历史日线数据"]
    D --> E["日线蓄势信号（内置参考策略）：量增价平；区间压缩；量均线趋势"]
    E --> F["市场热度信号（内置参考策略）：全市场通过率/候选近1日收益广度门控"]
    F --> G["写入TempFile（日期_Buy/Pass/Error.csv）"]
    G --> H["交易日（09:30）启动taskBuy；taskSell"]

    H --> I["taskBuy：读取上一交易日Buy候选"]
    I --> J["逐个获取分钟线与日线"]
    J --> K["分钟买入信号（内置参考策略）：日内低位；VWAP；BBI黄线；回调反弹；量能结构"]
    K --> L{"信号通过且可买至少100股？"}
    L -- 是 --> M["调用orderBuy并刷新账户快照"]
    M --> N["追加SaveFile/Operation.csv买入记录"]
    L -- 否 --> P["记录Pass/Error"]

    H --> Q["taskSell：从Operation.csv读取每只股票最新记录"]
    Q --> R["仅对最后操作为Buy的持仓监控"]
    R --> S["T+1保护；获取日线/分钟线"]
    S --> T["分钟卖出信号（内置参考策略）：峰值回撤止损；看空量价结构；黄线/VWAP破位"]
    T --> U{"卖出信号且记录数量至少100股？"}
    U -- 是 --> V["调用orderSell并刷新账户快照"]
    V --> W["追加SaveFile/Operation.csv卖出记录"]
    U -- 否 --> X["记录Pass/Error"]

    M -. "orderCheck_M > 0 时延迟复核" .-> Y["对比持仓变化；未达最小变化则撤单"]
    V -. "orderCheck_M > 0 时延迟复核" .-> Y
```

- 图示信号为项目内置的参考策略（强滞后性），实盘使用，请注意及时修改。
- 请注意，卖出的监控股票受制于CSV文件，存在诸多潜在BUG。

### 3.3 飞书群指令处理逻辑图


```mermaid
sequenceDiagram
    participant U as 群聊用户
    participant L as 飞书长连接
    participant B as MsgBot
    participant Q as 串行线程池
    participant T as TradeModel / Start 任务
    participant M as MsgModel

    U->>L: 群聊消息（需 @ 机器人）
    L->>B: 消息事件回调
    B->>B: 解析文本、群/用户黑名单检查
    B->>Q: submit(text)
    Q->>B: handleCommand(text)
    B->>B: 检查 commandPrefix 并匹配命令
    alt 持仓 / 资金 / 更新
        B->>T: 查询或刷新账户信息
    else 日线扫描 / 分钟买卖
        B->>T: 在后台线程启动相应 Start 任务
    else 未识别
        B->>M: 格式化提示
    end
    B->>M: 记录命令执行结果
    M->>L: 若启用且消息类型在 allowSend 中则推送
```

- 内置支持的消息命令关键字为“持仓”“资金”“更新”“日线扫描”“分钟买卖”等，请自行添加或者删除。
- 消息机器人目前仅映射`LARK`类型
- 群消息回调要求消息包含mentions，且不在配置的群/用户黑名单内。

---

## 4. 配置与文件
### 4.1 配置分组


运行时配置由[Setting](../CodeFile/Setting.py)的默认模板定义，并由[Start](../CodeFile/Start.py)读取：

| 分组 | 字段 | 用途 |
|---|---|---|
| `trade` | `filePath`、`userName`、`password`、`businessDepartment` | 客户端路径及登录信息 |
| `msg` | `msgEngine`、`sendMsg`、`writeLog`、`appId`、`appSecret`、`defaultChatId`、`allowSend`、`blockedChatIds`、`blockedUserIds`、`commandPrefix` | 飞书消息；日志；机器人权限过滤 |
| `data` | `tdxIp`、`tdxPort` | 通达信行情服务器 |
| `strategy` | `loopSleep_S`、`orderCheck_M` | 扫描随机间隔和委托延迟复核 |
| `start` | `saveTemp_D`、`monitorPeriod_M` | 临时文件保留天数和分钟监控周期 |

- `autoTrade.json`加密方式：`ATENC1`文件头 & 随机盐 & PBKDF2-HMAC-SHA256派生密钥 & Fernet。
- 参数详解，请查看[中文指南](./Guide_CN.md)的第三章第一节“飞书开放平台”。

### 4.2 本地文件


| 路径 | 用途 |
|---|---|
| `SaveFile/AllCode.csv` | 股票代码和名称缓存 |
| `SaveFile/TradeDate.csv` | 交易日历缓存 |
| `SaveFile/PersonalInfo_Position.csv` | 交易端持仓快照 |
| `SaveFile/PersonalInfo_Order.csv` | 交易端委托快照 |
| `SaveFile/PersonalInfo_Money.csv` | 交易端资金快照 |
| `SaveFile/Operation.csv` | 策略买卖操作记录；按日期、代码、操作类型去重 |
| `TempFile/YYYYMMDD_Buy.csv` | 日线筛选通过候选 |
| `TempFile/YYYYMMDD_Pass.csv` | 日线筛选未通过记录 |
| `TempFile/YYYYMMDD_Error.csv` | 日线扫描错误记录 |
| `TempFile/Log_YYYYMMDD.txt` | 可选的按日运行日志 |

- 项目运行时会生成或更新部分文件
- 初始目录快照不一定包含所有运行产物。
- `SaveFile`、`TempFile` 使用当前工作目录下的相对路径。因此，建议从项目根目录执行脚本。

---

## 5. 函数目录


以下目录按源码模块列出全部函数定义。

### 5.1 `CodeFile/Start.py`

| 函数 | 说明 |
|---|---|
| `_cleanTempFiles(saveTemp_D=3)` | 按修改时间清理`TempFile`中超过保留天数的文件；非正数不清理。 |
| `initialize()` | 创建数据目录；解密配置；初始化消息/交易/行情/策略引擎；执行临时文件清理。 |
| `taskScanDayBuy()` | 校验当日交易日后，调用策略引擎完成全市场日线买入候选扫描。 |
| `taskBuy()` | 交易日分钟买入监控循环；处理中午休市、下午截止、周期休眠；合并写入买入台账。 |
| `taskSell()` | 交易日分钟卖出监控循环；处理中午休市、下午截止、周期休眠；并合并写入卖出台账。 |
| `scheduleTask()` | 注册00:05日线扫描、09:30买卖任务及18:00临时文件清理。 |
| `run_scheduler()` | 循环运行`schedule.run_pending()`，每秒检查一次待执行任务。 |
| `main()` | 初始化、登录与准备交易客户端；启动调度线程；启动消息机器人。 |

### 5.2 `CodeFile/Strategy.py`

| 函数 | 说明 |
|---|---|
| `strategy_BASE.__init__(loopSleep_S, dataEngine, msgEngine, tradeEngine, orderCheck_M)` | 保存策略依赖、扫描随机休眠区间和订单复核延时。 |
| `strategy_BASE._orderCheckAfterDelay(stockCode, operation, beforeQty, orderAmount)` | 延时刷新持仓并验证数量变化；未满足预期则撤单、刷新账户并删除对应操作记录。 |
| `strategy_BASE._startOrderCheckThread(stockCode, operation, beforeQty, orderAmount)` | 仅当`orderCheck_M > 0`时启动后台延迟复核线程。 |
| `strategy_BASE._getMaxBuyAmount(closePrice, positionCapRatio=1.0)` | 根据可用资金、价格、100股整手及可选单票资金比例计算最大买入数量。 |
| `strategy_BASE._mergeDayMinExt(stockCode, df_stockDayData, df_stockMinData)` | 将最新分钟K线并入日线；若日期相同则替换当日日线末行。 |
| `strategy_BASE._calcYellowLine(close)` | 用MA3、MA6、MA12、MA24的均值计算BBI黄线。 |
| `strategy_BASE._peakSinceBuy(stockCode, buyPrice, buyDate, df_stockDayData, df_stockMinData)` | 汇总买入日以来日线最高价及当日分钟最高价，估算持仓峰值。 |
| `strategy_BASE._intradayVwap(minHigh, minLow, minClose, minAmount)` | 以典型价和成交额近似成交量，计算截至当前分钟的 VWAP。 |
| `strategy_BASE._yellowFromDayMinExt(stockCode, df_stockDayData, df_stockMinData)` | 拼接日线与最新分钟数据并计算最新黄线；返回指标及中间序列。 |
| `strategy_BASE._checkMinuteBuyPath(minClose, minLow, minHigh)` | 检查自适应窗口中是否先有足够回调、再从低点反弹。 |
| `strategy_BASE._checkMinuteVolumePattern(minAmount, minClose, minOpen)` | 检查回调量缩、当前分钟量能温和扩张且分钟涨幅不过大。 |
| `strategy_BASE._isDayBuySignal(stockCode, df_stockDayData)` | 判断日线蓄势条件：近5日未大涨、量增价平、区间压缩、位置不过高、MA5 成交额高MA20。 |
| `strategy_BASE._isMinBuySignal(stockCode, df_stockDayData, df_stockMinData)` | 判断分钟低位承接信号：日内位置、VWAP、黄线支撑、阳线/下影线、回调反弹路径与量能。 |
| `strategy_BASE._isMinSellSignal(stockCode, df_stockDayData, df_stockMinData)` | 根据买入记录、峰值回撤、放量阴线、量价背离、黄线和 VWAP 破位判断卖出。 |
| `strategy_BASE.scan_allDayBuyStock()` | 扫描股票列表、过滤类别、逐股获取日线并评估信号；应用全市场广度门控后保存Buy/Pass/ErrorCSV。 |
| `strategy_BASE.taskMinBuy(df_dayBuy=pd.DataFrame())` | 加载日线候选，逐股获取行情、评估分钟买入信号、计算可买数量、委托并返回Buy/Pass/Error。 |
| `strategy_BASE.taskMinSell(df_daySell=pd.DataFrame())` | 从操作台账选择最新仍为Buy的记录，应用T+1防护，评估分钟卖出信号、委托并返回结果表。 |

### 5.3 `CodeFile/TradeModel.py`

| 函数 | 说明 |
|---|---|
| `trade_GTHT.__init__(filePath, userName, passWord, businessDepartment, msgEngine)` | 连接或启动交易客户端，等待窗口就绪并为指定交易方法加锁。 |
| `trade_GTHT.logIn()` | 在客户端填写账号/密码，选择营业部并等待交易主窗口。 |
| `trade_GTHT.verifyPassword()` | 在交易端锁定窗口输入交易密码并确认解锁。 |
| `trade_GTHT.getMainTrade()` | 获取并前置主交易窗口。 |
| `trade_GTHT.confirmVirtualMachine()` | 处理客户端环境确认窗口。 |
| `trade_GTHT.getPosition(autoLock=True)` | 从客户端持仓树控件读取列头和行，构建持仓DataFrame；可自动解锁/重新锁定。 |
| `trade_GTHT.getOrder(autoLock=True)` | 从撤单页面读取当前委托列表并构建DataFrame；可自动锁定。 |
| `trade_GTHT.getMoney(autoLock=True)` | 从资金页面读取资金字段并按UI固定位置匹配成DataFrame。 |
| `trade_GTHT.orderBuy(stockCode, buyPrice, buyAmount, autoLock=True)` | 在买入页面填写代码、价格、数量，处理确认/提示窗口并提交委托。 |
| `trade_GTHT.orderSell(stockCode, sellPrice, sellAmount, autoLock=True)` | 在卖出页面填写代码、价格、数量，处理确认/提示窗口并提交委托。 |
| `trade_GTHT.cancelOrder(stockCode, autoLock=True)` | 在撤单页面定位指定股票委托并确认撤单。 |
| `trade_GTHT.lockTrade()` | 点击交易端锁屏控件。 |
| `trade_GTHT.updatePersonalInfo(autoLock=True)` | 汇总持仓、委托和资金数据，并通过临时文件替换原子写入三个账户快照CSV。 |
| `updatePersonalInfo._atomicToCsv(df, finalPath)`（嵌套） | 先写入`.tmp` 文件，再用 `os.replace` 替换目标CSV。 |
| `trade_GTHT._windowTopMax(window, top=True, max=True)` | 按需将窗口置前并最大化。 |
| `trade_GTHT._autoLockWrap(a_func)` | 返回在可重入UI锁内执行原方法的包装器。 |
| `_autoLockWrap.wrapper(*args, **kwargs)`（嵌套） | 获取`_tradeUiLock`后转调被包装方法。 |
| `trade_GTHT._initAutoLockMethods()` | 将登录、查询、下单、撤单、刷新等 UI 方法包裹在交易锁中。 |

### 5.4 `CodeFile/DataModel.py`

| 函数 | 说明 |
|---|---|
| `data_BASE.__init__(tdxIp, tdxPort, msgEngine, configEngine=None)` | 保存依赖并创建/连接通达信行情 API。 |
| `data_BASE.getAllCode()` | 获取AkShareA股代码名称；失败时读缓存，并补充市场名称和市场编号。 |
| `data_BASE.getHistData(stockCode, sDate, eDate, adjust)` | 按新浪AkShare、腾讯AkShare、BaoStock顺序获取并标准化历史日线，单源限时90秒。 |
| `data_BASE.getNowData(ls_stockCode)` | 通过通达信获取股票实时报价；出现异常时返回空表。 |
| `data_BASE.getMinData(stockCode)` | 通过通达信获取分钟K线，补充日期/代码、转换成交额单位并标准化。 |
| `data_BASE.getLastTradeDate(index=-1)` | 从交易日历中取指定索引的最近交易日并格式化为`YYYYMMDD`。 |
| `data_BASE.getCalendarTradeDate()` | 获取AkShare交易日历；失败时读缓存并将日期转为`date`。 |
| `data_BASE._tryAK_SN(stockCode, sDate, eDate, adjust)` | 获取AkShare新浪日线数据并映射为统一字段。 |
| `data_BASE._tryAK_TX(stockCode, sDate, eDate, adjust)` | 获取AkShare腾讯日线数据并映射为统一字段。 |
| `data_BASE._tryBS(stockCode, sDate, eDate, adjust)` | 登录BaoStock、按日期和复权参数获取日线，并在结束时登出。 |
| `data_BASE._tryTDX(stockCode, sDate, eDate, adjust)` | 从通达信获取未复权日线的内部接口实现；当前`getHistData()`主链未调用此方法（备用，未解决复权问题）。 |
| `data_BASE._fetchWithTimeout(fetchFunc, timeoutSec, stockCode="", sourceLabel="")` | 在线程池执行行情拉取并限时等待；超时记错误并返回空DataFrame。 |
| `data_BASE._standardData(df_data)` | 统一日期、代码、OHLC与成交额字段的数据类型及精度。 |
| `data_BASE._createTdxApi(ip, port)` | 创建并连接通达信API；连接失败时尝试更新节点后重连。 |
| `data_BASE._updateTdxServer()` | 测速通达信节点，选择响应最快节点，更新加密配置并替换 API 实例。 |

### 5.5 `CodeFile/MsgBot.py`

| 函数 | 说明 |
|---|---|
| `bot_BASE.__init__(...)` | 保存消息/交易依赖、飞书凭据、黑名单、命令前缀和任务回调，创建锁与单线程池。 |
| `bot_BASE.submit(text)` | 将消息提交至单线程执行器，避免在长连接回调内同步处理命令。 |
| `bot_BASE.handleCommand(text)` | 按前缀和关键字分派持仓、资金、更新、日线扫描或分钟买卖命令。 |
| `bot_BASE._run(text)` | 在互斥锁内调用命令处理函数并记录异常。 |
| `bot_LARK.run()` | 注册飞书群消息事件回调并启动飞书WebSocket长连接。 |
| `bot_LARK._parseTextMessage(content)` | 从飞书JSON消息内容提取文本；解析失败时返回原始文本。 |
| `bot_LARK._onGroupMessage(data)` | 解析群消息，仅处理@机器人消息，检查群/用户黑名单后异步投递。 |
| `main(msgEngine, tradeEngine, ...)` | 按`msgEngineType`创建并运行对应机器人，目前注册 `LARK`。 |

### 5.6 `CodeFile/MsgModel.py`

| 函数 | 说明 |
|---|---|
| `msg_BASE.__init__(...)` | 初始化消息引擎类型、飞书凭据、通知目标、推送白名单和日志开关。 |
| `msg_BASE.formatMsg(msgCode, overallText="None", object=None, notSend=False)` | 统一格式化error/tip/bar/important等消息；按配置写日志并可选择推送。 |
| `msg_BASE._sendMsg(formatted_text)` | 按消息引擎类型分发发送；目前支持LARK。 |
| `msg_BASE._sendMsg_LARK(text, chat_id=None)` | 获取飞书tenant access token并调用消息API发送文本。 |
| `msg_BASE._writeLog(text)` | 按日期将消息追加到`TempFile/Log_YYYYMMDD.txt`。 |

### 5.7 `CodeFile/ConfigModel.py`

| 函数 | 说明 |
|---|---|
| `config_BASE.__init__(cfg_path=None)` | 初始化配置路径、密文标记、盐长度、PBKDF2 迭代次数及最近密码缓存。 |
| `config_BASE._deriveFernetKey(password, salt)` | 使用PBKDF2-HMAC-SHA256派生Fernet密钥。 |
| `config_BASE._isEncryptedFile(cfg_path=None)` | 检查文件是否存在且具有`ATENC1`密文标记。 |
| `config_BASE.load(password, cfg_path=None)` | 校验密文格式、派生密钥、解密并解析JSON配置字典。 |
| `config_BASE.saveEncrypted(data, password, cfg_path=None)` | 使用随机盐加密JSON字典并写入配置文件。 |

### 5.8 `CodeFile/Setting.py`

| 函数 | 说明 |
|---|---|
| `_defaultConfig()` | 返回 trade/msg/data/strategy/start 五个配置分组的默认骨架。 |
| `_promptLang()` | 优先读取`WENJING_LANG`，否则交互选择中英文。 |
| `_sectionKeysOrdered(section, data)` | 按字段元数据顺序返回分组字段，未登记字段按名称排序追加。 |
| `setting_BASE.__init__(cfgPath, lang)` | 初始化配置路径、语言、配置引擎和编辑/保存状态。 |
| `setting_BASE._uiText(key)` | 依当前语言取得UI文案。 |
| `setting_BASE._deepMerge(base, overlay)` | 将覆盖配置递归合并至默认配置字典。 |
| `setting_BASE._ensureStructure()` | 将现有配置合并到默认骨架，补齐新增分组和键。 |
| `setting_BASE._maskConfig()` | 深拷贝配置并遮罩交易密码、飞书 App Secret。 |
| `setting_BASE._parseBool(raw)` | 将中英文布尔输入解析为`True`/`False`；空值或无法识别返回`None`。 |
| `setting_BASE._parseListStr(raw)` | 将JSON数组或逗号分隔输入解析为字符串列表。 |
| `setting_BASE._parseLoopPair(raw)` | 将两个逗号分隔数字解析为浮点数区间。 |
| `setting_BASE._editValue(section, key, current, meta)` | 按字段类型进行交互式编辑，保留回车原值；敏感字段要求两次输入一致。 |
| `setting_BASE.loadOrCreate()` | 解密加载既有配置；若文件不存在则加载默认模板并暂缓落盘。 |
| `setting_BASE._readPasswordTwice(prompt=None)` | 两次读取并校验加密密码一致且非空。 |
| `setting_BASE.editSection(section)` | 循环展示并编辑单个配置分组的字段。 |
| `setting_BASE.fullWalkthrough()` | 按trade→msg→data→strategy→start顺序逐项编辑配置。 |
| `setting_BASE.runInteractive()` | 运行主菜单，支持查看、分组编辑、全量向导、切换语言、换密码、保存或放弃。 |
| `main()` | 解析命令行路径和界面语言，创建配置编辑器并运行交互流程。 |
