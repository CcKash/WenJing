# WenJing（问荆）— 程序入口、定时调度与买卖监控任务
# Copyright (C) 2026 CcKash
#
# 本文件为 WenJing（问荆）的一部分，可在遵守 GNU 通用公共许可证第三版（GPL-3.0-only）
# 的条件下再发布或修改；完整条款见仓库根目录 LICENSE（英文）。中文参考译本见
# LICENSE.zh-CN.md 与 LICENSE.zh-CN.html。
#
# SPDX-License-Identifier: GPL-3.0-only

import getpass
from pathlib import Path
import TradeModel
import MsgBot
import MsgModel
import DataModel
import ConfigModel
import Strategy
from Strategy import operationCsvLock
import schedule
import threading
import time
import datetime
import os
import pandas as pd

# ============ 功能函数 ============
# 清理TempFile目录函数（保留最近 N 天文件，默认 3 天，传入非正数则不执行清理）
def _cleanTempFiles(saveTemp_D: int = 3):
    """
    _cleanTempFiles 用于清理 TempFile 目录，仅保留最近 N 天文件
    :param saveTemp_D: 保留天数，默认 3 天，传入非正数则不执行清理
    """
    try:
        # 尝试清理
        # 尝试将saveTemp_D转换为整数 若失败则使用默认值3
        try:
            saveTemp_D = int(saveTemp_D)
        except Exception:
            saveTemp_D = 3

        # 若saveTemp_D小于等于0 则不执行清理
        if saveTemp_D <= 0:
            return
        
        # 获取TempFile目录路径
        temp_dir = Path("TempFile")
        if not temp_dir.exists():
            # 目录不存在则无需清理
            return

        # 计算过期时间戳
        cutoff_ts = time.time() - saveTemp_D * 24 * 60 * 60

        # 遍历目录文件，删除过期文件
        removed = 0
        kept = 0
        # 只处理文件 忽略子目录等非文件项
        for p in temp_dir.iterdir():
            # 非文件则跳过
            if not p.is_file():
                continue
            # 尝试获取文件修改时间并比较 若获取失败则跳过该文件
            try:
                if p.stat().st_mtime < cutoff_ts:
                    p.unlink()
                    removed += 1
                else:
                    kept += 1
            except Exception:
                # 单个文件失败不影响整体清理
                continue
        
        # 输出清理结果
        print(msgEngine.formatMsg("tip", "TempFile cleanup done", [f"removed={removed}, kept={kept}, saveTemp_D={saveTemp_D}", "_cleanTempFiles"]))
    except Exception as e:
        # 临时文件夹清理失败 (ErrorCode 33)
        print(msgEngine.formatMsg("error", "TempFile cleanup failed - ErrorCode 33", e))
# 初始化函数
def initialize():
    '''
    initialize 主要用于初始化全局变量与引擎对象
    '''
    # 声明全局变量
    global configSetting, configEngine, dataEngine, msgEngine, tradeEngine, strategyEngine, startConfigSetting
    # 创建必须目录
    os.makedirs(r"SaveFile", exist_ok=True)
    os.makedirs(r"TempFile", exist_ok=True)
    base_dir = Path(__file__).resolve().parent
    configEngine = ConfigModel.config_BASE(base_dir / "autoTrade.json")
    while True:
        pw = getpass.getpass("Enter autoTrade.json decryption password: ")
        pw = (pw or "").strip("\r\n\t ")
        if not pw:
            print("Password was empty; try again.")
            continue
        try:
            configSetting = configEngine.load(password=pw)
            break
        except ValueError as e:
            msg = str(e)
            if "Decryption failed" in msg:
                print(msg)
                continue
            raise
    # 提取各模块配置
    tradeConfigSetting = configSetting.get("trade", {})
    msgConfigSetting = configSetting.get("msg", {})
    dataConfigSetting = configSetting.get("data", {})
    strategyConfigSetting = configSetting.get("strategy", {})
    startConfigSetting = configSetting.get("start", {})
    # 初始化信息引擎对象
    msgEngine = MsgModel.msg_BASE(
        msgEngineType=msgConfigSetting.get("msgEngine"),
        sendMsg=bool(msgConfigSetting.get("sendMsg", True)),
        writeLog=bool(msgConfigSetting.get("writeLog", True)),
        appId=msgConfigSetting.get("appId", ""),
        appSecret=msgConfigSetting.get("appSecret", ""),
        defaultChatId=msgConfigSetting.get("defaultChatId", ""),
        allowSend=msgConfigSetting.get("allowSend", []),
    )
    # 初始化交易引擎对象
    tradeEngine = TradeModel.trade_GTHT(
        filePath=tradeConfigSetting.get("filePath", ""),
        userName=tradeConfigSetting.get("userName", ""),
        passWord=tradeConfigSetting.get("password", ""),
        businessDepartment=tradeConfigSetting.get("businessDepartment", ""),
        msgEngine=msgEngine,
    )
    # 初始化数据引擎对象
    dataEngine = DataModel.data_BASE(tdxIp = dataConfigSetting.get("tdxIp", ""),
                                     tdxPort = dataConfigSetting.get("tdxPort", 7709),
                                     msgEngine = msgEngine,
                                     configEngine = configEngine)
    # 初始化策略引擎对象
    strategyEngine = Strategy.strategy_BASE(loopSleep_S = strategyConfigSetting.get("loopSleep_S", [0,5]) 
                                            ,orderCheck_M = strategyConfigSetting.get("orderCheck_M", 0)
                                            ,dataEngine = dataEngine
                                            ,msgEngine = msgEngine
                                            ,tradeEngine=tradeEngine)
    # 清理TempFile
    _cleanTempFiles(startConfigSetting.get("saveTemp_D", 3))
    
# ============ 任务函数 ============
# 日线买入扫描任务（扫描A股全量） 
def taskScanDayBuy():
    '''
     taskScanDayBuy 主要用于扫描日线买入股票
    '''
    # 交易日00：05启动
    try:
        # 提示启动任务
        print(msgEngine.formatMsg("tip", "taskScanDayBuy started", ['start', "taskScanDayBuy"]))
        # 获取今天日期和交易日历
        today = datetime.datetime.today().date()
        calendarTradeDate = dataEngine.getCalendarTradeDate()
        # 判断今天是否是交易日
        if today in calendarTradeDate['trade_date'].values:
            # 交易日执行扫描日线买入股票
            df_Buy,df_Pass,df_Error = strategyEngine.scan_allDayBuyStock()
            # 提示执行完成
            print(msgEngine.formatMsg("important", "Day Scan Operation Completed", [str(df_Buy), "taskScanDayBuy"]))
        else:
            # 提示非交易日
            print(msgEngine.formatMsg("tip", "Today is not a trading day, skipping task.", [str(today), "taskScanDayBuy"]))
            return None
    except Exception as e:
        # 扫描日线买入股票期间发生错误 (ErrorCode 29)
        print(msgEngine.formatMsg("error", "An error occurred during taskScanDayBuy execution - ErrorCode 29", e))
        return None
# 分钟线买入监控任务（扫描日监控股票）
def taskBuy():
    '''
     taskBuy 主要用于分钟线买入监控任务
    '''
    # 交易日09：30启动
    try:
        # 提示启动任务
        print(msgEngine.formatMsg("tip", "taskBuy started", ['start', "taskBuy"]))
        # 获取今天日期和交易日历
        today = datetime.datetime.today().date()
        calendarTradeDate = dataEngine.getCalendarTradeDate()
        # 判断今天是否是交易日
        if today in calendarTradeDate['trade_date'].values:
            # 交易日则执行
            while True:
                # 读取资金信息
                # 资金文件中可能出现 '--' 等占位符 进行容错转换
                df_Money = pd.read_csv(
                    'SaveFile\\PersonalInfo_Money.csv',
                    converters={'Value': lambda x: 0.0 if str(x).strip() in ('', '--') else float(str(x).replace(',', ''))},
                    on_bad_lines='skip'
                )
                # 获取可用资金 若无法获取则默认为0
                availableMoney = df_Money[df_Money['Name'] == '可用资金:']['Value'].iat[-1]
                
                # 时间超过15：00则停止监控
                if datetime.datetime.now().time() > datetime.time(15, 0):
                    print(msgEngine.formatMsg("tip", "Current time is past 15:00", [str(datetime.datetime.now().time()), "taskBuy"]))
                    break

                # 资金小于300或者处于非交易时间(11:30-13:00)则跳过 (availableMoney < 500) or 
                if (datetime.datetime.now().time() > datetime.time(11, 30) and datetime.datetime.now().time() < datetime.time(13, 0)):
                    # 提示资金不足或非交易时间
                    print(msgEngine.formatMsg("tip", "Available money is less than 300 or current time is during non-trading hours", [str(availableMoney), "taskBuy"]))
                    # 每N分钟执行一次
                    time.sleep(int(startConfigSetting.get("monitorPeriod_M", 5)) * 60)
                    # 跳过
                    continue

                # 执行买入任务
                df_Buy,df_Pass,df_Error = strategyEngine.taskMinBuy()

                # 记录操作记录
                if df_Buy.empty:
                    # 买入操作为空则无需记录operation
                    print(msgEngine.formatMsg("bar", "No stocks available for Buy", ['success','taskBuy'],notSend=True))
                    # 每N分钟执行一次
                    time.sleep(int(startConfigSetting.get("monitorPeriod_M", 5)) * 60)
                    # 继续
                    continue
                else:
                    # 存在买入操作则记录
                    # 拼接dataframe
                    df_Operation = df_Buy[['date', 'code', 'name', 'marketName', 'marketNum', 'close', 'amount', 'operation']]
                    df_Operation.rename(columns={'close': 'price'}, inplace=True)
                    # 合并写入（避免 taskSell 覆盖掉其他股票的买入记录）
                    df_Operation['date'] = df_Operation['date'].astype(str)
                    # 启动文件锁 避免多线程冲突
                    with operationCsvLock:
                        # 尝试写入
                        try:
                            # 读取旧文件
                            df_old = pd.read_csv('SaveFile\\Operation.csv', converters={'code': str}, on_bad_lines='skip')
                            # 将旧文件日期列转换为字符串类型
                            if not df_old.empty:
                                df_old['date'] = df_old['date'].astype(str)
                        except FileNotFoundError:
                            # 文件不存在则创建空DataFrame
                            df_old = pd.DataFrame(columns=df_Operation.columns)

                        # 合并新旧数据
                        df_merge = pd.concat([df_old, df_Operation], ignore_index=True)
                        # 保留最新写入（避免同一天同一只股票同一操作类型无限膨胀）
                        df_merge = df_merge.drop_duplicates(subset=['date', 'code', 'operation'], keep='last')
                        # 采用临时文件替换方案（避免写入过程中其他线程读取到半成品文件导致错误）
                        tmpPath = r'SaveFile\\Operation.csv.tmp'
                        finalPath = r'SaveFile\\Operation.csv'
                        df_merge.to_csv(tmpPath, index=False, encoding='utf-8-sig')
                        os.replace(tmpPath, finalPath)
                # 提示执行完成
                print(msgEngine.formatMsg("bar", "Minute buy monitoring completed", ['success','taskBuy'],notSend=True))
                # 每N分钟执行一次
                time.sleep(int(startConfigSetting.get("monitorPeriod_M", 5)) * 60)
        else:
            # 提示非交易日
            print(msgEngine.formatMsg("tip", "Today is not a trading day", [str(today), "taskBuy"]))
            return None
    except Exception as e:
        # 扫描分钟线买入股票期间发生错误 (ErrorCode 27)
        print(msgEngine.formatMsg("error", "An error occurred during taskBuy execution - ErrorCode 27", e))
        return None
# 分钟线卖出监控任务（扫描持仓股票）
def taskSell():
    '''
    taskSell 主要用于分钟线卖出监控任务
    '''
    # 交易日09：30启动
    try:
        # 提示启动任务
        print(msgEngine.formatMsg("tip", "taskSell started", ['start', "taskSell"]))
        # 获取今天日期和交易日历
        today = datetime.datetime.today().date()
        calendarTradeDate = dataEngine.getCalendarTradeDate()
        # 判断今天是否是交易日
        if today in calendarTradeDate['trade_date'].values:
            # 交易日则执行
            # 循环监控
            while True:
                #  时间超过15：00
                if datetime.datetime.now().time() > datetime.time(15, 0):
                    print(msgEngine.formatMsg("tip", "Current time is past 15:00", [str(datetime.datetime.now().time()), "taskSell"]))
                    break
                
                # 处于非交易时间(11:30-13:00)则跳过
                if (datetime.datetime.now().time() > datetime.time(11, 30) and datetime.datetime.now().time() < datetime.time(13, 0)):
                    print(msgEngine.formatMsg("tip", "Current time is during non-trading hours", [str(datetime.datetime.now().time()), "taskSell"]))
                    time.sleep(int(startConfigSetting.get("monitorPeriod_M", 5)) * 60)
                    continue

                # 执行卖出任务
                df_Sell,df_Pass,df_Error = strategyEngine.taskMinSell()
                
                # 记录操作记录
                if df_Sell.empty:
                    # 卖出操作为空则无需记录operation
                    print(msgEngine.formatMsg("bar", "No stocks available for sell", ['success','taskSell'],notSend=True))
                    # 每N分钟执行一次
                    time.sleep(int(startConfigSetting.get("monitorPeriod_M", 5)) * 60)
                    # 继续
                    continue
                else:
                    # 存在卖出操作则记录
                    # 拼接dataframe
                    df_Operation = df_Sell[['date', 'code', 'name', 'marketName', 'marketNum', 'close', 'amount', 'operation']]
                    df_Operation.rename(columns={'close': 'price'}, inplace=True)
                    # 合并写入（避免 taskBuy 覆盖掉其他股票的卖出记录）
                    df_Operation['date'] = df_Operation['date'].astype(str)
                    # 启动文件锁 避免多线程冲突
                    with operationCsvLock:
                        # 尝试写入
                        try:
                            # 读取旧文件
                            df_old = pd.read_csv('SaveFile\\Operation.csv', converters={'code': str}, on_bad_lines='skip')
                            # 将旧文件日期列转换为字符串类型
                            if not df_old.empty:
                                df_old['date'] = df_old['date'].astype(str)
                        except FileNotFoundError:
                            # 文件不存在则创建空DataFrame
                            df_old = pd.DataFrame(columns=df_Operation.columns)

                        # 合并新旧数据
                        df_merge = pd.concat([df_old, df_Operation], ignore_index=True)
                        # 保留最新写入（避免同一天同一只股票同一操作类型无限膨胀）
                        df_merge = df_merge.drop_duplicates(subset=['date', 'code', 'operation'], keep='last')
                        # 采用临时文件替换方案（避免写入过程中其他线程读取到半成品文件导致错误）
                        tmpPath = r'SaveFile\\Operation.csv.tmp'
                        finalPath = r'SaveFile\\Operation.csv'
                        df_merge.to_csv(tmpPath, index=False, encoding='utf-8-sig')
                        os.replace(tmpPath, finalPath)
                # 提示执行完成
                print(msgEngine.formatMsg("bar", "Minute Sell monitoring completed", ['success','taskSell'],notSend=True))
                # 每N分钟执行一次
                time.sleep(int(startConfigSetting.get("monitorPeriod_M", 5)) * 60)
        else:
            # 提示非交易日
            print(msgEngine.formatMsg("tip", "Today is not a trading day", [str(today), "taskSell"]))
            return None
    except Exception as e:
        # 扫描分钟线卖出股票期间发生错误 (ErrorCode 28)
        print(msgEngine.formatMsg("error", "An error occurred during taskSell execution - ErrorCode 28", e))
        return None

# ============ 定时调度 ============
# 设置定时任务
def scheduleTask():
    '''
    scheduleTask 主要用于设置定时任务
    '''
    # 多线程执行扫描任务
    # 每个交易日早上00：05启动扫描所有日频股票代码
    schedule.every().day.at("00:05").do(lambda: threading.Thread(target=taskScanDayBuy).start())
    # 每个交易日早上09：30启动买入任务
    schedule.every().day.at("09:30").do(lambda: threading.Thread(target=taskBuy).start())
    # 每个交易日早上09：30启动卖出任务
    schedule.every().day.at("09:30").do(lambda: threading.Thread(target=taskSell).start())
    # 每天清理一次 TempFile（默认 18:00）
    schedule.every().day.at("18:00").do(lambda: _cleanTempFiles(startConfigSetting.get("saveTemp_D", 3)))
# 启动调度器线程   
def run_scheduler():
    '''
    run_scheduler 主要用于启动调度器线程
    '''
    while True:
        schedule.run_pending()
        time.sleep(1)

# ============ 主函数 ============
def main():
    # 初始化全局变量和对象
    initialize()

    # 登录交易系统
    tradeEngine.logIn()
    # 验证虚拟机
    tradeEngine.confirmVirtualMachine()
    # 获取窗口
    tradeEngine.getMainTrade()
    # 更新个人信息
    tradeEngine.updatePersonalInfo()

    # 设置定时任务
    scheduleTask()
    # 启动调度器线程
    threading.Thread(target=run_scheduler, daemon=True).start()

    # 启动信息机器人（接受消息并执行命令）
    msgConfigSetting = configSetting.get("msg", {}) or {}
    MsgBot.main(
        msgEngine=msgEngine,
        tradeEngine=tradeEngine,
        msgEngineType=(msgConfigSetting.get("msgEngine") or "").strip(),
        appId=(msgConfigSetting.get("appId") or "").strip(),
        appSecret=(msgConfigSetting.get("appSecret") or "").strip(),
        blockedChatIds=(msgConfigSetting.get("blockedChatIds") or []),
        blockedUserIds=(msgConfigSetting.get("blockedUserIds") or []),
        commandPrefix=(msgConfigSetting.get("commandPrefix") or "").strip(),
        taskScanDayBuy=taskScanDayBuy,
        taskMinBuy=taskBuy,
        taskMinSell=taskSell,
    )
    
    
   


if __name__ == "__main__":
    main()