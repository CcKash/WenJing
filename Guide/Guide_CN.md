

# **问荆（WenJIng）指南**



>时间：2026.12.03
>作者：CcKash
>邮箱：CcKash@outlook.com

---

## 目录


### [一、简要介绍](#简要介绍)
### [二、环境部署](#环境部署)
#### [（一）环境管理](#环境管理)
#### [（二）模块安装](#模块安装)
### [三、参数配置](#参数配置)
#### [（一）飞书开放平台](#飞书开放平台)
#### [（二）参数详解](#参数详解)
##### [1.Trade 模块](#Trade模块)
##### [2.Msg 模块](#Msg模块)
##### [3.Data 模块](#Data模块)
##### [4.Strategy 模块](#Strategy模块)
##### [5.Start 模块](#Start模块)
### [四、声明](#声明)
### [五、结语](#结语)

---

## <span id="简要介绍">一、简要介绍</span>


WenJing（问荆），本质上是“个人或小型研究环境的交易辅助编排器”， 而非云端多租户回测平台或通用券商适配框架。整体的框架设计并无参考相关机构的经验，而是在Windows API、特定客户端软件、通达信行情、飞书开放平台等支持的前提下，提供数据获取、策略判定以及委托交易（GUI）的执行链。 

项目主要基于Python，主要的功能为：①多接口自动行情获取（AKShare；BaoStock；PyTDX）；②日频扫描且分频监控；③UI自动化执行委托且仓位确认（国泰海通通财网上交易委托系统）；④飞书即时通信的推送与指令回调。运行参数与敏感凭证经由加密配置文件集中管理，源码按模块划分职责，具备可追溯的端到端执行链。

需要强调的是,该项目的实现路径以第三方平台与外部依赖为主，无法与内嵌QMT、券商API等专业程序相媲美。若存在“高频”、“批量”以及“稳定”等需求，建议使用更加专业的算法程序，本项目建议用于个人的中低频自动化交易以及简单策略的实盘研究。本文或项目之中，涉及实盘交易、合规要求与风险控制之处，均应在充分理解软件行为及相关协议条款等基础上独立评估。

---

## <span id="环境部署">二、环境部署</span>
### <span id="环境管理">（一）环境管理</span>


该内容主要简单讲解Miniconda的使用方法，熟悉该部分内容的可跳转至[（二）模块安装](#模块安装)。

环境管理建议使用Anaconda或者Miniconda。以Miniconda为例，下载地址：[Miniconda](https://repo.anaconda.com/miniconda/)。

默认下载并安装最新版即可，建议选择26.1.1版本与开发者保持一致，以防后续出现无法预料的问题。安装完成之后，建议在终端使用`conda -version`命令来确认系统环境变量配置完成，若提示“不是命令”，则需自行配置系统环境变量，具体请依据关键词自行搜索即可。

Anaconda或Miniconda的系统环境变量配置完成之后，使用：`conda create -n envName python=3.10.20`命令，创建Python虚拟环境。建议的Python版本为3.10.20，与开发保持一致。成功创建名为envName的虚拟环境之后，通过：`conda env list`命令来查看虚拟环境列表，确认虚拟环境安装完成。

后续可通过`conda activate envName`来激活环境，其他操作请自行学习了解。

### <span id="模块安装">（二）模块安装</span>


该内容主要讲解Python模块安装，其中存在需要特别注意的问题，请尽量按照指南流程进行。

所需要按照的第三方模块支持，如文件所示：[Requirements](../requirements.txt) 。

建议将模块安装至虚拟环境中，建议步骤如下：
1. 优先使用`conda activate envName`命令激活虚拟环境；
2. 使用`pip install -r requirements.txt`批量安装模块或单个手动安装亦可；
3. 特别注意，经过多次实验，在所有模块安装完成之后，使用`conda install pywin32`命令来重装PyWin32模块，否则可能会出现部分子模块（wincom）缺失的情况。

---

## <span id="参数配置">三、参数配置</span>
### <span id="飞书开放平台">（一）飞书开放平台</span>


该部分内容涉及信息推送以及回调的功能，建议严格按照指南说明进行配置。

- 登录并进入飞书开发者后台：[飞书开放平台](https://open.feishu.cn/app)。

- 创建企业自建应用，详细信息可自行根据习惯进行填写，并无限制。
![创建企业自建应用](./images/Lark_CreateApp.png)

- 进入自建应用，添加机器人应用能力。
![添加机器人应用能力](./images/Lark_AddBotSkill.png)

- 进入权限管理，开通消息与群组的全部权限。
![开通消息与群组权限](./images/Lark_AddMsgAccess.png)

- 进入事件与回调的事件配置，事件配置的订阅方式选择“使用 长连接 接收事件”。
![设置长连接事件](./images/Lark_SetEvent.png)

- 进入事件与回调的事件配置，添加事件，添加消息与群主的所有事件。
![添加消息与群众事件](./images/Lark_AddMsgEvent.png)

- 进入事件与回调的回调配置，回调配置的订阅方式选择“使用 长连接 接收回调”。
![设置长连接回调](./images/Lark_SetBack.png)

- 进入事件与回调的回调配置，添加回调，添加所有回调。
![添加回调](./images/Lark_AddAllBack.png)

- 保存并发布新版本。

- 进入飞书APP，选择或者创建接收WenJing推送的群组。进入设置，将刚刚创建的企业自建应用添加为群机器人。
![添加群机器人](./images/Lark_AddGroupBot.png)

至此，飞书端的配置基本完成。需要注意的是，指南为简化搭建流程以及后续开发新功能的需要，开放的权限、事件、回调，基本处于溢出状态。若认为存在安全问题可自行研究并关闭部分权限。

### <span id="参数详解">（二）参数详解</span>


该部分是程序AutoTrade.json文件的参数详解，建议在使用前优先查看并配置，参数文件为：[ConfigExplanation](./ConfigExplanation_CN.xlsx) 。

#### <span id="Trade模块">1.Trade 模块</span>


- filePath
含义：交易客户端（国泰海通通财PC交易或同花顺）主程序exe的绝对路径或者相对路径。
示例（国泰海通）：C:\Kash\software\GTHT\ehtrade.exe
获取方法：在本机安装官方客户端后，右键快捷方式或属性查看目标路径，或在安装目录中查找。
![获取FilePath](./images/Config_GetFilePath.png)
**备注：建议采用绝对路径，注意是带主程序EXE的路径。**

- userName
含义：登录交易端所用的资金账号或客户号。
示例（国泰海通）：122782
获取方法：由开户券商提供，与手动登录的账号一致。
**备注：建议手动登录成功后填写。**

- password
含义：交易端登录密码。
示例（国泰海通）：888888
获取方法：由开户券商设定或自行修改后的交易密码。
**备注：建议手动登录成功后填写。**

- businessDepartment
含义：营业部或业务分支标识。
示例（国泰海通）：福建福州五一北路
获取方法：以券商客户端登录界面或客户经理说明为准；客户端登陆无要求时可留空字符串。
**备注：建议手动登录成功后填写。**

#### <span id="Msg模块">2.Msg 模块</span>


- msgEngine
含义：消息与指令机器人所用引擎类型标识。
示例（飞书）：LARK
获取方法：基于个人选择。
**备注：建议采用全英大写，目前只集成飞书。**

- sendMsg
含义：是否向消息引擎推送文本消息。
示例：true
获取方法：布尔值；true与 false代表是否推送信息。
**备注：建议采用全英小写，并保持开启状态，消息引擎才能够收到实时信息推送。**

- writeLog
含义：是否追加写入日志文件。
示例：true
获取方法：布尔值；true与 false代表是否写入文件。
**备注：建议采用全英小写，并保持开启状态，程序才能够实时写入日志信息并方便后期调试。**

- appId
含义：飞书企业自建应用的 App ID。
示例（飞书）：cli_a1f3daf7d89b1b1e
获取方法：进入飞书开发者后台，对应的企业自建应用（若无，请跳转[上节内容](#飞书开放平台)），查看凭证与基础信息。
![获取appID](./images/Config_GetAppIdSecret.png)
**备注：复制粘贴对应内容。**

- appSecret
含义：飞书企业自建应用的 App Secret。
示例（飞书）：6ooHLbaO5RJ7XNEWL4Q2lgN7uFLe8YDd
获取方法：进入飞书开发者后台，对应的企业自建应用（若无，请跳转[上节内容](#飞书开放平台)），查看凭证与基础信息。
![获取appSecret](./images/Config_GetAppIdSecret.png)
**备注：复制粘贴对应内容。**

- defaultChatId
含义：发送群聊的chat_id。
示例（飞书）：oc_c562f1c75f12633e7848f34a719bb119
获取方法：群聊唯一ID，客户端可在群设置最下方查看复制或调用；“获取用户或机器人所在群列表”、“搜索群”等[服务端API](https://waytoagi.feishu.cn/wiki/EfEpw2hpSiVVuRk9zi3cjrrAn6I)取得。
![获取群聊ID](./images/Config_GetDefaultChatId.png)
**备注：建议采用第一种方法，复制粘贴对应内容。**

- allowSend
含义：仅当消息类型在此列表中时才调用飞书发送。
示例：["error","tip","important","bar"]
获取方法：[msgModel](../CodeFile/MsgModel.py)中的msgCode。
**备注：建议全英小写并保留error与important即可。其中：error为程序错误信息；tip为提示信息；important为交易信息；bar为进度相关细节信息。**

- blockedChatIds
含义：群聊黑名单。
示例：[oc_c902f0c75f13544f9848e34b719ac857]
获取方法：同defaultChatId。
**备注：建议留空，该参数旨在便于后续多群聊推送时的管理。**

- blockedUserIds
含义：用户黑名单。
示例：[]
获取方法：可在@机器人的返回指令中获取。
**备注：@机器人处理指令时，程序会输出该用户的ID，该功能旨在便于后续多用户时的管理。**

- commandPrefix
含义：预留的指令前缀字符串。
示例：/wj
获取方法：可按扩展自行约定；留空则无需前缀。
**备注：建议自行设置。若为/wj，则@机器人执行命令指令时，需要添加此前缀，如：/wj 持仓。**

#### <span id="Data模块">3.Data 模块</span>


- tdxIp
含义：通达信行情服务器 IP。
示例：124.71.187.122
获取方法：详见pytdx与通达信行情站列表；留空会触发自动优选无需手动配置。
**备注：建议留空触发自动优选。**

- tdxPort
含义：通达信行情服务端口。
示例：7709
获取方法：常见为7709；留空会触发自动优选无需手动配置。
**备注：建议留空触发自动优选。**

#### <span id="Strategy模块">4.Strategy 模块</span>


- loopSleep_S
含义：策略扫描循环中随机，sleep的闭区间秒数 [min,Max]。
示例：[0,5]
获取方法：两元素数组;可按风控与负载调大区间。
**备注：建议采用[0,5]区间。**

- orderCheck_M
含义：下单后延迟N分钟再核对持仓是否变化。
示例：1
获取方法：浮点或整数均可，单位分钟； 0则不启用。
**备注：建议设置为1分钟。**

#### <span id="Start模块">5.Start 模块</span>


- saveTemp_D
含义：TempFile目录内文件保留天数。
示例：3
获取方法：整数，单位天；0则不启用。
**备注：建议采用3天。**

- monitorPeriod_M
含义：分钟级监控任务中休眠等待的周期长度。
示例：5
获取方法：整数，单位分钟。
**备注：建议设置为5分钟为周期，扫描目标股票列表。**

---

## <span id="声明">四、声明</span>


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

## <span id="结语">五、结语</span>


项目开启的初衷是为个人量化而设计，尽管目前[迅投QMT](https://www.thinktrader.net/)等量化工具早趋于完善。但是，作者仍然希望有适用于“小散户”和“学生”等“小资金群体”的低成本中低频个人量化方案，因此才敢“螳臂当车”姑且尝试，从0开始搭建量化交易体系。当然，这还是得益于完备的开发条件：[AkShare](https://github.com/akfamily/akshare)；[PyTDX](https://github.com/rainx/pytdx)；[BaoStock](https://baostock.com/)；[PyWinAuto](https://github.com/pywinauto/pywinauto)；[飞书开放平台](https://open.feishu.cn/)；[国泰海通通财PC独立交易](https://www.gtht.com/download)。

作者“非科班”出生，对GitHub以及Git等平台工具仍未熟悉，因此，该项目肯定不完善。例如：参数命名、代码习惯以及Bug测试等，均无法像各位一样浑然天成，存在的任何问题还请不吝赐教。尽管[WenJing](https://github.com/CcKash/WenJing)项目，没有什么亮点，其原理和代码也出奇的简单。但是作为作者的第一个GitHub项目，自当长期且精益求精地维护。当然，需要提前说明的是，由于能力所限，若未能达到预期，还请谅解。