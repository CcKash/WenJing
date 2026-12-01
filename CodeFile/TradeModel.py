# TradeModel — 国泰海通客户端 UI 自动化（Windows / pywinauto）
# Copyright (C) 2026 CcKash
#
# 本文件为 WenJing（问荆）的一部分，可在遵守 GNU 通用公共许可证第三版（GPL-3.0-only）
# 的条件下再发布或修改；完整条款见仓库根目录 LICENSE（英文）。中文参考译本见
# LICENSE.zh-CN.md 与 LICENSE.zh-CN.html。
#
# SPDX-License-Identifier: GPL-3.0-only

import pandas as pd
import pywinauto
# windows专属 mac无法导入
import win32con
import win32gui
import win32com
import os
import threading
from functools import wraps



# 国泰海通通财交易端自动化类（pywinauto 操控客户端 UI）
class trade_GTHT():
    # 连接/启动程序APP
    def __init__(self,filePath,userName,passWord,businessDepartment,msgEngine):
        '''
        __init__ 主要用于连接/启动交易系统
        
        :param filePath: 国泰海通通财交易端主程序文件路径
        :param userName: 资金账号（普通）
        :param passWord: 交易密码
        :param businessDepartment: 营业部名称
        :param msgEngine: 消息引擎对象
        '''
        
        # 共享变量
        self.userName = userName
        self.passWord = passWord
        self.businessDepartment = businessDepartment
        self.msgEngine = msgEngine
        self._tradeUiLock = threading.RLock()

        # 定义APP
        self.app_GTHT = pywinauto.Application(backend = 'uia')
        try:
            # 尝试连接
            self.app_GTHT = self.app_GTHT.connect(path = filePath)
        except:
            # 连接失败（窗口没启动；窗口最小化）则启动程序
            self.app_GTHT = self.app_GTHT.start(filePath)
        
        # 验证连接
        try:
            # 验证程序窗口存在
            self.app_GTHT.window(title_re = '国泰海通').wait('ready',timeout = 60)
            print(self.msgEngine.formatMsg('tip','The corresponding trading system connection completed',['Initialization successful','init']))
        except Exception as e:
            # 程序窗口无法获取，交易系统无法连接 (ErrorCode 01)
            print(self.msgEngine.formatMsg('error','The corresponding trading system has not started - ErrorCode 01',e))
            return None
        
        # 统一为核心交易入口增加线程锁，确保并发时按顺序串行执行
        self._initAutoLockMethods()
    # ============ 功能函数 ============
    # 登录账户
    def logIn(self):
        '''
        logIn 主要用于账户登录（登录窗口 - 国泰海通通财）
        '''
        # 尝试登录
        try:
            # 获取登录窗口
            logIn_window = self.app_GTHT.window(title_re = '国泰海通通财',control_type="Pane")
            # 等待登录窗口
            logIn_window.wait('ready')
            # 前置登录窗口（该方法较为稳定）
            self._windowTopMax(window=logIn_window, max=False)
            
            # 输入资金账号
            # 获取资金账号下拉框
            combobox_userName = logIn_window.child_window(title_re=" Down",control_type="ComboBox", found_index=1)
            # 等待控件
            combobox_userName.wait('ready')
            # 点击资金账号下拉框获取焦点（set_focus被屏蔽）
            combobox_userName.click_input()
            # 清空原值
            combobox_userName.type_keys('^a{DELETE}')
            # 键入新值
            combobox_userName.type_keys(self.userName)

            # 输入交易密码
            # 交易密码控件
            edit_passWord = logIn_window.child_window(control_type="Edit",found_index=0)
            # 等待控件
            edit_passWord.wait('ready')
            # 点击获取焦点（set_focus被屏蔽）
            edit_passWord.click_input()
            # 清空原值
            edit_passWord.type_keys('^a{DELETE}')
            # 键入新值
            edit_passWord.type_keys(self.passWord)

            # 点击登录
            # 登录按钮控件
            button_logIn = logIn_window.child_window(title_re="登录", control_type="Button",found_index = 0)
            # 等待控件
            button_logIn.wait('ready')
            # 点击登录按钮
            button_logIn.click()

            # 选择营业部
            try:
                # 获取选择营业部窗口
                selectDepartment_window = logIn_window.window(title_re="选择营业部",control_type="Pane")
                # 等待窗口
                selectDepartment_window.wait('ready')
                
                # 搜索营业部名称
                # 搜索框控件
                edit_select = selectDepartment_window.child_window(control_type="Edit",found_index=0)
                # 等待控件
                edit_select.wait('ready')
                # 点击获取焦点（set_focus被屏蔽）
                edit_select.click_input()
                # 清空原值
                edit_select.type_keys('^a{DELETE}', with_spaces=True)
                # 键入新值
                edit_select.type_keys(self.businessDepartment, with_spaces=True)

                # 选择营业部
                # 选择树控件
                tree_select = selectDepartment_window.child_window(control_type="Tree",found_index = 0)
                # 等待控件
                tree_select.wait('ready')
                # 依据名称选择(select被屏蔽)
                tree_select.get_item([self.businessDepartment]).click_input()

                # 点击确认
                # 确定按钮控件
                button_select = selectDepartment_window.child_window(title_re="确认",control_type="Button",found_index = 0)
                # 等待控件
                button_select.wait('ready')
                # 点击确认按钮
                button_select.click()
            except Exception as e:
                # 选择营业部失败 (ErrorCode 02.1)
                print(self.msgEngine.formatMsg('error','Failed to select the department - ErrorCode 02.1',e))
                return None   
        except Exception as e:
            # 登录失败 (ErrorCode 02)
            print(self.msgEngine.formatMsg('error','Unable to log in successfully - ErrorCode 02',e))
            return None
        
        # 验证登录
        try:
            # 验证程序窗口存在
            self.mainTrade_window = self.app_GTHT.window(title_re = '国泰海通通财 网上交易系统')
            self.mainTrade_window.wait('ready',timeout = 60)
            self._windowTopMax(window=self.mainTrade_window)
            print(self.msgEngine.formatMsg('tip','Successfully logged into the trading system',['Login successful','logIn']))
        except Exception as e:
            # 登录失败 (ErrorCode 02)
            print(self.msgEngine.formatMsg('error','Unable to log in successfully - ErrorCode 02',e))
            return None
    # 解锁系统
    def verifyPassword(self):
        '''
        verifyPassword 主要用于资金密码的验证（锁定窗口 - 国泰海通通财网上交易委托系统）
        '''
        # 尝试验证登录
        try:
            # 获取验证窗口
            verify_window = self.app_GTHT.window(title_re = '国泰海通通财网上交易委托系统',control_type = 'Pane')
            # 等待验证窗口
            verify_window.wait('ready')
            # 前置验证窗口（该方法较为稳定）
            self._windowTopMax(window=verify_window, max=False)
            
            # 输入交易密码
            # 获取交易密码编辑框
            edit_passWord = verify_window.child_window(control_type = 'Edit',found_index = 0)
            # 等待控件
            edit_passWord.wait('ready')
            # 输入交易密码
            # 点击交易密码编辑框获取焦点（set_focus被屏蔽）
            edit_passWord.click_input()
            # 清空原值
            edit_passWord.type_keys('^a{DELETE}', with_spaces=True)
            # 键入新值
            edit_passWord.type_keys(self.passWord, with_spaces=True)

            # 点击确定
            # 获取确定按钮控件
            button_confirm = verify_window.child_window(title_re="确定", control_type="Button")
            # 等待控件
            button_confirm.wait('ready')
            # 点击确定按钮
            button_confirm.click()
            # 打印验证成功信息
            print(self.msgEngine.formatMsg('tip','Transaction password verified successfully',['Verified successfully','verifyPassword']))
        except Exception as e:
            # 无法验证交易密码 (ErrorCode 03)
            print(self.msgEngine.formatMsg('error','Failed to verify transaction password - ErrorCode 03',e))
    # 获取主窗口对象
    def getMainTrade(self):
        '''
        getMainTrade 主要用于获取主交易窗口对象
        '''
        # 获取主交易窗口
        try:
            # 获取主交易窗口
            self.mainTrade_window = self.app_GTHT.window(title_re = '国泰海通通财 网上交易系统')
            # 等待主交易窗口
            self.mainTrade_window.wait('ready',timeout = 60)
            # 前置主交易窗口
            self._windowTopMax(window=self.mainTrade_window)
            # 打印获取主交易窗口成功信息
            print(self.msgEngine.formatMsg('tip','Transaction window acquired successfully',['Retrieved successfully','getMainTrade']))
        except Exception as e:
            # 无法获取主交易窗口 (ErrorCode 04)
            print(self.msgEngine.formatMsg('error','Unable to access the trading window - ErrorCode 04',e))
            return None
     # 确认虚拟机环境
    # 确认虚拟机环境
    def confirmVirtualMachine(self):
        '''
        confirmVirtualMachine 主要用于确认虚拟机环境（避免程序卡在虚拟机确认窗口）
        '''
        # 尝试确认虚拟机环境
        try:
            # 获取虚拟机提示窗口
            virtualMachine_window = self.app_GTHT.window(title_re = '环境',control_type="Pane")
            # 等待虚拟机提示窗口
            virtualMachine_window.wait('ready',timeout = 60)
            # 获取确定按钮控件
            button_confirm = virtualMachine_window.child_window(title_re="确定", control_type="Button")
            # 等待控件
            button_confirm.wait('ready')
            # 点击确定按钮
            button_confirm.click()
            # 打印确认虚拟机环境成功信息
            print(self.msgEngine.formatMsg('tip','Virtual machine environment confirmed successfully',['Confirmed successfully','confirmVirtualMachine']))
        except Exception as e:
            # 无法确定虚拟机环境 (ErrorCode 30)
            print(self.msgEngine.formatMsg('error','Unable to confirm virtual machine environment - ErrorCode 30',e))
            return None
    # 以下操作全在主交易窗口（对象在LogIn/getMainTrade中取得）
    # 获取持仓细节
    def getPosition(self,autoLock = True):
        '''
        getPosition 主要用于获取当前持仓细节（持仓过多时可能获取不全）

        :param autoLock: 是否自动锁定系统
        '''
        # 尝试获取持仓细节
        try:
            # 如果需要锁定系统
            if autoLock:
                # 解锁系统
                self.verifyPassword()
            # 前置主交易窗口
            self._windowTopMax(window=self.mainTrade_window)
            # 进入资金页面
            # 资金标签页控件
            checkbox_moneyMsg = self.mainTrade_window.child_window(title_re="资金", control_type="CheckBox", found_index=0)
            # 等待控件
            checkbox_moneyMsg.wait('ready')
            # 点击资金标签页控件
            checkbox_moneyMsg.click_input()

            # 进入持仓标签页
            # 持仓标签页控件
            item_position = self.mainTrade_window.child_window(title_re="持仓", control_type="TabItem", found_index=0)
            # 等待控件
            item_position.wait('ready')
            # 点击持仓标签页控件
            item_position.click_input()
            
            # 获取持仓dataframe
            # 持仓树控件
            tree_position = self.mainTrade_window.child_window(control_type="Tree", found_index=0)
            # 等待控件
            tree_position.wait('ready')
            # 获取列头信息
            # 定于列头列表
            headers = []
            # 获取列头子项
            header_items = tree_position.children(control_type="Header")
            # 获取列头列表
            for i, header in enumerate(header_items):
                header_text = header.window_text()
                headers.append(header_text)
            # 获取数据行
            # 获取数据子项
            tree_items = tree_position.children(control_type="TreeItem")
            # 计算列头数量
            lenth_headers = len(headers)
            # 定义数据列表
            data_rows = []
            # 获取数据行
            for i in range(0, len(tree_items), lenth_headers):
                row_data = []
                # 获取一行数据
                for j in range(lenth_headers):
                    if i + j < len(tree_items):
                        cell_text = tree_items[i + j].window_text()
                        row_data.append(cell_text)
                # 某些行可能缺列/多列：补齐/截断，避免 DataFrame 列数断言失败
                if len(row_data) < lenth_headers:
                    row_data.extend([None] * (lenth_headers - len(row_data)))
                elif len(row_data) > lenth_headers:
                    row_data = row_data[:lenth_headers]
                # 添加行数据
                data_rows.append(row_data)
            
            # 转换为DataFrame并返回
            df_result = pd.DataFrame(data_rows, columns=headers)
            # 打印获取持仓细节成功信息
            print(self.msgEngine.formatMsg('tip','Position details retrieved successfully',[df_result,'getPosition']))
            return df_result
        except Exception as e:
            # 无法获取持仓细节 (ErrorCode 05)
            print(self.msgEngine.formatMsg('error','Unable to retrieve position details - ErrorCode 05',e))
            return pd.DataFrame()
        finally:
            if autoLock:
                # 锁定系统
                self.lockTrade()
    # 获取委托细节
    def getOrder(self,autoLock = True):
        '''
        getOrder 主要用于获取当前委托细节（委托过多时可能获取不全）

        :param autoLock: 是否自动锁定系统
        '''
        # 尝试获取委托细节
        try:
            if autoLock:
                # 解锁系统
                self.verifyPassword()
            # 前置主交易窗口
            self._windowTopMax(window=self.mainTrade_window)

            # 进入撤单页面
            # 撤单标签页控件
            checkbox_withDrawal = self.mainTrade_window.child_window(title_re="撤单", control_type="CheckBox", found_index=0)
            # 等待控件
            checkbox_withDrawal.wait('ready')
            # 点击撤单标签页控件
            checkbox_withDrawal.click_input()

            # 获取委托dataframe
            # 委托树控件
            tree_Order = self.mainTrade_window.child_window(control_type="Tree", found_index=0)
            # 等待控件
            tree_Order.wait('ready')
            # 获取列头信息
            # 定于列头列表
            headers = []
            # 获取列头子项
            header_items = tree_Order.children(control_type="Header")
            # 获取列头列表
            for i, header in enumerate(header_items):
                header_text = header.window_text()
                headers.append(header_text)
            # 获取数据行
            # 获取数据子项
            tree_items = tree_Order.children(control_type="TreeItem")
            # 计算列头数量
            lenth_headers = len(headers)
            # 定义数据列表
            data_rows = []
            # 获取数据行
            for i in range(0, len(tree_items), lenth_headers):
                row_data = []
                # 获取一行数据
                for j in range(lenth_headers):
                    if i + j < len(tree_items):
                        cell_text = tree_items[i + j].window_text()
                        row_data.append(cell_text)
                # 某些行可能缺列/多列：补齐/截断，避免 DataFrame 列数断言失败
                if len(row_data) < lenth_headers:
                    row_data.extend([None] * (lenth_headers - len(row_data)))
                elif len(row_data) > lenth_headers:
                    row_data = row_data[:lenth_headers]
                # 添加行数据
                data_rows.append(row_data)
                
            # 转换为DataFrame并返回
            df_result = pd.DataFrame(data_rows, columns=headers)
            # 打印获取委托细节成功信息
            print(self.msgEngine.formatMsg('tip','Order details retrieved successfully',[df_result,'getOrder']))
            return df_result
        except Exception as e:
            # 无法获取委托细节 (ErrorCode 06)
            print(self.msgEngine.formatMsg('error','Unable to retrieve Order details - ErrorCode 06',e))
            return pd.DataFrame()
        finally:
            if autoLock:
                # 锁定系统
                self.lockTrade()
    # 获取资金细节
    def getMoney(self,autoLock = True):
        '''
        getMoney 主要用于获取当前资金细节（由于是人工一一匹配，容错率低）

        :param autoLock: 是否自动锁定系统
        '''
        # 尝试获取资金细节
        try:
            # 如果需要锁定系统
            if autoLock:
                # 解锁系统
                self.verifyPassword()
            # 前置主交易窗口
            self._windowTopMax(window=self.mainTrade_window)

            # 进入资金页面
            # 资金标签页控件
            checkbox_moneyMsg = self.mainTrade_window.child_window(title_re="资金", control_type="CheckBox", found_index=0)
            # 等待控件
            checkbox_moneyMsg.wait('ready')
            # 点击资金标签页控件
            checkbox_moneyMsg.click_input()

            # 进入持仓标签页
            # 持仓(W)标签页控件
            item_position = self.mainTrade_window.child_window(title_re="持仓", control_type="TabItem", found_index=1)
            # 等待控件
            item_position.wait('ready')
            # 点击持仓(W)标签页控件
            item_position.click_input()
            
            # 获取资金情况
            # 获取持仓页面所有文本控件(该方法可能容错低 后期应该改进)
            # 定位指定custom
            custom_position = self.mainTrade_window.child_window(control_type="Pane", found_index=3)\
            .child_window(control_type="Custom", found_index=0)\
            .child_window(control_type="Custom", found_index=0)
            # 获取所有标签（name 和 value）
            all_statics = custom_position.descendants(control_type="Text")
            # 定义列表（需要硬性对应）
            ls_moneyName = []
            ls_originValue = []
            # 根据:分类name和value
            for a_statics in all_statics:
                content = str(a_statics.window_text())
                if ':' in content:
                    ls_moneyName.append(content)
                else:
                    ls_originValue.append(content)
            # 根据顺序寻找值
            # 定义配对字典（需要人工确定）
            dict_mate = {
                '浮动盈亏:':2,
                '当日盈亏:':5,
                '总市值:':3,
                '可取资金:':0,
                '可用资金:':4,
                '总资产:':1,
                '在途:':6
            }
            # 定义正确顺序的列表值
            ls_moneyValue = []
            # 匹配正确的值
            for a_name in ls_moneyName:
                ls_moneyValue.append(ls_originValue[dict_mate.get(a_name)])
            
            #转化为dataframe并返回
            df_result = pd.DataFrame()
            df_result['Name'] = ls_moneyName
            df_result['Value'] = ls_moneyValue
            # 打印获取资金细节成功信息
            print(self.msgEngine.formatMsg('tip','Money details retrieved successfully',[df_result,'getMoney']))
            return df_result
        except Exception as e:
            # 无法获取资金细节 (ErrorCode 07)
            print(self.msgEngine.formatMsg('error','Unable to retrieve Money details - ErrorCode 07',e))
            return pd.DataFrame()
        finally:
            if autoLock:
                # 锁定系统
                self.lockTrade()
    # 委托买入
    def orderBuy(self,stockCode,buyPrice,buyAmount,autoLock = True):
        '''
        orderBuy 主要用于委托买入

        :param stockCode: 股票代码
        :param buyPrice: 购买价格
        :param buyAmount: 购买数量
        :param autoLock: 是否自动锁定系统
        '''
        # 尝试委托买入
        try:
            if autoLock:
                # 解锁系统
                self.verifyPassword()

            # 前置主交易窗口
            self._windowTopMax(window=self.mainTrade_window)

            # 进入买入页面
            # 买入标签页控件
            checkbox_buy = self.mainTrade_window.child_window(title_re="买入", control_type="CheckBox", found_index=0)
            # 等待控件
            checkbox_buy.wait('ready')
            # 点击买入标签页控件
            checkbox_buy.click_input()

            # 填写股票代码
            # 股票代码编辑框控件
            edit_stockCode = self.mainTrade_window.child_window(control_type="Edit", found_index=0)
            # 等待控件
            edit_stockCode.wait('ready')
            # 点击输入股票代码
            edit_stockCode.click_input()
            # 清空原值
            edit_stockCode.type_keys('^a{DELETE}')
            # 键入股票代码
            edit_stockCode.type_keys(stockCode)

            # 填写购买价格
            # 价格沙网控件
            spinner_buyPrice =  self.mainTrade_window.child_window(control_type="Spinner", found_index=0)
            # 等待控件
            spinner_buyPrice.wait('ready')
            # 点击输入股票代码
            spinner_buyPrice.click_input()
            # 清空原值
            spinner_buyPrice.type_keys('^a{DELETE}')
            # 键入购买价格
            spinner_buyPrice.type_keys(buyPrice)

            # 填写购买数量
            # 数量沙网控件
            spinner_buyAmount =  self.mainTrade_window.child_window(control_type="Spinner", found_index=1)
            # 等待控件
            spinner_buyAmount.wait('ready')
            # 点击输入购买数量
            spinner_buyAmount.click_input()
            # 清空原值
            spinner_buyAmount.type_keys('^a{DELETE}')
            # 键入购买数量
            spinner_buyAmount.type_keys(buyAmount)

            # 点击买入
            # 买入按钮控件
            button_buy =  self.mainTrade_window.child_window(title_re = '买入',control_type="Button", found_index=0)
            # 等待控件
            button_buy.wait('ready')
            # 点击买入按钮
            button_buy.click()

            # 确认买入
            try:
                # 获取买入交易确认窗口
                buyConfirmed_window = self.app_GTHT.window(title_re = '买入交易确认',control_type="Pane")
                # 等待窗口
                buyConfirmed_window.wait('ready')
                # 获取确认信息
                text_buyConfirmed = buyConfirmed_window.child_window(control_type="Text", found_index=2)
                # 等待控件并打印
                text_buyConfirmed.wait('ready')
                print(self.msgEngine.formatMsg('tip','Transaction operation return message (already confirmed)',[text_buyConfirmed.window_text(),'orderBuy buyConfirmed']))
                # 点击确认按钮
                button_buyConfirm = buyConfirmed_window.child_window(title_re = '确认',control_type="Button", found_index=0)
                # 等待控件
                button_buyConfirm.wait('ready')
                # 点击确认
                button_buyConfirm.click()
            except:
                # 确认提示信息
                try:
                    # 查看提示信息内容
                    # 获取提示信息窗口
                    tip_window = self.app_GTHT.window(title_re = '提示信息',control_type="Pane")
                    # 等待控件
                    tip_window.wait('ready')
                    # 获取提示信息文本控件
                    text_tip = tip_window.child_window(control_type="Text", found_index=0)
                    # 等待控件并打印
                    text_tip.wait('ready')
                    print(self.msgEngine.formatMsg('tip','Transaction operation return message (already confirmed)',[str(text_tip.window_text()),'orderBuy tipConfirmed']))
                    # 点击确认按钮
                    button_confirm = tip_window.child_window(title_re = '确定',control_type="Button", found_index=0)
                    # 等待控件
                    button_confirm.wait('ready')
                    # 点击确认
                    button_confirm.click()
                except Exception as e:
                    # 确认提示信息失败 (ErrorCode 08.1)
                    print(self.msgEngine.formatMsg('error','Failed to get tooltip window details - ErrorCode 08.1',e))
                
                # 确认交易信息
                # 获取买入交易确认窗口
                buyConfirmed_window = self.app_GTHT.window(title_re = '买入交易确认',control_type="Pane")
                # 等待窗口
                buyConfirmed_window.wait('ready')
                # 获取确认信息
                text_buyConfirmed = buyConfirmed_window.child_window(control_type="Text", found_index=2)
                # 等待控件并打印
                text_buyConfirmed.wait('ready')
                print(self.msgEngine.formatMsg('tip','Transaction operation return message (already confirmed)',[str(text_buyConfirmed.window_text()),'orderBuy buyConfirmed']))
                # 点击确认按钮
                button_buyConfirm = buyConfirmed_window.child_window(title_re = '确认',control_type="Button", found_index=0)
                # 等待控件
                button_buyConfirm.wait('ready')
                # 点击确认
                button_buyConfirm.click()
            

            
            # 获取返回信息
            try:
                # 查看返回信息内容
                # 获取股票交易确认窗口
                return_window = self.app_GTHT.window(title_re = '股票交易下单',control_type="Pane")
                # 等待控件
                return_window.wait('ready')
                # 获取提示信息文本控件
                text_return = return_window.child_window(control_type="Text", found_index=0)
                # 等待控件并打印
                text_return.wait('ready')
                print(self.msgEngine.formatMsg('tip','Transaction operation return message (already confirmed)',[str(text_return.window_text()),'orderBuy returnConfirmed']))
                # 点击确定按钮
                button_returnConfirm = return_window.child_window(title_re = '确定',control_type="Button", found_index=0)
                # 等待控件
                button_returnConfirm.wait('ready')
                # 点击确认
                button_returnConfirm.click()
            except Exception as e:
                # 获取返回信息失败 (ErrorCode 08.2)
                print(self.msgEngine.formatMsg('error','Unable to retrieve response information - ErrorCode 08.2',e))
            
            # 打印委托买入成功信息
            print(self.msgEngine.formatMsg('important','Ordered buy completed',['Order completed','orderBuy']))
        except Exception as e:
            # 委托购买失败 (ErrorCode 08)
            print(self.msgEngine.formatMsg('error','Failed to place purchase order - ErrorCode 08',e))
        finally:
            if autoLock:
                # 锁定系统
                self.lockTrade()
    # 委托卖出
    def orderSell(self,stockCode,sellPrice,sellAmount,autoLock = True):
        '''
        orderSell 主要用于委托卖出

        :param stockCode: 股票代码
        :param sellPrice: 卖出价格
        :param sellAmount: 卖出数量
        :param autoLock: 是否自动锁定系统
        '''
        # 尝试委托卖出
        try:
            if autoLock:
                # 解锁系统
                self.verifyPassword()
            # 前置主交易窗口
            self._windowTopMax(window=self.mainTrade_window)

            # 进入卖出页面
            # 卖出标签页控件
            checkbox_sell = self.mainTrade_window.child_window(title_re="卖出", control_type="CheckBox", found_index=0)
            # 等待控件
            checkbox_sell.wait('ready')
            # 点击卖出标签页控件
            checkbox_sell.click_input()

            # 填写股票代码
            # 股票代码编辑框控件
            edit_stockCode = self.mainTrade_window.child_window(control_type="Edit", found_index=0)
            # 等待控件
            edit_stockCode.wait('ready')
            # 点击输入股票代码
            edit_stockCode.click_input()
            # 清空原值
            edit_stockCode.type_keys('^a{DELETE}')
            # 键入股票代码
            edit_stockCode.type_keys(stockCode)

            # 填写卖出价格
            # 价格沙网控件
            spinner_sellPrice =  self.mainTrade_window.child_window(control_type="Spinner", found_index=0)
            # 等待控件
            spinner_sellPrice.wait('ready')
            # 点击输入股票代码
            spinner_sellPrice.click_input()
            # 清空原值
            spinner_sellPrice.type_keys('^a{DELETE}')
            # 键入购买价格
            spinner_sellPrice.type_keys(sellPrice)

            # 填写卖出数量
            # 数量沙网控件
            spinner_sellAmount =  self.mainTrade_window.child_window(control_type="Spinner", found_index=1)
            # 等待控件
            spinner_sellAmount.wait('ready')
            # 点击输入购买数量
            spinner_sellAmount.click_input()
            # 清空原值
            spinner_sellAmount.type_keys('^a{DELETE}')
            # 键入购买数量
            spinner_sellAmount.type_keys(sellAmount)

            # 点击买入
            # 买入按钮控件
            button_sell =  self.mainTrade_window.child_window(title_re = '卖出',control_type="Button", found_index=0)
            # 等待控件
            button_sell.wait('ready')
            # 点击买入按钮
            button_sell.click()


            try:
                # 获取卖出交易确认窗口
                sellConfirmed_window = self.app_GTHT.window(title_re = '卖出交易确认',control_type="Pane")
                # 等待窗口
                sellConfirmed_window.wait('ready')
                # 获取确认信息
                text_sellConfirmed = sellConfirmed_window.child_window(control_type="Text", found_index=2)
                # 等待控件并打印
                text_sellConfirmed.wait('ready')
                print(self.msgEngine.formatMsg('tip','Transaction operation return message (already confirmed)',[str(text_sellConfirmed.window_text()),'orderSell SellConfirmed']))
                # 点击确认按钮
                button_buyConfirm = sellConfirmed_window.child_window(title_re = '确认',control_type="Button", found_index=0)
                # 等待控件
                button_buyConfirm.wait('ready')
                # 点击确认
                button_buyConfirm.click()
            except:
                # 确认提示信息
                try:
                    # 查看提示信息内容
                    # 获取提示信息窗口
                    tip_window = self.app_GTHT.window(title_re = '提示信息',control_type="Pane")
                    # 等待控件
                    tip_window.wait('ready')
                    # 获取提示信息文本控件
                    text_tip = tip_window.child_window(control_type="Text", found_index=0)
                    # 等待控件并打印
                    text_tip.wait('ready')
                    print(self.msgEngine.formatMsg('tip','Transaction operation return message (already confirmed)',[str(text_tip.window_text()),'orderSell tipConfirmed']))
                    # 点击确认按钮
                    button_confirm = tip_window.child_window(title_re = '确定',control_type="Button", found_index=0)
                    # 等待控件
                    button_confirm.wait('ready')
                    # 点击确认
                    button_confirm.click()
                except Exception as e:
                    # 确认提示信息失败 (ErrorCode 09.1)
                    print(self.msgEngine.formatMsg('error','Failed to get tooltip window details - ErrorCode 09.1',e))
                
                # 确认卖出信息
                # 获取卖出交易确认窗口
                sellConfirmed_window = self.app_GTHT.window(title_re = '卖出交易确认',control_type="Pane")
                # 等待窗口
                sellConfirmed_window.wait('ready')
                # 获取确认信息
                text_sellConfirmed = sellConfirmed_window.child_window(control_type="Text", found_index=2)
                # 等待控件并打印
                text_sellConfirmed.wait('ready')
                print(self.msgEngine.formatMsg('tip','Transaction operation return message (already confirmed)',[str(text_sellConfirmed.window_text()),'orderSell SellConfirmed']))
                # 点击确认按钮
                button_buyConfirm = sellConfirmed_window.child_window(title_re = '确认',control_type="Button", found_index=0)
                # 等待控件
                button_buyConfirm.wait('ready')
                # 点击确认
                button_buyConfirm.click()
            

            # 获取返回信息
            try:
                # 查看返回信息内容
                # 获取股票交易确认窗口
                return_window = self.app_GTHT.window(title_re = '股票交易下单',control_type="Pane")
                # 等待控件
                return_window.wait('ready')
                # 获取提示信息文本控件
                text_return = return_window.child_window(control_type="Text", found_index=0)
                # 等待控件并打印
                text_return.wait('ready')
                print(self.msgEngine.formatMsg('tip','Transaction operation return message (already confirmed)',[str(text_return.window_text()),'orderSell returnConfirmed']))
                # 点击确定按钮
                button_returnConfirm = return_window.child_window(title_re = '确定',control_type="Button", found_index=0)
                # 等待控件
                button_returnConfirm.wait('ready')
                # 点击确认
                button_returnConfirm.click()
            except Exception as e:
                # 获取返回信息失败 (ErrorCode 09.2)
                print(self.msgEngine.formatMsg('error','Unable to retrieve response information - ErrorCode 09.2',e))
            
            # 打印委托卖出成功信息
            print(self.msgEngine.formatMsg('important','Ordered sell completed',['Order completed','orderSell']))
        except Exception as e:
            # 委托卖出失败 (ErrorCode 09)
            print(self.msgEngine.formatMsg('error','Failed to place sell order - ErrorCode 09',e))
        finally:
            if autoLock:
                # 锁定系统
                self.lockTrade()
    # 撤单
    def cancelOrder(self,stockCode,autoLock = True):
        '''
        cancelOrder 主要用于撤单

        :param stockCode: 股票代码
        :param autoLock: 是否自动锁定系统
        '''
        # 尝试撤单
        try:
            if autoLock:
                # 解锁系统
                self.verifyPassword()
            # 前置主交易窗口
            self._windowTopMax(window=self.mainTrade_window)
            # 进入撤单页面
            # 撤单标签页控件
            checkbox_withDrawal = self.mainTrade_window.child_window(title_re="撤单", control_type="CheckBox", found_index=0)
            # 等待控件
            checkbox_withDrawal.wait('ready')
            # 点击撤单标签页控件
            checkbox_withDrawal.click_input()

            # 选择委托行
            # 委托树控件
            tree_Order = self.mainTrade_window.child_window(control_type="Tree", found_index=0)
            # 等待控件
            tree_Order.wait('ready')
            # 依据代码选择委托
            tree_Order.get_item([stockCode]).double_click_input()


            # 获取股票撤单确认窗口
            window_cancelOrder = self.app_GTHT.window(title_re = '股票撤单',control_type="Pane")
            # 等待控件
            window_cancelOrder.wait('ready')
            # 获取确认按钮
            button_cancelConfirm=window_cancelOrder.child_window(title_re="确定",control_type="Button",found_index = 0)
            # 等待控件
            button_cancelConfirm.wait('ready')
            # 点击确认
            button_cancelConfirm.click()

            # 获取提示窗口
            window_cancelTip = self.app_GTHT.window(title_re = '提示',control_type="Pane")
            # 等待控件
            window_cancelTip.wait('ready')
            # 获取确认按钮
            button_tipConfirm=window_cancelTip.child_window(title_re="确定",control_type="Button",found_index = 0)
            # 等待控件
            button_tipConfirm.wait('ready')
            # 点击确认
            button_tipConfirm.click()

            # 打印撤单成功信息
            print(self.msgEngine.formatMsg('important','Order cancelled successfully',['Order cancelled successfully','cancelOrder']))
        except Exception as e:
            # 撤单失败 (ErrorCode 31)
            print(self.msgEngine.formatMsg('error','Failed to cancel order - ErrorCode 31',e))
        finally:
            if autoLock:
                # 锁定系统
                self.lockTrade()
    # 锁定系统
    def lockTrade(self):
        '''
        lockTrade 主要用于锁定系统
        '''
        # 尝试锁定系统
        try:
            # 前置主交易窗口
            self._windowTopMax(window=self.mainTrade_window)

            # 锁屏按钮控件
            button_lockScreen = self.mainTrade_window.child_window(title_re="锁屏", control_type="Button", found_index=0)
            # 等待控件
            button_lockScreen.wait('ready')
            # 点击锁屏按钮
            button_lockScreen.click()
            # 打印锁定系统成功信息
            print(self.msgEngine.formatMsg('tip','Trading system locked successfully',['locked successful','lockTrade']))
        except Exception as e:
            # 无法锁定交易系统 (ErrorCode 10)
            print(self.msgEngine.formatMsg('error','Unable to lock the trading system - ErrorCode 10',e))
            pass 
    # 更新个人信息
    def updatePersonalInfo(self,autoLock = True):
        '''
        updatePersonalInfo 主要用于更新个人信息

        :param autoLock: 是否自动锁定系统
        '''
        # 尝试更新个人信息
        try:
            if autoLock:
                # 解锁系统
                self.verifyPassword()
            # 获取持仓细节
            df_Position = self.getPosition(autoLock=False)
            # 获取委托细节
            df_Order = self.getOrder(autoLock=False)
            # 获取资金细节
            df_Money = self.getMoney(autoLock=False)
            # 定义原子写入函数
            def _atomicToCsv(df, finalPath: str):
                tmpPath = finalPath + ".tmp"
                df.to_csv(tmpPath, index=False, encoding='utf-8-sig')
                os.replace(tmpPath, finalPath)

            # 原子写入个人信息
            _atomicToCsv(df_Position, 'SaveFile//PersonalInfo_Position.csv')
            _atomicToCsv(df_Order, 'SaveFile//PersonalInfo_Order.csv')
            _atomicToCsv(df_Money, 'SaveFile//PersonalInfo_Money.csv')
            # 打印更新个人信息成功信息
            print(self.msgEngine.formatMsg('tip','Personal information updated successfully',['Updated successfully','updatePersonalInfo']))
        except Exception as e:
            # 更新个人信息失败 (ErrorCode 25)
            print(self.msgEngine.formatMsg('error','Failed to update personal information - ErrorCode 25',e))
        finally:
            if autoLock:
                # 锁定系统
                self.lockTrade()
    # ============ 辅助函数 ============
    # 将窗口置前台（并可选最大化）
    def _windowTopMax(self, window, top = True, max = True):
        '''
        _windowTopMax 主要用于将窗口置前台（并可选最大化）

        :param window: 窗口对象
        :param top: 是否置前台
        :param max: 是否最大化
        '''
        # 尝试将窗口置前台
        hwnd = window.handle
        shell = win32com.client.Dispatch("WScript.Shell")
        shell.SendKeys('%')
        if top:
            win32gui.SetForegroundWindow(hwnd)
        if max:
            pywinauto.win32functions.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
    # 自动锁定包装函数
    def _autoLockWrap(self, a_func):
        '''
        _autoLockWrap 主要用于自动锁定包装函数

        :param a_func: 函数对象
        '''
        # 定义自动锁定包装函数
        @wraps(a_func)
        # 定义自动锁定包装函数
        def wrapper(*args, **kwargs):
            # 使用线程锁
            with self._tradeUiLock:
                # 执行函数
                return a_func(*args, **kwargs)
        # 返回自动锁定包装函数
        return wrapper
    # 初始化自动锁定方法
    def _initAutoLockMethods(self):
        '''
        _initAutoLockMethods 主要用于初始化自动锁定方法
        '''
        # 定义需要自动锁定的方法
        ls_guardedMethods = [
            'logIn',
            'verifyPassword',
            'getMainTrade',
            'getPosition',
            'getOrder',
            'getMoney',
            'orderBuy',
            'orderSell',
            'lockTrade',
            'updatePersonalInfo',
            'cancelOrder',
        ]
        # 遍历需要自动锁定的方法
        for a_methodName in ls_guardedMethods:
            # 获取方法
            a_method = getattr(self, a_methodName, None)
            # 如果方法存在
            if a_method is not None:
                # 设置方法
                setattr(self, a_methodName, self._autoLockWrap(a_method))


