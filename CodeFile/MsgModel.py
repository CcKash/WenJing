# WenJing（问荆）— 消息格式化、日志与飞书发送
# Copyright (C) 2026 CcKash
#
# 本文件为 WenJing（问荆）的一部分，可在遵守 GNU 通用公共许可证第三版（GPL-3.0-only）
# 的条件下再发布或修改；完整条款见仓库根目录 LICENSE（英文）。中文参考译本见
# LICENSE.zh-CN.md 与 LICENSE.zh-CN.html。
#
# SPDX-License-Identifier: GPL-3.0-only

import json
import time
import requests
from pathlib import Path


# 消息引擎类
class msg_BASE:
    def __init__(
        self,
        msgEngineType,
        sendMsg,
        appId: str = "",
        appSecret: str = "",
        defaultChatId: str = "",
        allowSend=[],
        writeLog: bool = False,
    ):
        """
        __init__ 初始化消息引擎

        :param msgEngineType: 消息引擎类型
        :param sendMsg: 是否尝试发送到飞书
        :param appId: 飞书应用 App ID
        :param appSecret: 飞书应用 App Secret
        :param defaultChatId: 默认发送群 chat_id
        :param allowSend: 允许发送的群列表
        :param writeLog: 是否写入日志
        """
        self.msgEngineType = msgEngineType
        self.sendMsg = sendMsg
        self.appId = appId
        self.appSecret = appSecret
        self.defaultChatId = defaultChatId
        self.allowSend = allowSend
        self.writeLog = bool(writeLog)

    # ============ 功能函数 ============
    # 统一化文字格式
    def formatMsg(self, msgCode, overallText="None", object=None,notSend=False):
        """
        formatMsg 主要用于统一化文字格式

        :param msgCode: 信息代码
        :param overallText: 总体描述文字
        :param object: 细节信息对象。若为 Error 则传捕获对象；若为一般信息则传入列表 [信息, 函数]
        :param notSend: 是否强制不发送。强制禁止遍历中的各个状态信息发送。
        """
        try:
            # 获取当前时间
            local_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time()))

            # 按 msgCode 组装格式文本（Error / Tip / None）
            if msgCode == "error":
                sig = ""
                if object is not None and getattr(object, "__traceback__", None) is not None:
                    sig = str(object.__traceback__.tb_lineno)
                format_text = (
                    f"\n#[<Time>:{str(local_time)}\t<Error>:{str(overallText)}\t<Signal>:{sig}]\n[<Detail>]:\n\t{str(repr(object))}"
                )
            elif msgCode == "tip":
                sig = str(object[1]) if isinstance(object, (list, tuple)) and len(object) > 1 else ""
                det = str(object[0]) if isinstance(object, (list, tuple)) and len(object) > 0 else ""
                format_text = (
                    f"\n#[<Time>:{str(local_time)}\t<Tip>:{str(overallText)}\t<Signal>:{sig}]\n[<Detail>]:\n\t{str(det)}"
                )
            elif msgCode == "bar":
                sig = str(object[1]) if isinstance(object, (list, tuple)) and len(object) > 1 else ""
                det = str(object[0]) if isinstance(object, (list, tuple)) and len(object) > 0 else ""
                format_text = (
                    f"\n#[<Time>:{str(local_time)}\t<Tip>:{str(overallText)}\t<Signal>:{sig}]\n[<Detail>]:\n\t{str(det)}"
                )
            elif msgCode == "important":
                sig = str(object[1]) if isinstance(object, (list, tuple)) and len(object) > 1 else ""
                det = str(object[0]) if isinstance(object, (list, tuple)) and len(object) > 0 else ""
                format_text = (
                    f"\n#[<Time>:{str(local_time)}\t<Important>:{str(overallText)}\t<Signal>:{sig}]\n[<Detail>]:\n\t{str(det)}"
                )
            else:
                format_text = (
                    f"\n#[<Time>:{str(local_time)}\t<None>:{str(overallText)}\t<Signal>:None]\n[<Detail>]:\n\tNone"
                )

            # 每次 formatMsg 都可选写入日志（按日期分文件）
            self._writeLog(format_text)

            

            # 若sendMsg为True 且 允许发送 且 通过白名单则尝试发送
            if (self.sendMsg) and (not notSend) and (msgCode in self.allowSend):
                # 尝试发送
                try:
                    # 发送成功
                    self._sendMsg(format_text)
                except Exception as e:
                    # 发送失败
                    # 强制不发送信息(避免递归调用)
                    # 信息发送失败 (ErrorCode 11.1)
                    print(self.formatMsg("error", "Message failed to send - ErrorCode 11.1", e, notSend=True))
            
            # 返回格式化文本
            return format_text
        except Exception as e:
            # 文本格式化失败 (ErrorCode 11)
            print(self.formatMsg("error", "Text formatting failed - ErrorCode 11", e))
    # 发送消息
    def _sendMsg(self, formatted_text):
        '''
        _sendMsg 根据消息引擎类型发送消息
        
        :param formatted_text: 发送文本
        '''
        try:
            # 根据引擎类型分发
            if self.msgEngineType == "LARK":
                return self._sendMsg_LARK(formatted_text)
            else:
                # 不支持的引擎类型则提示并返回
                print(self.formatMsg("tip", "Unsupported message engine type", [self.msgEngineType, "_sendMsg"]))
        except Exception as e:
            # 无法根据引擎选择发送信息 (ErrorCode 12)
            print(self.formatMsg("error", "Unable to send messages based on engine selection - ErrorCode 12", e))
    # ============ 辅助函数 ============
    # 发送飞书消息
    def _sendMsg_LARK(self, text, chat_id=None):
        '''
        _sendMsg_LARK 通过AppBot发送文本消息到飞书
        
        :param text: 发送的消息文本
        :param chat_id: 目标群 chat_id；若为空，则使用配置中的 notify.defaultChatId
        '''
        try:
            

            appId = self.appId
            appSecret = self.appSecret
            target_chat_id = chat_id or self.defaultChatId

            # 校验 app 凭证与目标 chat_id
            if not appId or not appSecret:
                print(self.formatMsg("tip", "App Bot credentials not configured, cannot send Feishu message (check msg.appId/msg.appSecret in autoTrade.json).", ["Check msg.appId/appSecret", "_sendMsg_LARK"]))
                return False
            if not target_chat_id:
                print(self.formatMsg("tip", "Default chat_id not configured and no chat_id specified (check msg.defaultChatId in autoTrade.json).", ["Check msg.defaultChatId", "_sendMsg_LARK"]))
                return False

            # 尝试发送信息到飞书
            # 获取 tenant_access_token
            token_resp = requests.post(
                "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                json={"app_id": appId, "app_secret": appSecret},
                timeout=5,
            )
            token_data = token_resp.json()

            # 校验 token 响应
            if token_resp.status_code != 200 or token_data.get("code") not in (0, None):
                # 获取租户访问令牌失败 (ErrorCode 13.1)
                print(self.formatMsg("error", "Failed to get tenant_access_token - ErrorCode 13.1", token_data))
                return False
            tenant_access_token = token_data.get("tenant_access_token")
            if not tenant_access_token:
                # 租户访问令牌为空 (ErrorCode 13.2)
                print(self.formatMsg("error", "tenant_access_token is empty - ErrorCode 13.2", token_data))
                return False

            # 发送文本消息到飞书
            msg_body = {
                "receive_id": target_chat_id,
                "msg_type": "text",
                "content": json.dumps({"text": text}),
            }
            msg_resp = requests.post(
                "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id",
                headers={
                    "Authorization": f"Bearer {tenant_access_token}",
                    "Content-Type": "application/json; charset=utf-8",
                },
                json=msg_body,
                timeout=5,
            )
            msg_data = msg_resp.json()

            # 校验发送响应
            if msg_resp.status_code != 200 or msg_data.get("code") != 0:
                # 发送响应错误，飞书信息发送失败 (ErrorCode 13.3)
                print(self.formatMsg("error", "Failed to send Feishu message - ErrorCode 13.3", msg_data))
                return False
            
            return True
        except Exception as e:
            # 发送飞书消息时发生异常 (ErrorCode 13)
            print(self.formatMsg("error", "Exception occurred while sending Feishu message - ErrorCode 13", e))
            return False
    # 写入日志
    def _writeLog(self, text: str):
        '''
        _writeLog 主要用于将文本写入日志文件
        
        :param text: 写入的文本
        '''
        if not self.writeLog:
            return
        try:
            # 使用相对路径，日志写入当前运行目录下 TempFile
            log_dir = Path("TempFile")
            log_dir.mkdir(parents=True, exist_ok=True)
            date_str = time.strftime("%Y%m%d", time.localtime(time.time()))
            log_path = log_dir / f"Log_{date_str}.txt"
            with log_path.open("a", encoding="utf-8") as f:
                f.write((text or "") + "\n")
        except Exception:
            return


