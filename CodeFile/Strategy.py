# WenJing（问荆）— 交易策略、扫描与下单相关逻辑
# Copyright (C) 2026 CcKash
#


import pandas as pd
import numpy as np
import time
import random
import talib
import datetime
import threading
from pathlib import Path

# Operation.csv 读写锁（Start.py 通过本模块引用，须与策略侧共用同一把锁）
operationCsvLock = threading.Lock()
_SAVE_DIR = Path('SaveFile')
_TEMP_DIR = Path('TempFile')



class strategy_BASE():
    """封装日线筛选、分钟级买卖信号及订单执行流程。"""

    def __init__(self,loopSleep_S,dataEngine,msgEngine,tradeEngine,orderCheck_M):
        '''
        初始化策略执行所需的间隔、数据、消息及交易对象。

        :param loopSleep_S: 扫描间隔的随机休眠范围（秒），用于控制连续数据请求频率
        :param dataEngine: 数据引擎（在 start.py 中创建并传入）
        :param msgEngine: 消息引擎（在 start.py 中创建并传入）
        :param tradeEngine: 交易端对象（在 start.py 中创建并传入）
        :param orderCheck_M: 订单检查的延迟时间（分钟），0或负数表示不进行订单检查
        '''
        # 实例状态
        self.loopSleep_S = loopSleep_S
        self.dataEngine = dataEngine
        self.msgEngine = msgEngine
        self.tradeEngine = tradeEngine
        self.orderCheck_M = float(orderCheck_M)

    # ============ 功能函数 ============
    # 订单检查函数
    def _orderCheckAfterDelay(self, stockCode, operation, beforeQty, orderAmount):
        '''
        延迟复核下单前后的持仓变化；未达到预期时撤销对应委托并清理操作记录。
        
        :param stockCode: 股票代码
        :param operation: 操作类型（Buy/Sell）
        :param beforeQty: 下单前持仓数量
        :param orderAmount: 下单数量
        :return: 无显式返回值；检查结果通过消息引擎报告
        '''
        # 订单检查
        try:
            # 等待指定的分钟数后检查持仓是否更新
            time.sleep(max(self.orderCheck_M, 0) * 60)
            # 更新个人信息
            self.tradeEngine.updatePersonalInfo()
            # 读取个人信息
            try:
                df_position = pd.read_csv(_SAVE_DIR / 'PersonalInfo_Position.csv', converters={'证券代码': str}, on_bad_lines='skip')
            except Exception:
                df_position = pd.DataFrame()

            # 依据持仓变化判断订单是否成功执行
            # Buy: afterQty - beforeQty >= 最小成交单位
            # Sell: beforeQty - afterQty >= 最小成交单位
            # 初始化状态
            success = False
            afterQty = 0.0
            # 尝试获取下单后持仓数量
            if '证券代码' in df_position.columns:
                # 获取对应股票的持仓信息
                df_pos = df_position[df_position['证券代码'].astype(str) == str(stockCode)]
                if (not df_pos.empty) and ('证券余额' in df_pos.columns):
                    # 若存在对应股票的持仓信息且包含证券余额列
                    # 获取持仓数量
                    balance = pd.to_numeric(df_pos['证券余额'], errors='coerce').fillna(0)
                    # 获取最新的持仓数量
                    afterQty = float(balance.iloc[-1])
            
            # 进行类型转换和容错处理，确保 beforeQty、afterQty 和 orderAmount 都是数值类型，避免 '--' 或其他非数值导致的错误
            try:
                beforeQty = float(beforeQty)
            except Exception:
                beforeQty = 0.0
            try:
                orderAmount = float(orderAmount)
            except Exception:
                orderAmount = 0.0

            # 设置最小成交单位为1股
            minFillQty = max(1.0, min(100.0, abs(orderAmount)))
            
            # 判断订单类型以及持仓变化是否满足预期
            if operation == 'Buy':
                # 买入订单 持仓增加了至少一个最小成交单位
                success = (afterQty - beforeQty) >= minFillQty
            else:
                # 卖出订单 持仓减少了至少一个最小成交单位
                success = (beforeQty - afterQty) >= minFillQty
            
            # 订单检查结果处理
            if not success:
                # 持仓未按预期变化
                # 撤单（防止资金冻结而错失交易机会）
                self.tradeEngine.cancelOrder(stockCode)
                # 更新个人信息
                self.tradeEngine.updatePersonalInfo()

                # 删除 Operation.csv 中该股票该操作的最新记录
                with operationCsvLock:
                    # 读取操作记录
                    df_ops = pd.read_csv(_SAVE_DIR / 'Operation.csv', converters={'code': str}, on_bad_lines='skip')
                    # 查找对应股票和操作的记录
                    mask = (df_ops['code'].astype(str) == str(stockCode)) & (df_ops['operation'] == operation)

                    if mask.any():
                        # 删除最新记录
                        drop_idx = df_ops[mask].index[-1]
                        df_ops = df_ops.drop(drop_idx).reset_index(drop=True)
                        df_ops.to_csv(_SAVE_DIR / 'Operation.csv', index=False, encoding='utf-8-sig')
                # 提示订单检查结果
                print(self.msgEngine.formatMsg("important", "Position not updated after delay(already cancelled order)", [stockCode, f"_orderCheckAfterDelay {operation}"]))
            else:
                # 持仓按预期变化，订单成功执行
                print(self.msgEngine.formatMsg("important", "Delayed position check passed", [f"{operation}_{stockCode}", "_orderCheckAfterDelay"]))
        except Exception as e:
            print(self.msgEngine.formatMsg("error", "Delayed order check failed - ErrorCode 32", e))
    # 启动订单检查线程
    def _startOrderCheckThread(self, stockCode, operation, beforeQty, orderAmount):
        '''
        在启用延迟复核时，以守护线程启动订单检查。

        :param stockCode: 股票代码
        :param operation: 操作类型（Buy/Sell）
        :param beforeQty: 下单前持仓数量
        :param orderAmount: 下单数量
        :return: 无显式返回值；复核间隔非正数时不启动线程
        '''
        if self.orderCheck_M <= 0:
            return
        th = threading.Thread(target=self._orderCheckAfterDelay, args=(stockCode, operation, beforeQty, orderAmount), daemon=True)
        th.start()
    # 计算最大可买数量（仓位）
    def _getMaxBuyAmount(self, closePrice, positionCapRatio=1.0):
        '''
        根据可用资金、当前价格和单票资金上限计算可买股数。
        
        :param closePrice: 当前价格（通常为最新的收盘价）
        :param positionCapRatio: 单票可用资金上限比例，默认 1.0（100% 可用资金）
        :return: 按每手 100 股向下取整的最大买入股数；价格无效或无可用资金时返回 0
        '''
        
        # 读取资金文件并进行容错转换（避免 '--' 无法转 float）
        df_Money = pd.read_csv(
            _SAVE_DIR / 'PersonalInfo_Money.csv',
            converters={'Value': lambda x: 0.0 if str(x).strip() in ('', '--') else float(str(x).replace(',', ''))},
            on_bad_lines='skip'
        )
        if closePrice <= 0:
            return 0
        df_avail = df_Money[df_Money['Name'] == '可用资金:']
        if df_avail.empty:
            return 0
        # 获取可用资金
        availableMoney = float(df_avail['Value'].iat[-1])
        # 计算可持仓的数额（全仓与单票上限取较小值）
        maxBuyAmount = int(availableMoney // (closePrice * 100)) * 100
        try:
            capRatio = float(positionCapRatio)
        except Exception:
            capRatio = 1.0
        if 0 < capRatio < 1.0:
            cappedAmount = int((availableMoney * capRatio) // (closePrice * 100)) * 100
            if cappedAmount >= 100:
                maxBuyAmount = min(maxBuyAmount, cappedAmount)
        # 返回最大可买数量
        return maxBuyAmount

    # 拼接日线与分钟末行（当前 K 线）
    def _mergeDayMinExt(self, stockCode, df_stockDayData, df_stockMinData):
        '''
        将分钟行情的末行并入日线序列，供日频指标纳入盘中数据。

        与项目原有做法一致：假设当前分钟 K 线的 open/high/low/close/amount 代表最新行情。

        :param stockCode: 股票代码
        :param df_stockDayData: 股票日线数据
        :param df_stockMinData: 股票分钟线数据
        :return: ``(df_dayExt, df_minSlice)``，分别为扩展日线和所需字段的分钟数据
        '''
        # 仅保留策略所需列
        df_minSlice = df_stockMinData[['date', 'code', 'open', 'high', 'low', 'close', 'amount']].copy()
        df_minSlice.loc[:, 'code'] = stockCode
        # 分钟末行作为「当日最新一根 K 线」拼在日线之后；若日线末行已是同日则替换，避免重复一根 K 线扭曲 BBI
        min_last = df_minSlice.iloc[-1:]
        try:
            day_last_date = pd.to_datetime(df_stockDayData['date'].iat[-1]).date()
            min_last_date = pd.to_datetime(min_last['date'].iat[-1]).date()
            if day_last_date == min_last_date:
                df_dayExt = pd.concat([df_stockDayData.iloc[:-1], min_last], ignore_index=True)
            else:
                df_dayExt = pd.concat([df_stockDayData, min_last], ignore_index=True)
        except Exception:
            df_dayExt = pd.concat([df_stockDayData, min_last], ignore_index=True)
        return df_dayExt, df_minSlice

    # 由 close 序列计算黄线（BBI）
    def _calcYellowLine(self, close):
        '''
        根据收盘价序列计算 BBI 黄线，即 MA3、MA6、MA12 和 MA24 的算术平均值。

        :param close: close 价格数组
        :return: 与输入序列对应的 BBI 数组
        '''
        close_Ma3 = talib.MA(close, timeperiod=3)
        close_Ma6 = talib.MA(close, timeperiod=6)
        close_Ma12 = talib.MA(close, timeperiod=12)
        close_Ma24 = talib.MA(close, timeperiod=24)
        return (close_Ma3 + close_Ma6 + close_Ma12 + close_Ma24) / 4

    # 自买入日以来估算持仓峰值（high）
    def _peakSinceBuy(self, stockCode, buyPrice, buyDate, df_stockDayData, df_stockMinData):
        '''
        汇总买入日以来的日线最高价及分钟最高价，估算持仓期峰值。

        :param stockCode: 股票代码（预留，便于日志扩展）
        :param buyPrice: 买入成本价
        :param buyDate: 买入日期
        :param df_stockDayData: 股票日线数据
        :param df_stockMinData: 股票分钟线数据
        :return: 不低于买入成本价的持仓期间最高价
        '''
        peakPrice = float(buyPrice)
        buyDateStr = str(buyDate).replace('-', '').replace('/', '')[:8]
        # 买入日及之后每个交易日的 high
        try:
            dayDates = pd.to_datetime(df_stockDayData['date']).dt.strftime('%Y%m%d')
            maskDay = dayDates.astype(str) >= buyDateStr
            if maskDay.any():
                peakPrice = max(peakPrice, float(df_stockDayData.loc[maskDay, 'high'].max()))
        except Exception:
            pass
        # 当日分钟 high（弥补日线尚未收盘的情况）
        try:
            if not df_stockMinData.empty:
                peakPrice = max(peakPrice, float(df_stockMinData['high'].max()))
        except Exception:
            pass
        return peakPrice

    # 日内近似 VWAP（仅用 OHLC + amount）
    def _intradayVwap(self, minHigh, minLow, minClose, minAmount):
        '''
        使用 OHLC 推导的典型价格近似成交量，计算截至最新 bar 的日内 VWAP。

        :param minHigh: 分钟最高价序列
        :param minLow: 分钟最低价序列
        :param minClose: 分钟收盘价序列
        :param minAmount: 分钟成交额序列
        :return: 最新 VWAP；无法计算时返回 nan
        '''
        typical = (minHigh + minLow + minClose) / 3.0
        vol_proxy = minAmount / np.maximum(typical, 1e-6)
        cum_vol = np.cumsum(vol_proxy)
        cum_amt = np.cumsum(minAmount)
        if cum_vol[-1] <= 0:
            return float('nan')
        return float(cum_amt[-1] / cum_vol[-1])

    # 日线 + 分钟末行拼接后计算黄线（当日最新行情参与日频指标）
    def _yellowFromDayMinExt(self, stockCode, df_stockDayData, df_stockMinData):
        '''
        将分钟行情末行并入日线序列，并计算最新 BBI 黄线及中间数据。

        与原有做法一致：分钟末行 OHLC/amount 代表当日最新一根 K 线，保证日频指标具有盘中时效性。

        :param stockCode: 股票代码
        :param df_stockDayData: 股票日线数据
        :param df_stockMinData: 股票分钟线数据
        :return: (latestYellow, yellow_Line, closeExt, df_dayExt, df_minSlice)
                 数据不足时 latestYellow 为 nan，yellow_Line 为 None
        '''
        df_dayExt, df_minSlice = self._mergeDayMinExt(stockCode, df_stockDayData, df_stockMinData)
        closeExt = df_dayExt['close'].values
        if len(closeExt) < 24:
            return float('nan'), None, closeExt, df_dayExt, df_minSlice
        yellow_Line = self._calcYellowLine(closeExt)
        latestYellow = yellow_Line[-1]
        if np.isnan(latestYellow):
            return float('nan'), yellow_Line, closeExt, df_dayExt, df_minSlice
        return float(latestYellow), yellow_Line, closeExt, df_dayExt, df_minSlice

    # 分钟级「先回调、再承接」路径（lookback 随已积累 bar 数自适应，全天可监控）
    def _checkMinuteBuyPath(self, minClose, minLow, minHigh):
        '''
        检查分钟收盘价和高低价序列中是否先出现回调、后出现反弹。

        :param minClose: 分钟收盘价序列
        :param minLow: 分钟最低价序列
        :param minHigh: 分钟最高价序列
        :return: (是否通过, 状态说明)
        '''
        n = len(minClose)
        if n < 8:
            return False, 'stop D: Not enough bars for path'

        lookback = min(30, n - 1)
        window_low = minLow[-lookback:]
        window_high = minHigh[-lookback:]

        low_idx = int(np.argmin(window_low))
        if low_idx >= len(window_low) - 2:
            return False, 'stop D: Intraday low too recent'

        low_price = float(window_low[low_idx])
        if low_price <= 0:
            return False, 'stop D: Invalid intraday low'

        prior_high = float(np.max(window_high[: low_idx + 1]))
        pullback = (prior_high - low_price) / prior_high if prior_high > 0 else 0.0
        min_pullback = 0.004 if lookback >= 20 else 0.003
        if pullback < min_pullback:
            return False, 'stop D: No intraday pullback before low'

        bounce = (float(minClose[-1]) - low_price) / low_price
        min_bounce = 0.003 if lookback >= 20 else 0.002
        if bounce < min_bounce:
            return False, 'stop D: No bounce from intraday low'

        return True, 'success'

    # 分钟量缩后放量（窗口随 bar 数拉伸，早盘 bar 少时自动缩短）
    def _checkMinuteVolumePattern(self, minAmount, minClose, minOpen):
        '''
        检查近期回调阶段是否缩量，以及最新 bar 是否温和放量且未大幅上涨。

        :param minAmount: 分钟成交额序列
        :param minClose: 分钟收盘价序列
        :param minOpen: 分钟开盘价序列
        :return: (是否通过, 状态说明)
        '''
        n = len(minAmount)
        if n < 8:
            return False, 'stop C: Not enough amount bars'

        if n >= 20:
            recent_slice = slice(-6, -1)
            past_slice = slice(-21, -6)
        elif n >= 12:
            recent_slice = slice(-5, -1)
            past_slice = slice(-13, -5)
        else:
            recent_slice = slice(-4, -1)
            past_slice = slice(-8, -4)

        recentAmountAvg = float(np.mean(minAmount[recent_slice]))
        pastAmountAvg = float(np.mean(minAmount[past_slice]))
        if pastAmountAvg <= 0:
            return False, 'stop C: Past amount invalid'
        if recentAmountAvg >= pastAmountAvg * 0.85:
            return False, 'stop C: Pullback volume not shrinking'

        ref_mean = float(np.mean(minAmount[recent_slice]))
        if float(minAmount[-1]) <= ref_mean * 1.15:
            return False, 'stop C: Current bar amount not expanded'
        if float(minAmount[-1]) <= float(minAmount[-2]):
            return False, 'stop C: Amount not rising'

        barPctChg = float(minClose[-1]) / float(minOpen[-1]) - 1
        if barPctChg >= 0.015:
            return False, 'stop C: Minute bar surge too large'

        return True, 'success'

    # ============ 信号函数 ============
    # 日频买入信号（蓄势 pool：量增价平 + 压缩 + 资金趋势，供次日分钟低位买）
    def _isDayBuySignal(self,stockCode,df_stockDayData):

        '''
        判断单只股票是否满足日线蓄势筛选条件。

        逻辑要点：以 amount 领先、价格未大涨为主，不用 KDJ/均线金叉等滞后确认。

        :param stockCode: 股票代码
        :param df_stockDayData: 股票日线数据（date/code/open/high/low/close/amount）
        :return: ``(是否通过, 状态说明)``
        '''
        # 初始化状态
        status = 'success'
        # 数据不足则跳过（至少需要 30 根日线）
        if df_stockDayData.empty or len(df_stockDayData) < 30:
            return False, 'No data'

        close = df_stockDayData['close'].values
        high = df_stockDayData['high'].values
        low = df_stockDayData['low'].values
        amount = df_stockDayData['amount'].values
        amount_Ma5 = talib.MA(amount, timeperiod=5)
        amount_Ma20 = talib.MA(amount, timeperiod=20)

        # 筛除：近 5 日已有较大涨幅（>10%），避免追高位
        if len(close) >= 6:
            recentHigh = float(np.max(close[-6:-1]))
            if (recentHigh - float(close[-6])) / float(close[-6]) > 0.10:
                status = 'stop 1: Price surged more than 10% in the last 5 days'
                return False, status

        # 条件：量增价平——近 3 日 amount 均值较前 10 日扩张 20%+，且近 3 日单日涨幅均 <3%
        if len(amount) >= 13 and len(close) >= 5:
            recentAmountAvg = float(np.mean(amount[-3:]))
            pastAmountAvg = float(np.mean(amount[-13:-3]))
            if recentAmountAvg <= pastAmountAvg * 1.20:
                status = 'stop 2: Recent amount not expanded enough'
                return False, status
            max3dPctChg = max(
                float(close[-1] / close[-2] - 1),
                float(close[-2] / close[-3] - 1),
                float(close[-3] / close[-4] - 1),
            )
            if max3dPctChg >= 0.03:
                status = 'stop 3: Single-day surge in last 3 days'
                return False, status

        # 条件：近 10 日振幅 <12%，价格处于压缩蓄势
        if len(close) >= 10:
            range10 = (float(np.max(high[-10:])) - float(np.min(low[-10:]))) / float(close[-1])
            if range10 >= 0.12:
                status = 'stop 4: 10-day range not compressed'
                return False, status

        # 条件：收盘价不得贴近近 5 日 high 上方（+2% 内视为短期高位）
        if len(high) >= 6:
            if float(close[-1]) >= float(np.max(high[-5:-1])) * 1.02:
                status = 'stop 5: Close near short-term high'
                return False, status

        # 条件：amount MA5 > MA20，资金趋势向上
        if np.isnan(amount_Ma5[-1]) or np.isnan(amount_Ma20[-1]) or amount_Ma5[-1] <= amount_Ma20[-1]:
            status = 'stop 6: Amount MA5 not above MA20'
            return False, status

        return True, status
    # 分钟买入信号（低位承接：日内路径 + VWAP + 日线黄线 + 量结构）
    def _isMinBuySignal(self,stockCode,df_stockDayData,df_stockMinData):
        '''
        综合日内位置、VWAP、BBI 黄线、回调反弹路径及成交额结构判断买入信号。

        充分利用分钟序列：日内高低区间、回调-反弹路径、VWAP、伸缩窗口量结构；
        黄线等日频指标在「日线 + 分钟末行」拼接序列上计算，保持盘中时效性；
        lookback 随 bar 数自适应，全天可监控。

        :param stockCode: 股票代码
        :param df_stockDayData: 股票日线数据
        :param df_stockMinData: 股票分钟线数据
        :return: ``(是否通过, 状态说明)``
        '''
        # 初始化状态
        status = 'success'
        # 分钟根数不足则无法判断量缩放量结构
        if df_stockMinData.empty or len(df_stockMinData) < 8:
            status = 'stop 0: Not enough minute data'
            return False, status

        latestYellow, _, _, _, df_minSlice = self._yellowFromDayMinExt(stockCode, df_stockDayData, df_stockMinData)
        if np.isnan(latestYellow):
            status = 'stop 0: Yellow line unavailable'
            return False, status

        minOpen = df_minSlice['open'].values
        minHigh = df_minSlice['high'].values
        minLow = df_minSlice['low'].values
        minClose = df_minSlice['close'].values
        minAmount = df_minSlice['amount'].values
        latestOpen = float(minOpen[-1])
        latestHigh = float(minHigh[-1])
        latestLow = float(minLow[-1])
        latestClose = float(minClose[-1])

        vwap = self._intradayVwap(minHigh, minLow, minClose, minAmount)

        # 条件 A：处于日内相对低位（posInDay <= 35%）；窄幅波动日用昨收锚定
        dayHigh = float(np.max(minHigh))
        dayLow = float(np.min(minLow))
        dayRange = dayHigh - dayLow
        if dayRange > dayHigh * 0.005:
            posInDay = (latestClose - dayLow) / dayRange
            if posInDay > 0.35:
                status = 'stop A: Not in intraday low zone'
                return False, status
        else:
            prevClose = float(df_stockDayData['close'].iat[-1])
            if not (prevClose * 0.985 <= latestClose <= prevClose * 1.005):
                status = 'stop A: Flat-day anchor failed'
                return False, status

        # 条件 A2：贴近或略低于日内 VWAP（承接区，不追高）
        if not np.isnan(vwap) and latestClose > vwap * 1.008:
            status = 'stop A2: Above intraday VWAP'
            return False, status

        # 条件 B：拼接黄线支撑区收阳，下影线不少于上影线（承接形态）
        if latestClose < float(latestYellow) * 0.975:
            status = 'stop B: Below yellow support'
            return False, status
        if latestClose > float(latestYellow) * 1.015:
            status = 'stop B: Chasing above yellow line'
            return False, status
        if latestClose <= latestOpen:
            status = 'stop B: Not a bullish minute bar'
            return False, status
        lowerWick = latestClose - latestLow
        upperWick = latestHigh - latestClose
        if lowerWick < upperWick:
            status = 'stop B: No support wick'
            return False, status

        # 条件 D：分钟级先回调、再反弹路径（自适应 lookback）
        pathOk, pathStatus = self._checkMinuteBuyPath(minClose, minLow, minHigh)
        if not pathOk:
            return False, pathStatus

        # 条件 C：回调段量缩、当前温和放量（自适应窗口）
        volOk, volStatus = self._checkMinuteVolumePattern(minAmount, minClose, minOpen)
        if not volOk:
            return False, volStatus

        return True, status
    # 分钟卖出信号（峰值回撤止损 + 分钟序列恶化结构；无固定止盈）
    def _isMinSellSignal(self,stockCode,df_stockDayData,df_stockMinData):
        '''
        根据持仓峰值回撤及分钟级量价结构判断是否触发卖出信号。

        出场：① 自 peakPrice 回撤超阈值；② 浮盈后分钟序列恶化
        （连续放量阴线 / 多 bar 量价背离 / 破拼接黄线 / 跌破 VWAP）。
        不设固定止盈百分比，强势行情可继续持有直至回撤或结构触发。

        :param stockCode: 股票代码
        :param df_stockDayData: 股票日线数据
        :param df_stockMinData: 股票分钟线数据
        :return: ``(是否触发卖出, 状态说明)``
        '''
        # 初始化状态
        status = 'success'

        if df_stockMinData.empty or len(df_stockMinData) < 6:
            return False, 'No data'

        # 获取买入价格（从操作记录中获取该股票最近一次的买入价格，作为成本价）
        df_ops = pd.read_csv(_SAVE_DIR / 'Operation.csv', converters={'code': str}, on_bad_lines='skip')
        df_buyOps = df_ops[(df_ops['code'].astype(str) == str(stockCode)) & (df_ops['operation'] == 'Buy')]
        if df_buyOps.empty:
            return False, 'No buy record'
        buyPrice = float(df_buyOps['price'].iat[-1])
        buyDate = df_buyOps['date'].iat[-1]

        _, yellow_Line, closeExt, _, df_minSlice = self._yellowFromDayMinExt(stockCode, df_stockDayData, df_stockMinData)

        minOpen = df_minSlice['open'].values
        minHigh = df_minSlice['high'].values
        minLow = df_minSlice['low'].values
        minClose = df_minSlice['close'].values
        minAmount = df_minSlice['amount'].values
        latestOpen = float(minOpen[-1])
        latestClose = float(minClose[-1])
        vwap = self._intradayVwap(minHigh, minLow, minClose, minAmount)

        # 计算持仓峰值与浮盈、自峰值回撤
        peakPrice = self._peakSinceBuy(stockCode, buyPrice, buyDate, df_stockDayData, df_stockMinData)
        profit = (latestClose - buyPrice) / buyPrice if buyPrice > 0 else 0.0
        ddFromPeak = (latestClose - peakPrice) / peakPrice if peakPrice > 0 else 0.0
        profitPeak = (peakPrice - buyPrice) / buyPrice if buyPrice > 0 else 0.0

        # 层 1：从未浮盈（peak < buy×1.005）时的灾难止损 -4%
        if peakPrice < buyPrice * 1.005 and latestClose <= buyPrice * 0.96:
            status = 'stop 1: Hard stop -4%'
            return True, status

        # 层 1：峰值回撤止损——peak 浮盈越大，允许从 peak 回撤越多（无固定止盈顶）
        if peakPrice >= buyPrice * 1.01:
            trailDd = 0.04
            if profitPeak >= 0.10:
                trailDd = 0.06
            elif profitPeak >= 0.05:
                trailDd = 0.05
            if ddFromPeak <= -trailDd:
                status = f'stop 2: Peak drawdown trail {trailDd:.1%}'
                return True, status

        # 层 2：看空结构（浮盈 >0.5% 后启用，避免亏损单被噪音震出）
        if profit > 0.005:
            # S1：单根放量长阴
            if latestClose < latestOpen and (latestOpen - latestClose) / latestOpen > 0.015:
                lookback = min(12, len(minAmount) - 2)
                if lookback >= 4 and float(minAmount[-1]) > float(np.mean(minAmount[-lookback - 2:-2])) * 1.5:
                    status = 'stop 3: Heavy red bar with volume'
                    return True, status

            # S3b：连续两根阴线且合计放量、近 3 根跌幅扩大
            if len(minClose) >= 4:
                two_red = (minClose[-1] < minOpen[-1]) and (minClose[-2] < minOpen[-2])
                lookback = min(12, len(minAmount) - 2)
                vol_expand = float(minAmount[-1] + minAmount[-2]) > float(np.mean(minAmount[-lookback - 2:-2])) * 2.2
                drop = float(minClose[-1]) / float(minClose[-3]) - 1
                if two_red and vol_expand and drop < -0.012:
                    status = 'stop 3b: Consecutive heavy red bars'
                    return True, status

            # S2：单根价创新高但量萎缩
            hi_lookback = min(10, len(minClose) - 1)
            if hi_lookback >= 3:
                if latestClose >= float(np.max(minClose[-hi_lookback - 1:-1])) and float(minAmount[-1]) < float(minAmount[-2]) * 0.70:
                    status = 'stop 4: Price high volume dry'
                    return True, status

            # S4b：近 15 根（或可用窗口）新高 + 近 5 根均量明显低于再前 5 根
            div_lookback = min(15, len(minClose) - 1)
            if div_lookback >= 10:
                if latestClose >= float(np.max(minClose[-div_lookback - 1:-1])):
                    if float(np.mean(minAmount[-5:])) < float(np.mean(minAmount[-10:-5])) * 0.75:
                        status = 'stop 4b: Multi-bar volume divergence'
                        return True, status

            # S5：刚有效跌破拼接黄线
            if (
                yellow_Line is not None
                and len(closeExt) >= 2
                and (not np.isnan(yellow_Line[-1]))
                and (not np.isnan(yellow_Line[-2]))
            ):
                if latestClose < float(yellow_Line[-1]) * 0.985 and float(closeExt[-2]) >= float(yellow_Line[-2]) * 0.990:
                    status = 'stop 5: Yellow line break'
                    return True, status

            # S6：浮盈后有效跌破日内 VWAP（分钟趋势转弱）
            if not np.isnan(vwap) and latestClose < vwap * 0.995:
                status = 'stop 6: Break below intraday VWAP'
                return True, status

        # 不满足卖出条件
        return False, status

    # ============ 任务函数 ============
    # 扫描满足日线买入信号的股票
    def scan_allDayBuyStock(self):
        '''
        扫描股票池中的日线候选，应用市场广度门控并保存分类结果。

        扫描结束后执行广度门控：系统性差市或过热时清空当日 pool，不凑 TopN。

        :return: ``(df_Buy, df_Pass, df_Error)``，分别为通过、未通过和发生错误的股票记录
        '''
        # 初始化列表
        ls_Buy = []
        ls_Pass = []
        ls_Error = []
        ls_BuyOneDayRet = []

        # 获取所有股票列表
        df_allStock = self.dataEngine.getAllCode()
        # 排除无法交易的股票
        df_allStock = df_allStock[(df_allStock['marketNum'] != 2) & (df_allStock['marketNum'] != 3) & (~df_allStock['name'].str.contains('ST')) & (~df_allStock['name'].str.contains('st'))]
        # 排除次新股
        df_allStock = df_allStock[(~df_allStock['name'].str.contains('C')) & (~df_allStock['name'].str.contains('c'))]
        df_allStock = df_allStock[(~df_allStock['name'].str.contains('N')) & (~df_allStock['name'].str.contains('n'))]
        # 重置索引以确保正确的进度计数
        df_allStock = df_allStock.reset_index(drop=True)

        # 遍历每个股票
        for index, row in df_allStock.iterrows():
            stockCode = row['code']
            stockName = row['name']
            marketName = row['marketName'].lower()
            marketNum = row['marketNum']
            # 初始化扫描状态（finally 打印进度用）
            status = 'fetch'
            try:
                # 获取日频数据
                df_stockData = self.dataEngine.getHistData(stockCode = marketName + stockCode, 
                                                            sDate = '20250101', 
                                                            eDate = self.dataEngine.getLastTradeDate(),
                                                            adjust = 'qfq')
                # 数据不足则跳过（至少需要30天数据才能计算技术指标）
                if df_stockData.empty or len(df_stockData) < 30:
                    ls_Error.append((None,stockCode, stockName,marketName,marketNum,'No data'))
                    status = 'No data'
                    continue
                
                # 判断是否满足日线买入信号
                isbuy, status = self._isDayBuySignal(stockCode = stockCode, df_stockDayData= df_stockData)
                if isbuy:
                    # 满足日线买入信号，记录结果（并收集 1 日涨幅供广度门控）
                    ls_Buy.append((df_stockData['date'].iat[-1],stockCode, stockName,marketName,marketNum,status))
                    if len(df_stockData) >= 2:
                        oneDayRet = float(df_stockData['close'].iat[-1] / df_stockData['close'].iat[-2] - 1)
                        ls_BuyOneDayRet.append(oneDayRet)
                else:
                    # 不满足日线买入信号，记录结果
                    ls_Pass.append((df_stockData['date'].iat[-1],stockCode, stockName,marketName,marketNum,status))
            except Exception as e:
                # 扫描日线买入股票期间发生错误 (ErrorCode 23)
                # 拉取失败时 df_stockData 可能不存在，安全取 date
                errDate = None
                try:
                    errDate = df_stockData['date'].iat[-1]
                except Exception:
                    pass
                # 记录错误信息
                ls_Error.append((errDate, stockCode, stockName, marketName, marketNum, str(e)))
                status = str(e)
                # 提示错误信息
                print(self.msgEngine.formatMsg("error", "An error occurred during the scanning of the all day buy stocks - ErrorCode 23", e))
                continue
            finally:
                # 打印进度
                print(self.msgEngine.formatMsg("bar", f"{index + 1}/{len(df_allStock)} = {stockCode} - {stockName}", [status,'scan_allDayBuyStock'],notSend=True))
                # 按配置区间随机休眠，控制连续行情请求频率
                time.sleep(random.uniform(self.loopSleep_S[0], self.loopSleep_S[1]))

        # 广度门控（无需指数：统计全市场通过率与入 pool 票 median 1 日涨幅，差日清空 pool）
        scanTotal = max(len(df_allStock), 1)
        passRate = len(ls_Buy) / scanTotal
        medianRet = float(np.median(ls_BuyOneDayRet)) if ls_BuyOneDayRet else -1.0
        # passRate <1.2%：系统性差市；>25%：条件过松或全面过热；medianRet <-1.5%：入 pool 票整体偏弱
        if passRate < 0.012 or passRate > 0.25 or medianRet <= -0.015:
            if ls_Buy:
                print(self.msgEngine.formatMsg(
                    "important",
                    "Breadth gate blocked day pool",
                    [f"passRate={passRate:.4f}, medianRet={medianRet:.4f}, cleared={len(ls_Buy)}", "scan_allDayBuyStock"],
                ))
            ls_Buy = []

        # 转化为DataFrame
        df_Buy = pd.DataFrame(ls_Buy, columns=['date', 'code', 'name','marketName','marketNum','status'])
        df_Pass = pd.DataFrame(ls_Pass, columns=['date', 'code', 'name','marketName','marketNum','status'])
        df_Error = pd.DataFrame(ls_Error, columns=['date', 'code', 'name','marketName','marketNum','errorMsg'])
        # 获取数据日期
        dataDate = df_Buy['date'].iat[-1] if not df_Buy.empty else (df_Pass['date'].iat[-1] if not df_Pass.empty else (df_Error['date'].iat[-1] if not df_Error.empty else 'Unknown'))
        dataDate = str(dataDate).replace('-','')
        # 保存结果到CSV文件
        df_Buy.to_csv(_TEMP_DIR / f'{dataDate}_Buy.csv', index=False, encoding='utf-8-sig')
        df_Pass.to_csv(_TEMP_DIR / f'{dataDate}_Pass.csv', index=False, encoding='utf-8-sig')
        df_Error.to_csv(_TEMP_DIR / f'{dataDate}_Error.csv', index=False, encoding='utf-8-sig')

        # 返回结果
        return df_Buy,df_Pass,df_Error
    # 扫描满足分钟线买入信号的股票
    def taskMinBuy(self,df_dayBuy = pd.DataFrame()):
        '''
        对日线候选执行分钟级买入筛选及委托，并汇总处理结果。

        :param df_dayBuy: 满足日线买入信号的股票列表
        :return: ``(df_Buy, df_Pass, df_Error)``，分别为买入、跳过和错误记录
        '''

        # 未传入满足日线买入信号的股票列表 尝试从上个交易日扫描结果的CSV文件中读取
        if len(df_dayBuy) < 1:
            # 获取上个交易日扫描出的满足日线买入信号的股票列表
            try:
                df_dayBuy = pd.read_csv(_TEMP_DIR / f'{self.dataEngine.getLastTradeDate(-2)}_Buy.csv', encoding='utf-8-sig', converters={'code': str})
            except FileNotFoundError:
                return pd.DataFrame(),pd.DataFrame(),pd.DataFrame()
        
        # 如果读取的满足日线买入信号的股票列表为空 则直接返回空结果
        if df_dayBuy.empty:
            return pd.DataFrame(),pd.DataFrame(),pd.DataFrame()
        
        # 重置索引以确保正确的进度计数
        df_dayBuy = df_dayBuy.reset_index(drop=True)

        # 初始化列表
        ls_Buy = []
        ls_Pass = []
        ls_Error = []

        # 遍历每个监控股票
        for index, row in df_dayBuy.iterrows():
            # 初始化状态（异常分支安全使用）
            status = 'N/A'
            stockCode = row['code']
            stockName = row['name']
            marketName = row['marketName'].lower()
            marketNum = row['marketNum']
            df_minData = pd.DataFrame()
            stockClose = None
            try:
                # 获取分钟数据
                df_minData = self.dataEngine.getMinData(stockCode = str(marketName) + str(stockCode))
                # 获取日频数据
                df_stockData = self.dataEngine.getHistData(stockCode = str(marketName) + str(stockCode), 
                                                            sDate = '20250101', 
                                                            eDate = self.dataEngine.getLastTradeDate(),
                                                            adjust = 'qfq')
                
                # 数据不足则跳过
                if (df_minData.empty) or (df_stockData.empty):
                    ls_Error.append((None,None,None,stockCode, stockName,marketName,marketNum,'No data','0','error'))
                    continue

                # 获取买入仓位
                stockClose = df_minData['close'].iat[-1]
                maxBuyAmount = self._getMaxBuyAmount(stockClose)

                # 判断是否满足买入条件
                isbuy, status = self._isMinBuySignal(stockCode = stockCode,df_stockDayData = df_stockData, df_stockMinData = df_minData)
                if isbuy:
                    # 买入
                    if maxBuyAmount >= 100:
                        # 最大可买仓位大于1手
                        # 获取下单前持仓数量
                        beforeQty = 0.0
                        try:
                            df_posBefore = pd.read_csv(_SAVE_DIR / 'PersonalInfo_Position.csv', converters={'证券代码': str}, on_bad_lines='skip')
                            if ('证券代码' in df_posBefore.columns) and ('证券余额' in df_posBefore.columns):
                                df_posBefore = df_posBefore[df_posBefore['证券代码'].astype(str) == str(stockCode)]
                                if not df_posBefore.empty:
                                    beforeQty = float(pd.to_numeric(df_posBefore['证券余额'], errors='coerce').fillna(0).iloc[-1])
                        except Exception:
                            beforeQty = 0.0

                        # 执行买入操作
                        self.tradeEngine.orderBuy(stockCode, stockClose, maxBuyAmount)
                        # 更新个人信息
                        self.tradeEngine.updatePersonalInfo()
                        # 启动订单检查线程
                        self._startOrderCheckThread(stockCode=stockCode, operation='Buy', beforeQty=beforeQty, orderAmount=maxBuyAmount)
                        # 记录
                        ls_Buy.append((df_minData['date'].iat[-1],df_minData['datetime'].iat[-1],stockClose,stockCode, stockName,marketName,marketNum,status,maxBuyAmount,'Buy'))
                        # 提示买入成功
                        print(self.msgEngine.formatMsg("important", "Buy Order Operation Successful", [f"Buy_{maxBuyAmount}_{stockClose}_{stockCode}", "taskMinBuy"]))
                    else:
                        # 可用资金不足，无法买入
                        ls_Pass.append((df_minData['date'].iat[-1],df_minData['datetime'].iat[-1],stockClose,stockCode, stockName,marketName,marketNum,'Not Enough Money','0','Pass'))
                        # 提示买入失败 - 资金不足
                        print(self.msgEngine.formatMsg("important", "Buy Order Operation Failed - Not Enough Money", [f"Buy_{maxBuyAmount}_{stockClose}_{stockCode}", "taskMinBuy"]))
                        continue
                else:
                    # 不满足分钟线买入信号，记录结果
                    ls_Pass.append((df_minData['date'].iat[-1],df_minData['datetime'].iat[-1],stockClose,stockCode, stockName,marketName,marketNum,status,'0','Pass'))
            except Exception as e:
                # 扫描分钟线买入股票期间发生错误 (ErrorCode 24)
                errDate = df_minData['date'].iat[-1] if (not df_minData.empty) else None
                errDatetime = df_minData['datetime'].iat[-1] if (not df_minData.empty and 'datetime' in df_minData.columns) else None
                ls_Error.append((errDate, errDatetime, stockClose, stockCode, stockName, marketName, marketNum, str(e), '0', 'error'))
                # 扫描分钟线买入股票期间发生错误 (ErrorCode 24)
                print(self.msgEngine.formatMsg("error", "An error occurred during the scanning of the all min buy stocks - ErrorCode 24", e))
                continue
            finally:
                # 打印进度
                print(self.msgEngine.formatMsg("bar", f"{index + 1}/{len(df_dayBuy)} = {stockCode} - {stockName}", [status,'taskMinBuy'],notSend=True))
                # 按配置区间随机休眠，控制连续行情请求频率
                time.sleep(random.uniform(self.loopSleep_S[0], self.loopSleep_S[1]))
        
        # 转化为DataFrame
        df_Buy = pd.DataFrame(ls_Buy, columns=['date','datetime','close', 'code', 'name','marketName','marketNum','status','amount', 'operation'])
        df_Pass = pd.DataFrame(ls_Pass, columns=['date','datetime', 'close', 'code', 'name','marketName','marketNum','status','amount', 'operation'])
        df_Error = pd.DataFrame(ls_Error, columns=['date','datetime', 'close', 'code', 'name','marketName','marketNum','errorMsg','amount', 'operation'])

        # 返回结果
        return df_Buy,df_Pass,df_Error
    # 扫描满足分钟线卖出信号的股票
    def taskMinSell(self,df_daySell = pd.DataFrame()):
        '''
        对当前持仓执行分钟级卖出筛选及委托，并汇总处理结果。

        :param df_daySell: 目前持仓的股票
        :return: ``(df_Sell, df_Pass, df_Error)``，分别为卖出、跳过和错误记录
        '''
        # 未传入满足日线卖出信号的股票列表 尝试从上个交易日扫描结果的CSV文件中读取
        if len(df_daySell) < 1:
            try:
                # 读取操作记录，筛选出满足卖出条件的股票列表
                df_ops = pd.read_csv(_SAVE_DIR / 'Operation.csv', converters={'code': str}, on_bad_lines='skip')
                if df_ops.empty:
                    return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
                # 按照日期排序
                if 'date' in df_ops.columns:
                    df_ops = df_ops.sort_values('date')
                # 每只股票仅保留最后一条操作（只有最后一条是 Buy 且 amount>0 才参与卖出扫描）
                df_last = df_ops.groupby('code', as_index=False).tail(1).copy()
                df_last['amount'] = pd.to_numeric(df_last.get('amount', 0), errors='coerce').fillna(0)
                df_daySell = df_last[(df_last['operation'] == 'Buy') & (df_last['amount'] > 0)].copy()
            except FileNotFoundError:
                return pd.DataFrame(),pd.DataFrame(),pd.DataFrame()
        
        # 如果读取的满足日线卖出信号的股票列表为空 则直接返回空结果
        if df_daySell.empty:
            return pd.DataFrame(),pd.DataFrame(),pd.DataFrame()

        # 重置索引以确保正确的进度计数
        df_daySell = df_daySell.reset_index(drop=True)

        # 初始化列表
        ls_Sell = []
        ls_Pass = []
        ls_Error = []
        
        # 遍历每个监控股票
        for index, row in df_daySell.iterrows():
            # 初始化状态（异常分支安全使用）
            status = 'N/A'
            stockCode = row['code']
            stockName = row.get('name', '')
            marketName = str(row.get('marketName', 'sh')).lower()
            marketNum = row.get('marketNum', 0)
            df_minData = pd.DataFrame()
            stockClose = None
            try:
                # 获取分钟数据
                df_minData = self.dataEngine.getMinData(stockCode = str(marketName) + str(stockCode))
                # 获取日频数据
                df_stockData = self.dataEngine.getHistData(stockCode = str(marketName) + str(stockCode), 
                                                            sDate = '20250101', 
                                                            eDate = self.dataEngine.getLastTradeDate(),
                                                            adjust = 'qfq')
                # 数据不足则跳过
                if (df_minData.empty) or (df_stockData.empty):
                    ls_Error.append((None,None,None,stockCode, stockName,marketName,marketNum,'No data','0','error'))
                    continue

                # T+1 规则最小防护
                # 如果最后一条买入记录的日期就是今天，则不再尝试卖出（交易端会拒绝，导致无意义的重复尝试）
                today_str_n = str(datetime.datetime.today().date()).replace('-', '')
                last_buy_date_n = str(row['date']).replace('-', '')
                if last_buy_date_n == today_str_n:
                    continue
                
                # 获取卖出信息
                stockClose = df_minData['close'].iat[-1]
                maxSellAmount = row['amount']
                # 进行类型转换和容错处理
                try:
                    maxSellAmount = float(maxSellAmount)
                except Exception:
                    continue
                
                # 判断是否满足卖出条件
                issell, status = self._isMinSellSignal(stockCode = stockCode,df_stockDayData = df_stockData, df_stockMinData = df_minData)
                if issell:
                    # 卖出
                    if maxSellAmount >= 100:
                        # 最大可卖仓位大于1手
                        # 获取下单前持仓数量
                        beforeQty = 0.0
                        try:
                            # 读取个人持仓信息
                            df_posBefore = pd.read_csv(_SAVE_DIR / 'PersonalInfo_Position.csv', converters={'证券代码': str}, on_bad_lines='skip')
                            if ('证券代码' in df_posBefore.columns) and ('证券余额' in df_posBefore.columns):
                                # 获取对应股票的持仓信息
                                df_posBefore = df_posBefore[df_posBefore['证券代码'].astype(str) == str(stockCode)]
                                if not df_posBefore.empty:
                                    # 获取持仓数量
                                    beforeQty = float(pd.to_numeric(df_posBefore['证券余额'], errors='coerce').fillna(0).iloc[-1])
                        except Exception:
                            # 读取个人持仓信息失败，默认为0
                            beforeQty = 0.0
                        # 执行卖出操作
                        self.tradeEngine.orderSell(stockCode, stockClose, maxSellAmount)
                        # 更新个人信息
                        self.tradeEngine.updatePersonalInfo()
                        # 启动订单检查线程
                        self._startOrderCheckThread(stockCode=stockCode, operation='Sell', beforeQty=beforeQty, orderAmount=maxSellAmount)
                        # 记录
                        ls_Sell.append((df_minData['date'].iat[-1],df_minData['datetime'].iat[-1],stockClose,stockCode, stockName,marketName,marketNum,status,maxSellAmount,'Sell'))
                        # 提示卖出成功
                        print(self.msgEngine.formatMsg("important", "Sell Order Operation Successful", [f"Sell_{maxSellAmount}_{stockClose}_{stockCode}", "taskMinSell"]))
                    else:
                        # 可用份额不足，无法卖出
                        ls_Pass.append((df_minData['date'].iat[-1],df_minData['datetime'].iat[-1],stockClose,stockCode, stockName,marketName,marketNum,'Not Enough Holdings','0','Pass'))
                        # 提示卖出失败 - 可用份额不足
                        print(self.msgEngine.formatMsg("important", "Sell Order Operation Failed - Not Enough Holdings", [f"Sell_{maxSellAmount}_{stockClose}_{stockCode}", "taskMinSell"]))
                        continue
                else:
                    # 不满足分钟线卖出信号，记录结果
                    ls_Pass.append((df_minData['date'].iat[-1],df_minData['datetime'].iat[-1],stockClose,stockCode, stockName,marketName,marketNum,status,'0','Pass'))
            except Exception as e:
                # 记录错误信息
                errDate = df_minData['date'].iat[-1] if (not df_minData.empty) else None
                errDatetime = df_minData['datetime'].iat[-1] if (not df_minData.empty and 'datetime' in df_minData.columns) else None
                ls_Error.append((errDate, errDatetime, stockClose, stockCode, stockName, marketName, marketNum, str(e), '0', 'error'))
                # 提示错误信息
                print(self.msgEngine.formatMsg("error", "An error occurred during the scanning of the all min sell stocks - ErrorCode 26", e))
                continue
            finally:
                # 打印进度
                print(self.msgEngine.formatMsg("bar", f"{index + 1}/{len(df_daySell)} = {stockCode} - {stockName}", [status,'taskMinSell'],notSend=True))
                # 按配置区间随机休眠，控制连续行情请求频率
                time.sleep(random.uniform(self.loopSleep_S[0], self.loopSleep_S[1]))
        
        # 转化为DataFrame   
        df_Sell = pd.DataFrame(ls_Sell, columns=['date','datetime', 'close', 'code', 'name','marketName','marketNum','status','amount', 'operation'])
        df_Pass = pd.DataFrame(ls_Pass, columns=['date','datetime', 'close', 'code', 'name','marketName','marketNum','status','amount', 'operation'])
        df_Error = pd.DataFrame(ls_Error, columns=['date','datetime', 'close', 'code', 'name','marketName','marketNum','errorMsg','amount', 'operation'])

        return df_Sell,df_Pass,df_Error