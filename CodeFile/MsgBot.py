# WenJing（问荆）— 飞书指令机器人（长连接与命令分发）
# Copyright (C) 2026 CcKash
#
# 本文件为 WenJing（问荆）的一部分，可在遵守 GNU 通用公共许可证第三版（GPL-3.0-only）
# 的条件下再发布或修改；完整条款见仓库根目录 LICENSE（英文）。中文参考译本见
# LICENSE.zh-CN.md 与 LICENSE.zh-CN.html。
#
# SPDX-License-Identifier: GPL-3.0-only

import json
import threading
from concurrent.futures import ThreadPoolExecutor
import lark_oapi as lark


# 机器人基类
class bot_BASE:
    def __init__(
        self,
        msgEngine,
        tradeEngine,
        appId: str = "",
        appSecret: str = "",
        blockedChatIds=None,
        blockedUserIds=None,
        commandPrefix: str = "",
        taskScanDayBuy=None,
        taskMinBuy=None,
        taskMinSell=None,
    ):
        '''
        __init__ 主要用于绑定配置、消息引擎与交易端对象

        :param msgEngine: 消息格式化/发送器
        :param tradeEngine: 交易端对象
        :param appId: 飞书应用 App ID
        :param appSecret: 飞书应用 App Secret
        :param blockedChatIds: 群黑名单列表
        :param blockedUserIds: 用户黑名单列表
        :param commandPrefix: 指令前缀
        :param taskScanDayBuy: 手动触发日线扫描任务（callable）
        :param taskMinBuy: 手动触发分钟买入监控任务（callable）
        :param taskMinSell: 手动触发分钟卖出监控任务（callable）
        '''
        # 共享变量
        self.msgEngine = msgEngine
        self.tradeEngine = tradeEngine
        self.appId = appId or ""
        self.appSecret = appSecret or ""
        self._blockedChatIds = set(blockedChatIds or [])
        self._blockedUserIds = set(blockedUserIds or [])
        self.commandPrefix = commandPrefix or ""
        self.taskScanDayBuy = taskScanDayBuy
        self.taskMinBuy = taskMinBuy
        self.taskMinSell = taskMinSell
        # 加锁
        self._lock = threading.Lock()
        # 创建线程池
        # 线程池最大工作线程数为1，即串行执行
        self._executor = ThreadPoolExecutor(max_workers=1)

    # ============ 功能函数 ============
    # 投递消息到后台
    def submit(self, text):
        '''
        submit 主要用于将消息投递到后台串行执行（长连接回调需快速返回，故只投递不阻塞）

        :param text: 消息文本
        '''
        # 投递线程池，串行执行
        self._executor.submit(self._run, text)
    # 处理命令
    def handleCommand(self, text) -> None:
        '''
        handleCommand 主要用于根据消息内容解析并执行对应指令，未识别则回传提示。
        若配置中 commandPrefix 非空，则仅处理以前缀开头的消息，剥离前缀后再匹配指令；
        若前缀为空字符串，则不对消息作前缀约束。

        :param text: 消息文本
        '''
        try:
            raw = (text or "").strip()
            pfx = (self.commandPrefix or "").strip()
            if pfx:
                if not raw.startswith(pfx):
                    print(self.msgEngine.formatMsg('important', 'Unrecognized message', [f"Received: {text}", f'handleCommand_{text}']))
                    return
                body = raw[len(pfx) :].strip()
            else:
                body = raw

            # 尝试执行命令（在剥离前缀后的正文中匹配）
            if "持仓" in body:
                # 执行获取持仓命令
                df_result = self.tradeEngine.getPosition()
                # 提示执行完成
                print(self.msgEngine.formatMsg('important', 'Command executed successfully', [f"{str(df_result)}", f'handleCommand_{text}']))
            elif "资金" in body:
                # 执行获取资金命令
                df_result = self.tradeEngine.getMoney()
                # 提示执行完成
                print(self.msgEngine.formatMsg('important', 'Command executed successfully', [f"{str(df_result)}", f'handleCommand_{text}']))
            elif "更新" in body:
                # 执行更新个人信息命令
                self.tradeEngine.updatePersonalInfo()
                # 提示执行完成
                print(self.msgEngine.formatMsg('important', 'Command executed successfully', [f"Updated successfully", f'handleCommand_{text}']))
            elif "日线扫描" in body:
                # 手动启动日线扫描任务（后台线程，避免阻塞长连接回调）
                if self.taskScanDayBuy is None:
                    print(self.msgEngine.formatMsg('important', 'Unrecognized message', [f"Task not configured: day scan", f'handleCommand_{text}']))
                else:
                    threading.Thread(target=self.taskScanDayBuy, daemon=True).start()
                    print(self.msgEngine.formatMsg('important', 'Command executed successfully', [f"Day scan task started", f'handleCommand_{text}']))
            elif "分钟买卖" in body:
                # 手动启动分钟买卖监控任务（复用 taskBuy / taskSell，与定时任务一致）
                if self.taskMinBuy is None or self.taskMinSell is None:
                    print(self.msgEngine.formatMsg('important', 'Unrecognized message', [f"Task not configured: min trade", f'handleCommand_{text}']))
                else:
                    threading.Thread(target=self.taskMinBuy, daemon=True).start()
                    threading.Thread(target=self.taskMinSell, daemon=True).start()
                    print(self.msgEngine.formatMsg('important', 'Command executed successfully', [f"Min trade task started", f'handleCommand_{text}']))
            else:
                # 未识别指令，打印并回传
                print(self.msgEngine.formatMsg('important', 'Unrecognized message', [f"Received: {text}", f'handleCommand_{text}']))
        except Exception as e:
            # 机器人执行指令失败 (ErrorCode 15)
            print(self.msgEngine.formatMsg('error', 'The robot failed to execute the command - ErrorCode 15', e))
        # 串行执行
    # ============ 辅助函数 ============
    # 串行执行
    def _run(self, text) -> None:
        '''
        _run 主要用于在加锁下串行执行 handle_Command，异常时打印并回传飞书

        :param text: 消息文本
        :param meta: 消息元信息
        '''
        # 加锁
        with self._lock:
            # 尝试处理命令
            try:
                self.handleCommand((text or "").strip())
            except Exception as e:
                # 指令执行异常 (ErrorCode 14)
                print(self.msgEngine.formatMsg('error', 'Command execution exception - ErrorCode 14', e))

# 飞书机器人类
class bot_LARK(bot_BASE):

    # ============ 功能函数 ============
    # 启动飞书机器人
    def run(self):
        '''
        run 主要用于根据配置启动飞书长连接、注册消息回调并监听群聊指令

        '''
        try:
            # 校验 app 凭证
            appId = self.appId
            appSecret = self.appSecret

            # 注册群聊消息事件处理器
            eventHandler = (
                lark.EventDispatcherHandler.builder("", "")
                .register_p2_im_message_receive_v1(self._onGroupMessage)
                .build()
            )
            
    
            # 创建飞书长连接客户端
            cli = lark.ws.Client(appId, appSecret, event_handler=eventHandler, log_level=lark.LogLevel.INFO)
            
            # 输出提示信息
            print(self.msgEngine.formatMsg('tip', 'Robot started successfully', ["Connection successful", 'run']))

            # 启动长连接
            cli.start()
        except Exception as e:
            # 飞书机器人启动失败 (ErrorCode 16)
            print(self.msgEngine.formatMsg('error', 'Robot failed to start - ErrorCode 16', e))
    # ============ 辅助函数 ============
    # 解析飞书消息
    def _parseTextMessage(self, content: str):
        '''
        _parseTextMessage 主要用于从飞书 message.content（JSON 字符串）解析出纯文本

        :param content: 飞书消息 content 字符串
        :return: 解析后的纯文本
        '''
        try:
            return (json.loads(content or "{}").get("text", "") or "").strip()
        except Exception:
            return (content or "").strip()
    # 群聊消息回调
    def _onGroupMessage(self, data: lark.im.v1.P2ImMessageReceiveV1):
        '''
        _onGroupMessage 主要用于处理飞书群聊消息事件（解析、黑名单过滤后投递给基类处理命令）

        :param data: 飞书 P2 群聊消息事件
        '''
        try:
            # 尝试回调信息
            # 获取信息事件
            msgEvent = json.loads(lark.JSON.marshal(data, indent=0)).get("event", {})
            # 提取信息
            message = msgEvent.get("message") or {}
            senderInfo = msgEvent.get("sender") or {}
            chatId = message.get("chat_id")
            text = self._parseTextMessage(message.get("content", ""))
            mentions = message.get("mentions") or []
            sid = senderInfo.get("sender_id") or {}
            senderId = sid.get("open_id") or sid.get("user_id")

            # 仅当消息中 @ 了人时才处理
            if not mentions:
                return
            # 群聊黑名单检查
            if self._blockedChatIds and chatId in self._blockedChatIds:
                print(self.msgEngine.formatMsg('tip', f"Chat {chatId} in blocklist", [list(self._blockedChatIds), '_onGroupMessage']))
                return
            # 用户黑名单检查
            if self._blockedUserIds and senderId in self._blockedUserIds:
                print(self.msgEngine.formatMsg('tip', f"User {senderId} in blocklist", [list(self._blockedUserIds), '_onGroupMessage']))
                return
            self.submit(text)
        except Exception as e:
            # 群消息回调失败 (ErrorCode 17)
            print(self.msgEngine.formatMsg('error', 'Group message callback failed - ErrorCode 17', e))

# ============ 主函数 ============
# 创建并启动机器人
def main(
    msgEngine,
    tradeEngine,
    msgEngineType: str = "",
    appId: str = "",
    appSecret: str = "",
    blockedChatIds=None,
    blockedUserIds=None,
    commandPrefix: str = "",
    taskScanDayBuy=None,
    taskMinBuy=None,
    taskMinSell=None,
):
    '''
    main 主要用于根据消息配置、消息对象与交易端对象，创建并启动对应类型的指令 bot

    :param msgEngine: 消息格式化/发送器
    :param tradeEngine: 交易端对象
    :param msgEngineType: 消息引擎类型
    :param appId: 飞书应用 App ID
    :param appSecret: 飞书应用 App Secret
    :param blockedChatIds: 群黑名单列表
    :param blockedUserIds: 用户黑名单列表
    :param commandPrefix: 指令前缀
    :param taskScanDayBuy: 手动触发日线扫描任务（callable）
    :param taskMinBuy: 手动触发分钟买入监控任务（callable）
    :param taskMinSell: 手动触发分钟卖出监控任务（callable）
    '''
    try:
        # 校验消息引擎类型
        msgEngineType = (msgEngineType or "").strip().upper()

        # 按消息引擎选择 bot 类
        dict_botClass = {
            "LARK": bot_LARK,
        }

        # 按消息引擎选择 bot 类
        botClass = dict_botClass.get(msgEngineType,None)

        # 创建并启动 bot
        bot = botClass(
            msgEngine=msgEngine,
            tradeEngine=tradeEngine,
            appId=appId,
            appSecret=appSecret,
            blockedChatIds=blockedChatIds,
            blockedUserIds=blockedUserIds,
            commandPrefix=commandPrefix,
            taskScanDayBuy=taskScanDayBuy,
            taskMinBuy=taskMinBuy,
            taskMinSell=taskMinSell,
        )
        # 启动机器人
        bot.run()
    except Exception as e:
        # 机器人对象创建失败 (ErrorCode 18)
        print(msgEngine.formatMsg('error', 'Failed to create robot object - ErrorCode 18', e))



