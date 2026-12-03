# WenJing（问荆）— 行情、交易日历与通达信数据接口
# Copyright (C) 2026 CcKash
#

import akshare as ak
import baostock as bs
from pytdx.hq import TdxHq_API
from pytdx.util.best_ip import stock_ip as tdx_stock_ip
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import pandas as pd
import time
import datetime
import json



import time
import datetime
import json



# 数据引擎基类
class data_BASE():
    """统一封装股票代码、交易日历及多来源行情数据访问。"""

    def __init__(self,tdxIp,tdxPort,msgEngine,configEngine=None):
        '''
        初始化数据接口，并建立通达信行情连接。

        :param tdxIp: 通达信服务器IP
        :param tdxPort: 通达信服务器端口
        :param msgEngine: 消息引擎对象
        :param configEngine: 配置引擎；通达信 IP/端口为空、需自动测速写回配置时必传
        '''
        self.configEngine = configEngine
        self.msgEngine = msgEngine

        # 连接通达信服务器
        self.tdxApi = self._createTdxApi(tdxIp, tdxPort)

    # ============ 功能函数 ============
    # 获取所有股票代码信息
    def getAllCode(self):
        '''
        获取 A 股代码与名称，并补充市场名称和市场编号。

        :return: 股票信息 DataFrame；数据源和本地缓存均不可用时返回空 DataFrame
        '''
        # 尝试获取所有股票代码信息
        try:
            # 获取akshare所有股票代码信息
            df_allCode = ak.stock_info_a_code_name()
            # 若获取失败则抛出异常
            if df_allCode.empty:
                raise
            # 保存到文件
            df_allCode.to_csv('SaveFile//AllCode.csv',index=False)
        except Exception as e:
            # 若获取失败则从文件中读取
            try:    
                df_allCode = pd.read_csv('SaveFile//AllCode.csv',converters={'code': str},on_bad_lines='skip')
                # 若读取失败则抛出异常
                if df_allCode.empty:
                    raise
            except Exception as e:
                # 获取所有股票代码信息失败 (ErrorCode 34)
                print(self.msgEngine.formatMsg("error", "Failed to obtain all code - ErrorCode 34", e))
                return pd.DataFrame()


        # 市场名称映射
        dict_marketName = {
            "600": "SH",  # 沪市A股
            "601": "SH",  # 沪市A股
            "603": "SH",  # 沪市A股
            "605": "SH",  # 沪市A股
            "000": "SZ",  # 深市A股
            "001": "SZ",  # 深市A股
            "003": "SZ",  # 深市A股
            "688": "IB",  # 科创板
            "300": "SZ",  # 创业板（旧）
            "301": "SZ",  # 创业板
            "002": "SZ",  # 中小板
        }
        dict_marketNum = {
            "600": 1,  # 沪市A股
            "601": 1,  # 沪市A股
            "603": 1,  # 沪市A股
            "605": 1,  # 沪市A股
            "000": 0,  # 深市A股
            "001": 0,  # 深市A股
            "003": 0,  # 深市A股
            "688": 2,  # 科创板
            "300": 2,  # 创业板（旧）
            "301": 2,  # 创业板
            "002": 2,  # 中小板
        }

        # 添加市场名称和市场编号
        df_allCode['marketName'] = df_allCode['code'].str[:3].map(dict_marketName).fillna('BJ')
        df_allCode['marketNum'] = df_allCode['code'].str[:3].map(dict_marketNum).fillna(3).astype(int)
        
        # 返回结果
        return df_allCode
    # 获取历史数据
    def getHistData(self,stockCode,sDate,eDate,adjust):
        '''
        按新浪、腾讯、BaoStock 的顺序获取并标准化历史日线数据。

        :param stockCode: 股票代码
        :param sDate: 开始日期
        :param eDate: 结束日期
        :param adjust: 复权类型
        :return: 标准化后的行情 DataFrame；各数据源均无有效结果时返回空 DataFrame
        '''

        # 单只拉取超时秒数（接口无内置 timeout，HTTP 挂起时需主动放弃以免拖死全市场扫描）
        timeoutSec = 90

        # 尝试获取历史数据
        try:
            # akshare新浪接口
            df_result = self._standardData(self._fetchWithTimeout(
                lambda: self._tryAK_SN(stockCode=stockCode, sDate=sDate, eDate=eDate, adjust=adjust),
                timeoutSec=timeoutSec, stockCode=stockCode, sourceLabel="Akshare Sina"))
            if not (df_result.empty):
                return df_result
            # akshare腾讯接口
            df_result = self._standardData(self._fetchWithTimeout(
                lambda: self._tryAK_TX(stockCode=stockCode, sDate=sDate, eDate=eDate, adjust=adjust),
                timeoutSec=timeoutSec, stockCode=stockCode, sourceLabel="Akshare Tencent"))
            if not (df_result.empty):
                return df_result
            # baostock接口
            df_result = self._standardData(self._fetchWithTimeout(
                lambda: self._tryBS(stockCode=stockCode, sDate=sDate, eDate=eDate, adjust=adjust),
                timeoutSec=timeoutSec, stockCode=stockCode, sourceLabel="BaoStock"))
            if not (df_result.empty):
                return df_result
            # 通达信日线未接入（复权问题未解决）
            # 返回空dataframe
            return pd.DataFrame()
        except Exception as e:
            # 所有行情数据源获取失败 (ErrorCode 19)
            print(self.msgEngine.formatMsg("error", "Failed to obtain data from All - ErrorCode 19", e,notSend=True))
            # 返回空dataframe
            return pd.DataFrame()
    # 获取实时数据
    def getNowData(self,ls_stockCode):
        '''
        通过通达信接口获取指定股票的最新行情。

        :param ls_stockCode: 股票代码列表
        :return: 实时行情 DataFrame；接口异常时返回空 DataFrame
        '''
        try:
            # 获取多只股票实时数据
            data = self.tdxApi.to_df(self.tdxApi.get_security_quotes(ls_stockCode))
            # 检测数据是否为空
            if data.columns.size >= 2:
                # 重新更新服务器并尝试获取数据
                self._updateTdxServer()
                data = self.tdxApi.to_df(self.tdxApi.get_security_quotes(ls_stockCode))
            return data
        except Exception as e:
            # 通达信实时接口获取失败 (ErrorCode 21)
            print(self.msgEngine.formatMsg("error", "Failed to obtain data from Tdx Now - ErrorCode 21", e,notSend=True))
            # 返回空dataframe
            return pd.DataFrame()
    # 获取分钟数据
    def getMinData(self,stockCode):
        '''
        通过通达信接口获取指定股票的分钟行情，并统一字段及数值格式。

        :param stockCode: 股票代码
        :return: 分钟行情 DataFrame；接口异常时返回空 DataFrame
        '''
    
        # 市场编号映射
        dict_marketMap = {
            'sz':0,
            'sh': 1,
        }
        # 获取市场编号
        marketCode = dict_marketMap.get(stockCode[:2],None)
        # 获取股票代码
        stockCode = stockCode[2:]

        # 尝试获取分钟数据
        try:
            # 获取分钟数据
            df_result = self.tdxApi.to_df(self.tdxApi.get_security_bars(category = 8,market = marketCode,code = stockCode,start = 0,count = 240))
            # 检测数据是否为空
            if df_result.columns.size < 2:
                # 重新更新服务器并尝试获取数据
                self._updateTdxServer()
                df_result = self.tdxApi.to_df(self.tdxApi.get_security_bars(category = 8,market = marketCode,code = stockCode,start = 0,count = 240))
            # 特定数据处理
            df_result['date'] = pd.to_datetime(df_result['datetime']).dt.date
            df_result['code'] = stockCode
            df_result = df_result[['date','datetime','code','open','high','low','close','amount']]
            df_result['amount'] = df_result['amount'] / 1000
            # 标准化数据
            df_result = self._standardData(df_result)
            # 返回结果
            return df_result
        except Exception as e:
            # 通达信分钟接口获取失败 (ErrorCode 22)
            print(self.msgEngine.formatMsg("error", "Failed to obtain data from Tdx Min - ErrorCode 22", e,notSend=True))
            # 返回空dataframe
            return pd.DataFrame()
    # 获取最近交易日
    def getLastTradeDate(self,index = -1):
        '''
        从交易日历中按索引取得不晚于今天的交易日。

        :param index: 交易日序列索引；默认 -1 表示最近一个交易日
        :return: YYYYMMDD 格式的交易日字符串
        '''
        df_tradeDate = self.getCalendarTradeDate()
        today = datetime.datetime.today().date()
        df_tradeDate = df_tradeDate.loc[df_tradeDate['trade_date'] <= today]
        lastTradeDate = df_tradeDate['trade_date'].iat[index]
        lastTradeDate = str(lastTradeDate).replace('-','')
        return lastTradeDate
    # 获取交易日历
    def getCalendarTradeDate(self):
        '''
        获取交易日历；远端请求失败时尝试读取本地缓存。

        :return: ``trade_date`` 列为 ``datetime.date`` 的 DataFrame；不可用时返回空 DataFrame
        '''
        # 尝试获取所有股票代码信息
        try:
            # 获取akshare交易日历信息
            df_tradeDate = ak.tool_trade_date_hist_sina()
            # 若获取失败则抛出异常
            if df_tradeDate.empty:
                raise
            # 保存到文件
            df_tradeDate.to_csv('SaveFile//TradeDate.csv',index=False)
        except Exception as e:
            # 若获取失败则从文件中读取
            try:    
                df_tradeDate = pd.read_csv('SaveFile//TradeDate.csv',converters={'trade_date': str},on_bad_lines='skip')
                # 若读取失败则抛出异常
                if df_tradeDate.empty:
                    raise
            except Exception as e:
                # 获取交易日历信息失败 (ErrorCode 35)
                print(self.msgEngine.formatMsg("error", "Failed to obtain trade date - ErrorCode 35", e))
                return pd.DataFrame()

        df_tradeDate['trade_date'] = pd.to_datetime(df_tradeDate['trade_date']).dt.date
        return df_tradeDate
    
    # ============ 数据源接口 ============
    # akshare新浪接口
    def _tryAK_SN(self,stockCode,sDate,eDate,adjust):
        '''
        调用 AkShare 新浪接口读取历史日线数据。

        :param stockCode: 股票代码
        :param sDate: 开始日期
        :param eDate: 结束日期
        :param adjust: 复权类型
        :return: 包含日期、代码、OHLC 及成交额的 DataFrame；请求失败时返回空 DataFrame
        '''
        try:
            # 获取akshare新浪接口数据
            df_result = ak.stock_zh_a_daily(symbol = stockCode,start_date = sDate,end_date=eDate,adjust=adjust)
            # 添加股票代码
            df_result['code'] = stockCode
            # 选择所需列
            df_result = df_result[['date','code','open','high','low','close','amount']]
            # 转换成交量单位
            df_result['amount'] = df_result['amount'] / 1000
            # 返回结果
            return df_result
        except Exception as e:
            # akshare新浪接口获取失败 (ErrorCode 19.1)
            print(self.msgEngine.formatMsg("error", "Failed to obtain data from Akshare's Sina - ErrorCode 19.1", e,notSend=True))
            # 返回空dataframe
            return pd.DataFrame()
    # akshare腾讯接口
    def _tryAK_TX(self,stockCode,sDate,eDate,adjust):
        '''
        调用 AkShare 腾讯接口读取历史日线数据。

        :param stockCode: 股票代码
        :param sDate: 开始日期
        :param eDate: 结束日期
        :param adjust: 复权类型
        :return: 包含日期、代码、OHLC 及成交额的 DataFrame；请求失败时返回空 DataFrame
        '''
        try:
            # 获取akshare腾讯接口数据
            df_result = ak.stock_zh_a_hist_tx(symbol = stockCode,start_date = sDate,end_date=eDate,adjust=adjust)
            # 添加股票代码
            df_result['code'] = stockCode
            # 选择所需列
            df_result = df_result[['date','code','open','high','low','close','amount']]
            # 返回结果
            return df_result
        except Exception as e:
            # akshare腾讯接口获取失败 (ErrorCode 19.2)
            print(self.msgEngine.formatMsg("error", "Failed to obtain data from Akshare's Tencent - ErrorCode 19.2", e,notSend=True))
            # 返回空dataframe
            return pd.DataFrame()
    # baostock接口
    def _tryBS(self,stockCode,sDate,eDate,adjust):
        '''
        调用 BaoStock 接口读取历史日线数据，并转换代码、日期和复权参数格式。

        :param stockCode: 股票代码
        :param sDate: 开始日期
        :param eDate: 结束日期
        :param adjust: 复权类型
        :return: 包含日期、代码、OHLC 及成交额的 DataFrame；请求失败时返回空 DataFrame
        '''
        # 转换股票代码
        stockCode = stockCode[:2] + '.' +stockCode[2:]
        sDate = sDate[:4] + '-' + sDate[4:6] + '-' + sDate[6:]
        eDate = eDate[:4] + '-' + eDate[4:6] + '-' + eDate[6:]
        # 复权类型映射
        dict_adjustMap = {
            'hfq':'1',
            'qfq': '2',
        }
        # 获取复权类型
        adjust = dict_adjustMap.get(adjust,'3')

        # 尝试获取baostock接口数据
        try:
            # 登录baostock
            bs.login()
            # 获取baostock接口数据
            data_result = bs.query_history_k_data_plus(code=stockCode,
                                                    fields="date,open,high,low,close,amount",
                                                    start_date=sDate,
                                                    end_date=eDate,
                                                    frequency='d',
                                                    adjustflag=adjust)
            # 转换为dataframe
            df_result = data_result.get_data()
            # 添加股票代码
            df_result['code'] = stockCode
            # 选择所需列
            df_result = df_result[['date','code','open','high','low','close','amount']]
            # 转换成交量单位
            df_result["amount"] = [0 if x == "" else float(x) for x in df_result["amount"]]
            df_result['amount'] = df_result['amount'] / 1000
            # 返回结果
            return df_result
        except Exception as e:
            # baostock接口获取失败 (ErrorCode 19.3)
            print(self.msgEngine.formatMsg("error", "Failed to obtain data from BaoStock - ErrorCode 19.3", e,notSend=True))
            # 返回空dataframe
            return pd.DataFrame()
        finally:
            bs.logout()
    # 通达信接口（只能获取未复权数据，未解决复权问题）
    def _tryTDX(self,stockCode,sDate,eDate,adjust):
        '''
        通过通达信接口读取指定区间的日线数据。

        当前接口仅提供未复权行情；复权参数暂不参与数据转换。

        :param stockCode: 带市场前缀的股票代码
        :param sDate: YYYYMMDD 格式的开始日期
        :param eDate: YYYYMMDD 格式的结束日期
        :param adjust: 复权类型（当前未使用）
        :return: 行情 DataFrame；请求失败时返回空 DataFrame
        '''
        # 市场编号映射
        dict_marketMap = {
            'sz':0,
            'sh': 1,
        }
        # 转换日期
        sDate = datetime.datetime.strptime(sDate, '%Y%m%d').date()
        eDate = datetime.datetime.strptime(eDate, '%Y%m%d').date()
        lastTradeDate = datetime.datetime.strptime(self.getLastTradeDate(), '%Y%m%d').date()
        # 获取市场编号
        marketCode = dict_marketMap.get(stockCode[:2],None)
        # 获取股票代码
        stockCode = stockCode[2:]
        # 计算获取条数
        countNum = (eDate - sDate).days
        # 计算起始位置
        startPosition = (lastTradeDate - eDate).days
        
        # 通达信最大获取条数
        if countNum > 800:
            countNum = 800

        # 尝试获取通达信接口数据
        try:
            # 获取通达信接口数据
            df_result = self.tdxApi.to_df(self.tdxApi.get_security_bars(category = 9,market = marketCode,code = stockCode,start = startPosition,count = countNum))
            # 转换日期
            df_result['datetime'] = pd.to_datetime(df_result['datetime']).dt.date
            # 添加股票代码
            df_result['date'] = df_result['datetime']
            # 选择所需列
            df_result = df_result[['date','open','high','low','close','amount']]
            # 转换成交量单位
            df_result['amount'] = df_result['amount'] / 1000
            # 返回结果
            return df_result
        except Exception as e:
            # 通达信接口获取失败 (ErrorCode 19.4)
            print(self.msgEngine.formatMsg("error", "Failed to obtain data from TDX - ErrorCode 19.4", e,notSend=True))
            # 返回空dataframe
            return pd.DataFrame()
        
        
    
    # ============ 辅助函数 ============
    # 带超时数据拉取
    def _fetchWithTimeout(self, fetchFunc, timeoutSec, stockCode="", sourceLabel=""):
        '''
        在工作线程中执行数据请求，并限制调用方等待结果的时长。

        :param fetchFunc: 无参 callable，返回 DataFrame
        :param timeoutSec: 超时秒数
        :param stockCode: 股票代码
        :param sourceLabel: 数据源名称
        :return: 请求返回的 DataFrame；等待超时后返回空 DataFrame
        '''
        with ThreadPoolExecutor(max_workers=1) as ex:
            # 在独立线程执行拉取（主线程可超时中断等待）
            fut = ex.submit(fetchFunc)
            try:
                # 等待结果
                return fut.result(timeout=timeoutSec)
            except FuturesTimeoutError:
                # 拉取超时 (ErrorCode 19.9)
                print(self.msgEngine.formatMsg(
                    "error",
                    f"Data fetch timeout ({timeoutSec}s) {sourceLabel} {stockCode} - ErrorCode 19.9",
                    f"{stockCode} {sourceLabel}",
                    notSend=True))
                # 返回空dataframe
                return pd.DataFrame()
    # 数据标准化
    def _standardData(self,df_data):
        '''
        统一行情日期、代码及 OHLC、成交额字段的数据类型和精度。

        :param df_data: 数据dataframe
        :return: 标准化后的 DataFrame；转换失败时返回空 DataFrame
        '''
        try:
            # 统一化序列类型
            # 日期型
            df_data['date'] = pd.to_datetime(df_data['date']).dt.date
            # 文本型
            df_data["code"] = df_data["code"].astype('str')
            # 数值型（空值为0；保持2位小数）
            df_data["open"] = pd.to_numeric(df_data["open"], errors='coerce').fillna(0).round(2)
            df_data["high"] = pd.to_numeric(df_data["high"], errors='coerce').fillna(0).round(2)
            df_data["low"] = pd.to_numeric(df_data["low"], errors='coerce').fillna(0).round(2)
            df_data["close"] = pd.to_numeric(df_data["close"], errors='coerce').fillna(0).round(2)
            df_data["amount"] = pd.to_numeric(df_data["amount"], errors='coerce').fillna(0).round(2)
            # 返回
            return df_data
        except Exception as e:
            # 数据标准化失败 (ErrorCode 20)
            print(self.msgEngine.formatMsg("error", "Data standardization failed - ErrorCode 20", e,notSend=True))
            # 返回空dataframe
            return pd.DataFrame()
    # 创建并连接通达信客户端 始终保留 API 实例
    def _createTdxApi(self, ip, port):
        '''
        创建并连接通达信行情客户端；连接失败时尝试更新服务器后重连。
        
        :param ip: 通达信服务器IP
        :param port: 通达信服务器端口
        :return: 通达信行情 API 实例
        '''
        try:
            # 创建通达信客户端
            api = TdxHq_API(heartbeat=True, auto_retry=True)
            if not api.connect(ip, port):
                # 重新更新服务器并尝试连接
                self._updateTdxServer()
                cfg = self.configEngine.load(password=self.configEngine._lastPassword)
                ip = cfg.get('data', {}).get('tdxIp', ip)
                port = cfg.get('data', {}).get('tdxPort', port)
                if not api.connect(ip, port):
                    # 无法连接通达信服务器 (ErrorCode 36)
                    raise
        except Exception as e:
            # 无法连接通达信服务器 (ErrorCode 36)
            print(self.msgEngine.formatMsg("error", f"Failed to connect to TDX server {ip}:{port} - ErrorCode 36", e))
        return api
    # 更新通达信服务器
    def _updateTdxServer(self):
        '''
        测试候选通达信节点的行情请求耗时，将最快节点写回配置并替换当前连接。

        :return: 更新成功时为 True，发生异常时为 False
        '''
        try:
            # 初始化可用服务器列表
            ls_validServers = []
            # 遍历所有通达信服务器
            for server in tdx_stock_ip:
                try:
                    # 获取服务器IP和端口
                    ip = server.get('ip')
                    port = server.get('port', 7709)
                    # 打印进度
                    print(self.msgEngine.formatMsg("bar", "Validating TDX server", [f"{ip}:{port}","_updateTdxServer"], notSend=True))
                    # 尝试连接服务器并获取数据
                    api = TdxHq_API(heartbeat=False, auto_retry=False)
                    api.connect(ip, port,time_out=3)
                    # 记录请求开始时间
                    requestStart = time.perf_counter()
                    # 获取股票代码sz000001的最新1条日线数据
                    bars = api.get_security_bars(
                        category=8, market=0, code='000001', start=0, count=1
                    )
                    if pd.DataFrame(bars).columns.size < 2:
                        # 数据无效，跳过该服务器
                        continue  
                    # 计算请求耗时
                    requestTime = time.perf_counter() - requestStart
                    # 检测返回数据是否有效（至少包含2列）
                    # 将有效服务器信息添加到列表中
                    ls_validServers.append((requestTime, ip, port))
                except Exception as e:
                    # （Ip,Port）服务器验证失败 (ErrorCode 37.1)
                    print(self.msgEngine.formatMsg("error", f"Failed to validate TDX server {ip}:{port} - ErrorCode 37.1", e,notSend=True))
                    continue
                finally:
                    # 断开连接
                    if callable(getattr(api, 'disconnect', None)):
                        api.disconnect()

            # 根据请求耗时排序并选择最快的服务器
            ls_validServers.sort(key=lambda server: server[0])
            _, ip, port = ls_validServers[0]
            # 尝试连接最快的服务器
            newApi = TdxHq_API(heartbeat=True, auto_retry=True)
            # 加载配置并仅保存请求成功且耗时最短的节点
            data = self.configEngine.load(password=self.configEngine._lastPassword)
            data.setdefault('data', {})['tdxIp'] = ip
            data['data']['tdxPort'] = port
            self.configEngine.saveEncrypted(data, self.configEngine._lastPassword)
            # 替换通达信客户端实例
            oldApi = self.tdxApi
            self.tdxApi = newApi.connect(ip, port)
            # 断开旧的通达信客户端连接
            if oldApi and callable(getattr(oldApi, 'disconnect', None)):
                oldApi.disconnect()

            # 返回True
            return True
        except Exception as e:
            # 更新通达信服务器失败 (ErrorCode 37)
            print(self.msgEngine.formatMsg("error", "Failed to update TDX server - ErrorCode 37", e))
            return False



