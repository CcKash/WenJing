# WenJing（问荆）— 加密配置文件（autoTrade.json）交互式编辑入口
# Copyright (C) 2026 CcKash
#
# 本文件为 WenJing（问荆）的一部分，可在遵守 GNU 通用公共许可证第三版（GPL-3.0-only）
# 的条件下再发布或修改；完整条款见仓库根目录 LICENSE（英文）。中文参考译本见
# LICENSE.zh-CN.md 与 LICENSE.zh-CN.html。
#
# SPDX-License-Identifier: GPL-3.0-only

# CodeFile 目录下运行: python Setting.py。支持中文/English；环境变量 WENJING_LANG=zh|en。
# 主菜单项 3「全量逐项填写」按 trade→msg→data→strategy→start 自上而下询问；0 为退出，6 为保存并退出。

import copy
import getpass
import json
import os
import sys
from pathlib import Path

import ConfigModel


# ---------- 默认配置骨架（与 Start.py 各模块读取的键保持一致） ----------
def _defaultConfig():
    '''
    _defaultConfig 主要用于生成解密后的默认配置字典骨架

    :return: 默认配置 dict
    '''
    return {
        "trade": {
            "filePath": "",
            "userName": "",
            "password": "",
            "businessDepartment": "",
        },
        "msg": {
            "msgEngine": "",
            "sendMsg": True,
            "writeLog": True,
            "appId": "",
            "appSecret": "",
            "defaultChatId": "",
            "allowSend": [],
            "blockedChatIds": [],
            "blockedUserIds": [],
            "commandPrefix": "",
        },
        "data": {
            "tdxIp": "",
            "tdxPort": 7709,
        },
        "strategy": {
            "loopSleep_S": [0, 5],
            "orderCheck_M": 0,
        },
        "start": {
            "saveTemp_D": 3,
            "monitorPeriod_M": 5,
        },
    }


# ---------- 字段元数据（类型, 中文说明, 英文说明） ----------
FIELD_META = {
    "trade": {
        "filePath": ("str", "国泰海通客户端主程序路径", "Path to GTHT trading client executable"),
        "userName": ("str", "交易账号", "Trading account username"),
        "password": ("secret", "交易密码", "Trading password (stored encrypted)"),
        "businessDepartment": ("str", "营业部/业务分支", "Business department if required"),
    },
    "msg": {
        "msgEngine": ("str", "消息引擎类型标识（例如 Lark）", "Message engine type id (e.g. Lark)"),
        "sendMsg": ("bool", "是否向飞书发送消息", "Send messages to Feishu/Lark"),
        "writeLog": ("bool", "是否写本地日志", "Write local logs"),
        "appId": ("str", "飞书 App ID", "Feishu App ID"),
        "appSecret": ("secret", "飞书 App Secret", "Feishu App Secret (encrypted)"),
        "defaultChatId": ("str", "默认会话 chat_id", "Default chat_id"),
        "allowSend": ("list_str", "允许推送的消息类型列表（如 error,tip,important）", "Allowed msg types to push"),
        "blockedChatIds": ("list_str", "指令机器人屏蔽的 chat_id 列表", "Blocked chat_ids for command bot"),
        "blockedUserIds": ("list_str", "指令机器人屏蔽的用户 ID 列表", "Blocked user ids for command bot"),
        "commandPrefix": ("str", "飞书指令前缀", "Feishu command prefix"),
    },
    "data": {
        "tdxIp": ("str", "通达信行情服务器 IP（可空则运行时自动优选）", "Tdx quote server IP (empty = auto)"),
        "tdxPort": ("int", "通达信行情端口", "Tdx quote port"),
    },
    "strategy": {
        "loopSleep_S": ("loop_pair", "扫描间隔随机休眠区间 [最小秒, 最大秒]", "Random sleep range [min_s, max_s] between scans"),
        "orderCheck_M": ("float", "下单后订单复核延迟（分钟），≤0 表示不复核", "Minutes to wait before order check; ≤0 disables"),
    },
    "start": {
        "saveTemp_D": ("int", "TempFile 保留天数（≤0 不清理）", "Keep TempFile for N days (≤0 = no cleanup)"),
        "monitorPeriod_M": ("int", "分钟监控任务周期间隔（分钟）", "Minute-monitor loop interval (minutes)"),
    },
}

SECRET_KEYS = {("trade", "password"), ("msg", "appSecret")}

SECTION_ORDER = ["trade", "msg", "data", "strategy", "start"]

SECTION_TITLE = {
    "zh": {
        "trade": "trade · 交易客户端",
        "msg": "msg · 消息与飞书",
        "data": "data · 通达信行情",
        "strategy": "strategy · 策略参数",
        "start": "start · 运行与监控",
    },
    "en": {
        "trade": "trade · Trading client",
        "msg": "msg · Messaging / Feishu",
        "data": "data · TDX quotes",
        "strategy": "strategy · Strategy",
        "start": "start · Runtime / monitoring",
    },
}

# 界面文案规范：
# - 中文：使用「」标示动作或菜单名；陈述句末尾用「。」；提示语统一为「请输入…：」「请选择…：」；与 Start.py 一致使用「解密密码」。
# - 英文：菜单项首词大写、短语式；提示语统一用祈使句 + 冒号空格。
UI = {
    "zh": {
        "title": "WenJing（问荆）· 配置编辑",
        "pick_lang": (
            "──────── 界面语言 / Language ────────\n"
            "  1  简体中文\n"
            "  2  English\n"
            "请选择 [1/2]（默认 1）："
        ),
        "cfg_path": "配置文件路径：",
        "pass_decrypt": "请输入解密密码（autoTrade.json）：",
        "pass_encrypt": "请输入保存加密时使用的密码：",
        "pass_confirm": "请再次输入密码以确认：",
        "pass_mismatch": "两次输入的密码不一致。",
        "password_empty": "密码不能为空。",
        "load_fail": "操作失败：",
        "missing_file": "未找到配置文件，已载入默认模板（尚未写入磁盘，需选择「保存并退出」后才会生成文件）。",
        "create_pass": "请为新配置文件设置加密密码（保存时使用）：",
        "menu_main": (
            "\n──────── 主菜单 ────────\n"
            "  1  查看配置\n"
            "  2  按分组编辑\n"
            "  3  全量逐项填写\n"
            "  4  切换界面语言\n"
            "  5  保存时使用新密码重新加密\n"
            "  6  保存并退出\n"
            "  0  退出\n"
            "请选择 [0～6]："
        ),
        "dirty_hint": "【提示】当前有未保存的修改。",
        "menu_section": (
            "\n──────── 选择分组 ────────\n"
            "  1  trade · 交易客户端\n"
            "  2  msg · 消息与飞书\n"
            "  3  data · 通达信行情\n"
            "  4  strategy · 策略参数\n"
            "  5  start · 运行与监控\n"
            "  0  返回主菜单\n"
            "请选择 [0～5]："
        ),
        "menu_key": "\n──────── 字段列表（输入序号编辑，0 返回）────────\n",
        "pick_field": "请输入字段序号：",
        "current": "当前值",
        "new_val": "新值（直接回车表示不修改）",
        "new_val_required": "请输入新值：",
        "bool_hint": "输入 y / yes / 1 / 是 表示「是」，n / no / 0 / 否 表示「否」。",
        "loop_hint": "请输入两个数字，英文逗号分隔，例如：0,5",
        "list_hint": "可使用 JSON 数组，例如 [\"error\",\"tip\"]；或使用英文逗号分隔：error,tip",
        "saved": "配置已保存。",
        "bye": "再见。",
        "abort": "已放弃未保存的修改。",
        "invalid": "输入无效，请重新输入。",
        "switch_lang": "界面语言已切换。",
        "change_pass_menu": "已启用：下次保存时将提示输入新密码并重新加密配置文件。",
        "mask": "***",
        "export_json": "（以上为完整 JSON，含敏感信息。）",
        "warn_plain": "警告：即将输出明文敏感信息，请勿截图或外传。是否继续？[y/N]：",
        "wizard_intro": (
            "\n──────── 全量逐项填写 ────────\n"
            "将依次填写以下分组：trade → msg → data → strategy → start。\n"
            "每项直接回车表示保留当前值；密码类字段需连续输入两次且一致。\n"
        ),
        "wizard_start": "是否开始逐项填写？[Y/n]：",
        "wizard_cancelled": "已取消全量逐项填写。",
        "wizard_progress": "[{cur}/{total}]",
        "wizard_section": "\n──────── {title} ────────\n",
        "wizard_done": "\n逐项填写已结束。请在主菜单选择「保存并退出」，将配置写入磁盘。\n",
        "confirm_exit_discard": "确认放弃未保存的修改？[y/N]：",
        "confirm_exit_no_file": "尚未生成配置文件，确认退出？[y/N]：",
    },
    "en": {
        "title": "WenJing · Configuration editor",
        "pick_lang": (
            "──────── Language / 界面语言 ────────\n"
            "  1  Chinese (简体中文)\n"
            "  2  English\n"
            "Choose [1/2] (default: 1): "
        ),
        "cfg_path": "Configuration file path: ",
        "pass_decrypt": "Enter decryption password (autoTrade.json): ",
        "pass_encrypt": "Enter password for encrypting on save: ",
        "pass_confirm": "Confirm password: ",
        "pass_mismatch": "Passwords do not match.",
        "password_empty": "Password cannot be empty.",
        "load_fail": "Error: ",
        "missing_file": "Configuration file not found. A default template is loaded (nothing is written to disk until you choose Save and exit).",
        "create_pass": "Set an encryption password for the new configuration file: ",
        "menu_main": (
            "\n──────── Main menu ────────\n"
            "  1  View configuration\n"
            "  2  Edit by section\n"
            "  3  Full walkthrough\n"
            "  4  Switch UI language\n"
            "  5  Re-encrypt with a new password on save\n"
            "  6  Save and exit\n"
            "  0  Exit\n"
            "Choose [0–6]: "
        ),
        "dirty_hint": "[Notice] You have unsaved changes.",
        "menu_section": (
            "\n──────── Section ────────\n"
            "  1  trade · Trading client\n"
            "  2  msg · Messaging / Feishu\n"
            "  3  data · TDX quotes\n"
            "  4  strategy · Strategy\n"
            "  5  start · Runtime / monitoring\n"
            "  0  Back to main menu\n"
            "Choose [0–5]: "
        ),
        "menu_key": "\n──────── Fields (enter index to edit, 0 = back) ────────\n",
        "pick_field": "Field index: ",
        "current": "Current value",
        "new_val": "New value (Enter = keep current)",
        "new_val_required": "New value: ",
        "bool_hint": "Type y / yes / 1 for true, or n / no / 0 for false.",
        "loop_hint": "Enter two numbers separated by a comma, e.g. 0,5",
        "list_hint": "Use a JSON array like [\"error\",\"tip\"], or comma-separated values: error,tip",
        "saved": "Configuration saved.",
        "bye": "Goodbye.",
        "abort": "Unsaved changes discarded.",
        "invalid": "Invalid input. Please try again.",
        "switch_lang": "UI language switched.",
        "change_pass_menu": "Enabled: the next save will prompt for a new password and re-encrypt the file.",
        "mask": "***",
        "export_json": "(Full JSON above; contains secrets.)",
        "warn_plain": "Warning: plaintext secrets will be printed. Do not share screenshots. Continue? [y/N]: ",
        "wizard_intro": (
            "\n──────── Full walkthrough ────────\n"
            "Sections in order: trade → msg → data → strategy → start.\n"
            "Press Enter on a field to keep its current value; secret fields require two matching entries.\n"
        ),
        "wizard_start": "Start the walkthrough? [Y/n]: ",
        "wizard_cancelled": "Walkthrough cancelled.",
        "wizard_progress": "[{cur}/{total}]",
        "wizard_section": "\n──────── {title} ────────\n",
        "wizard_done": "\nWalkthrough finished. Choose Save and exit from the main menu to write the file.\n",
        "confirm_exit_discard": "Discard unsaved changes? [y/N]: ",
        "confirm_exit_no_file": "No file has been written yet. Exit anyway? [y/N]: ",
    },
}


# ============ 模块级辅助函数 ============
def _promptLang():
    '''
    _promptLang 主要用于解析界面语言（环境变量优先，其次交互选择）

    :return: "zh" 或 "en"
    '''
    env = (os.environ.get("WENJING_LANG") or "").strip().lower()
    if env in ("zh", "cn", "chinese"):
        return "zh"
    if env in ("en", "english"):
        return "en"
    try:
        raw = input(UI["zh"]["pick_lang"]).strip()
    except EOFError:
        return "zh"
    if raw == "2":
        return "en"
    return "zh"


def _sectionKeysOrdered(section, data):
    '''
    _sectionKeysOrdered 主要用于返回某分组下字段遍历顺序（元数据顺序 + 其余键字母序）

    :param section: 分组名
    :param data: 完整配置字典
    :return: 键名列表
    '''
    metaKeys = list(FIELD_META.get(section, {}).keys())
    seen = set(metaKeys)
    extra = sorted(k for k in data.get(section, {}) if k not in seen)
    return metaKeys + extra


# ============ 配置交互类 ============
class setting_BASE():
    '''
    setting_BASE 主要用于绑定配置路径、解密后字典与交互编辑流程（命名对齐 Start.py 中 configSetting）
    '''

    def __init__(self, cfgPath, lang):
        '''
        __init__ 主要用于绑定配置文件路径与界面语言

        :param cfgPath: autoTrade.json 路径（Path 或可转 Path 的对象）
        :param lang: "zh" 或 "en"
        '''
        self.cfgPath = Path(cfgPath)
        self.lang = lang
        self.configEngine = ConfigModel.config_BASE(self.cfgPath)
        self.configSetting = {}
        self.passwordForSave = None
        self.forceNewPasswordOnSave = False
        self.newFilePending = False
        self.dirty = False

    # ============ 辅助函数 ============
    def _uiText(self, key):
        '''
        _uiText 主要用于按当前语言取界面文案

        :param key: UI 字典键名
        '''
        return UI.get(self.lang, UI["zh"]).get(key, key)

    def _deepMerge(self, base, overlay):
        '''
        _deepMerge 主要用于将 overlay 递归合并进 base（就地修改 base）

        :param base: 基底 dict
        :param overlay: 覆盖 dict
        '''
        for k, v in overlay.items():
            if k in base and isinstance(base[k], dict) and isinstance(v, dict):
                self._deepMerge(base[k], v)
            else:
                base[k] = v

    def _ensureStructure(self):
        '''
        _ensureStructure 主要用于将已加载配置合并进默认骨架，补全新增键
        '''
        base = _defaultConfig()
        self._deepMerge(base, self.configSetting)
        self.configSetting = base

    def _maskConfig(self):
        '''
        _maskConfig 主要用于生成敏感字段掩码后的配置副本（用于展示）

        :return: 深拷贝后的 dict
        '''
        out = copy.deepcopy(self.configSetting)
        if "trade" in out and isinstance(out["trade"], dict):
            if out["trade"].get("password"):
                out["trade"]["password"] = "***"
        if "msg" in out and isinstance(out["msg"], dict):
            if out["msg"].get("appSecret"):
                out["msg"]["appSecret"] = "***"
        return out

    def _parseBool(self, raw):
        '''
        _parseBool 主要用于解析布尔输入；空串表示未输入

        :param raw: 用户输入字符串
        :return: True / False / None（未识别或空）
        '''
        s = raw.strip().lower()
        if s == "":
            return None
        if self.lang == "zh":
            if s in ("y", "yes", "1", "true", "是", "t"):
                return True
            if s in ("n", "no", "0", "false", "否", "f"):
                return False
        else:
            if s in ("y", "yes", "1", "true", "t"):
                return True
            if s in ("n", "no", "0", "false", "f"):
                return False
        return None

    def _parseListStr(self, raw):
        '''
        _parseListStr 主要用于解析字符串列表（JSON 数组或逗号分隔）

        :param raw: 用户输入
        '''
        raw = raw.strip()
        if not raw:
            return []
        if raw.startswith("["):
            v = json.loads(raw)
            if not isinstance(v, list):
                raise ValueError("not a list")
            return [str(x).strip() for x in v]
        return [x.strip() for x in raw.split(",") if x.strip()]

    def _parseLoopPair(self, raw):
        '''
        _parseLoopPair 主要用于解析 loopSleep_S 的两个浮点数

        :param raw: 用户输入，如 0,5
        '''
        raw = raw.strip()
        parts = [p.strip() for p in raw.replace("，", ",").split(",")]
        if len(parts) != 2:
            raise ValueError("need two numbers")
        return [float(parts[0]), float(parts[1])]

    def _editValue(self, section, key, current, meta):
        '''
        _editValue 主要用于单字段交互编辑并返回新值（可与原值相同）

        :param section: 分组名
        :param key: 字段名
        :param current: 当前值
        :param meta: FIELD_META 元组或 None
        '''
        typ = meta[0] if meta else "str"

        if typ == "secret":
            print(self._uiText("current") + ": " + (self._uiText("mask") if current else "(empty)"))
            p1 = getpass.getpass(self._uiText("new_val_required"))
            if not p1:
                return current
            p2 = getpass.getpass(self._uiText("pass_confirm"))
            if p1 != p2:
                print(self._uiText("pass_mismatch"))
                return current
            return p1

        if typ == "bool":
            print(self._uiText("current") + ": " + str(current))
            print(self._uiText("bool_hint"))
            raw = input(self._uiText("new_val") + ": ").strip()
            if raw == "":
                return current
            b = self._parseBool(raw)
            if b is None:
                raise ValueError(self._uiText("invalid"))
            return b

        if typ == "int":
            print(self._uiText("current") + ": " + str(current))
            raw = input(self._uiText("new_val") + ": ").strip()
            if raw == "":
                return current
            return int(raw)

        if typ == "float":
            print(self._uiText("current") + ": " + str(current))
            raw = input(self._uiText("new_val") + ": ").strip()
            if raw == "":
                return current
            return float(raw)

        if typ == "loop_pair":
            print(self._uiText("current") + ": " + json.dumps(current, ensure_ascii=False))
            print(self._uiText("loop_hint"))
            raw = input().strip()
            if raw == "":
                return current
            return self._parseLoopPair(raw)

        if typ == "list_str":
            print(self._uiText("current") + ": " + json.dumps(current, ensure_ascii=False))
            print(self._uiText("list_hint"))
            raw = input(self._uiText("new_val") + ": ").strip()
            if raw == "":
                return current
            return self._parseListStr(raw)

        print(self._uiText("current") + ": " + str(current))
        raw = input(self._uiText("new_val") + ": ").strip()
        if raw == "":
            return current
        return raw

    # ============ 主要函数 ============
    def loadOrCreate(self):
        '''
        loadOrCreate 主要用于首次启动时根据文件是否存在加载密文或创建默认骨架（仅内存，不落盘直至保存）

        :return: 成功 True；失败 False
        '''
        if not self.cfgPath.is_file():
            print(self._uiText("missing_file"))
            try:
                pw = self._readPasswordTwice(self._uiText("create_pass"))
            except ValueError as e:
                print(str(e))
                return False
            self.configSetting = _defaultConfig()
            self.passwordForSave = pw
            self.newFilePending = True
            return True
        try:
            pw = getpass.getpass(self._uiText("pass_decrypt"))
            self.configSetting = self.configEngine.load(password=pw)
            self.passwordForSave = pw
        except Exception as e:
            print(self._uiText("load_fail") + str(e))
            return False
        return True

    def _readPasswordTwice(self, prompt=None):
        '''
        _readPasswordTwice 主要用于两次输入口令并校验一致

        :param prompt: 第一次提示语，默认解密提示
        '''
        p1 = getpass.getpass(prompt or self._uiText("pass_decrypt"))
        p2 = getpass.getpass(self._uiText("pass_confirm"))
        if p1 != p2:
            raise ValueError(self._uiText("pass_mismatch"))
        if not p1:
            raise ValueError(self._uiText("password_empty"))
        return p1

    def editSection(self, section):
        '''
        editSection 主要用于交互编辑单个分组下的字段

        :param section: trade/msg/data/strategy/start
        :return: 是否修改过配置
        '''
        metaMap = FIELD_META.get(section, {})
        keys = list(self.configSetting.get(section, {}).keys())
        if not keys:
            self.configSetting[section] = _defaultConfig()[section]
            keys = list(self.configSetting[section].keys())

        changed = False
        while True:
            lines = [self._uiText("menu_key")]
            for i, k in enumerate(keys, 1):
                m = metaMap.get(k)
                if m:
                    label = m[1] if self.lang == "zh" else m[2]
                else:
                    label = k
                val = self.configSetting[section].get(k)
                if (section, k) in SECRET_KEYS and val:
                    disp = self._uiText("mask")
                else:
                    disp = json.dumps(val, ensure_ascii=False) if isinstance(val, (list, dict)) else str(val)
                lines.append(f"  {i}  {k} · {label}\n      [{disp}]")
            print("\n".join(lines))
            raw = input(self._uiText("pick_field")).strip()
            if raw == "0":
                break
            try:
                idx = int(raw)
            except ValueError:
                print(self._uiText("invalid"))
                continue
            if idx < 1 or idx > len(keys):
                print(self._uiText("invalid"))
                continue
            fieldKey = keys[idx - 1]
            meta = metaMap.get(fieldKey)
            try:
                newV = self._editValue(section, fieldKey, self.configSetting[section].get(fieldKey), meta)
                if newV != self.configSetting[section].get(fieldKey):
                    self.configSetting[section][fieldKey] = newV
                    changed = True
            except Exception as e:
                print(self._uiText("load_fail") + str(e))
        return changed

    def fullWalkthrough(self):
        '''
        fullWalkthrough 主要用于按 SECTION_ORDER 自上而下逐项覆写配置

        :return: 是否发生过修改
        '''
        print(self._uiText("wizard_intro"))
        try:
            raw = input(self._uiText("wizard_start")).strip().lower()
        except EOFError:
            raw = ""
        if raw in ("n", "no", "否"):
            print(self._uiText("wizard_cancelled"))
            return False

        total = sum(len(_sectionKeysOrdered(s, self.configSetting)) for s in SECTION_ORDER)
        cur = 0
        changed = False
        titles = SECTION_TITLE.get(self.lang, SECTION_TITLE["zh"])

        for sec in SECTION_ORDER:
            if sec not in self.configSetting or not isinstance(self.configSetting.get(sec), dict):
                self.configSetting[sec] = _defaultConfig().get(sec, {})
            title = titles.get(sec, sec)
            print(self._uiText("wizard_section").format(title=title))

            for fieldKey in _sectionKeysOrdered(sec, self.configSetting):
                cur += 1
                metaMap = FIELD_META.get(sec, {})
                meta = metaMap.get(fieldKey)
                if meta:
                    label = meta[1] if self.lang == "zh" else meta[2]
                else:
                    label = fieldKey

                prog = self._uiText("wizard_progress").format(cur=cur, total=total)
                print(f"\n{prog}  {sec}.{fieldKey} · {label}")

                try:
                    newV = self._editValue(sec, fieldKey, self.configSetting[sec].get(fieldKey), meta)
                    if newV != self.configSetting[sec].get(fieldKey):
                        self.configSetting[sec][fieldKey] = newV
                        changed = True
                except Exception as e:
                    print(self._uiText("load_fail") + str(e))

        print(self._uiText("wizard_done"))
        return changed

    def runInteractive(self):
        '''
        runInteractive 主要用于主菜单循环直至保存退出或放弃退出

        :return: 进程退出码 0/1
        '''
        self._ensureStructure()
        if self.newFilePending:
            self.dirty = True

        while True:
            hint = self._uiText("dirty_hint") if self.dirty else ""
            print(hint)
            choice = input(self._uiText("menu_main")).strip()

            if choice == "1":
                masked = self._maskConfig()
                print(json.dumps(masked, indent=2, ensure_ascii=False))
                if input(self._uiText("warn_plain")).strip().lower() in ("y", "yes", "是"):
                    print(json.dumps(self.configSetting, indent=2, ensure_ascii=False))
                    print(self._uiText("export_json"))

            elif choice == "2":
                sc = input(self._uiText("menu_section")).strip()
                smap = {"1": "trade", "2": "msg", "3": "data", "4": "strategy", "5": "start"}
                sec = smap.get(sc)
                if not sec:
                    print(self._uiText("invalid"))
                    continue
                if self.editSection(sec):
                    self.dirty = True

            elif choice == "3":
                if self.fullWalkthrough():
                    self.dirty = True

            elif choice == "4":
                self.lang = "en" if self.lang == "zh" else "zh"
                print(self._uiText("switch_lang"))

            elif choice == "5":
                self.forceNewPasswordOnSave = True
                print(self._uiText("change_pass_menu"))

            elif choice == "6":
                pw = self.passwordForSave
                if self.forceNewPasswordOnSave:
                    try:
                        pw = self._readPasswordTwice(self._uiText("pass_encrypt"))
                    except ValueError as e:
                        print(str(e))
                        continue
                    self.forceNewPasswordOnSave = False
                try:
                    self.configEngine.saveEncrypted(self.configSetting, pw)
                    self.passwordForSave = pw
                    self.dirty = False
                    print(self._uiText("saved"))
                    print(self._uiText("bye"))
                    return 0
                except Exception as e:
                    print(self._uiText("load_fail") + str(e))

            elif choice == "0":
                if self.dirty:
                    if self.newFilePending:
                        msg = self._uiText("confirm_exit_no_file")
                    else:
                        msg = self._uiText("confirm_exit_discard")
                    c = input(msg).strip().lower()
                    if c not in ("y", "yes", "是"):
                        continue
                    print(self._uiText("abort"))
                else:
                    print(self._uiText("bye"))
                return 0

            else:
                print(self._uiText("invalid"))


def main():
    '''
    main 主要用于解析参数、创建 setting_BASE 并进入交互循环

    :return: 退出码
    '''
    argv = sys.argv[1:]
    lang = _promptLang()
    print(UI.get(lang, UI["zh"])["title"])

    baseDir = Path(__file__).resolve().parent
    cfgPath = baseDir / "autoTrade.json"
    if argv:
        cfgPath = Path(argv[0]).expanduser()

    print(UI.get(lang, UI["zh"])["cfg_path"] + str(cfgPath))

    app = setting_BASE(cfgPath, lang)
    if not app.loadOrCreate():
        return 1
    return app.runInteractive()


if __name__ == "__main__":
    raise SystemExit(main())
