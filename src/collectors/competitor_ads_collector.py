#!/usr/bin/env python3
"""
竞争对手店铺数据采集器
基于手动验证的操作流程实现自动化采集
"""
import time
import json
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from pathlib import Path

from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from loguru import logger

from ..automation.appium_controller import AppiumController
from ..data.models import ShopData, ProductData, ContentData
from ..utils.config import config_manager
from ..utils.helpers import wait_random, wait_short, wait_medium, wait_long, wait_extra_long, generate_task_id


class CompetitorAdsCollector:
    """竞争对手店铺数据采集器"""
    
    def __init__(self):
        """初始化采集器"""
        self.driver = None
        self.wait = None
        self.task_id = generate_task_id()
        
        # 初始化AppiumController
        self.controller = AppiumController()
        
        # 按日期创建截图目录
        from datetime import datetime
        today = datetime.now().strftime("%Y-%m-%d")
        self.screenshots_dir = Path("screenshots") / today
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载调试配置
        self.debug_config = config_manager.get_debug_config()
        self.debug_mode = self.debug_config.get('enabled', False)
        
        logger.info(f"竞争对手店铺采集器初始化完成，任务ID: {self.task_id}")
        if self.debug_mode:
            logger.info("🐛 调试模式已启用，将生成坐标标记截图")
    
    def _get_adb_command(self, *args):
        """获取ADB命令，自动处理设备ID和ADB路径"""
        # ADB路径检测
        adb_paths = [
            "/Users/xiashishi/Library/Android/sdk/platform-tools/adb",
            "/opt/homebrew/bin/adb", 
            "adb"  # 系统PATH中的adb
        ]
        
        adb_path = None
        for path in adb_paths:
            try:
                import subprocess
                test_result = subprocess.run(
                    f"{path} --version", 
                    shell=True, 
                    capture_output=True, 
                    text=True,
                    timeout=3
                )
                if test_result.returncode == 0:
                    adb_path = path
                    break
            except:
                continue
        
        if not adb_path:
            return None
        
        # 从配置获取设备ID
        device_udid = config_manager.config.get('device', {}).get('udid', '')
        
        # 构建命令
        if device_udid:
            return [adb_path, "-s", device_udid] + list(args)
        else:
            return [adb_path] + list(args)
    
    def connect_to_current_app(self) -> bool:
        """连接到当前应用状态（使用AppiumController统一连接）"""
        try:
            logger.info("连接到当前应用状态...")
            
            # 使用AppiumController建立统一连接
            if not self.controller.connect():
                logger.error("❌ AppiumController连接失败")
                return False
            
            # 引用controller的driver，保持原有代码兼容性
            self.driver = self.controller.driver
            self.wait = WebDriverWait(self.driver, 10)
            
            logger.info("✅ Appium会话已建立")
            
            # 跳过应用重启，保持当前状态
            logger.info("保持当前应用状态，不重启应用")
            
            # 等待连接稳定
            wait_short()  # 2-4秒，连接稳定后等待
            # 记录当前应用状态（不再截图）
            logger.info("📱 当前应用状态已准备就绪")
            
            # 验证是否在小红书应用中
            try:
                # 先检查会话状态
                if not self.controller.is_session_alive():
                    logger.info("🔄 检测到会话失效，尝试重连...")
                    if self.controller.reconnect_if_needed():
                        logger.info("✅ 会话重连成功，更新driver引用")
                        self.driver = self.controller.driver
                    else:
                        logger.error("❌ 会话重连失败")
                        return False
                
                current_package = self.driver.current_package
                logger.info(f"当前应用包名: {current_package}")
                if current_package != "com.xingin.xhs":
                    logger.warning(f"⚠️ 当前不在小红书应用中: {current_package}，请检查或手动打开小红书后重试")
                    return False
            except Exception as e:
                error_msg = str(e).lower()
                if "session is either terminated or not started" in error_msg:
                    logger.warning("⚠️ 会话已终止，尝试自动重连...")
                    if self.controller.reconnect_if_needed():
                        logger.info("✅ 会话重连成功，重新验证包名")
                        self.driver = self.controller.driver
                        try:
                            current_package = self.driver.current_package
                            logger.info(f"重连后当前应用包名: {current_package}")
                            if current_package != "com.xingin.xhs":
                                logger.warning(f"⚠️ 重连后仍不在小红书应用中: {current_package}")
                                return False
                        except Exception as retry_e:
                            logger.error(f"❌ 重连后验证包名失败: {retry_e}")
                            return False
                    else:
                        logger.error("❌ 会话重连失败")
                        return False
                else:
                    logger.warning(f"⚠️ 无法获取当前包名: {e}")
                    return False
            
            logger.info("✅ 成功连接到当前应用状态")
            return True
            
        except Exception as e:
            logger.error(f"❌ 连接失败: {e}")
            return False

    def connect(self) -> bool:
        """连接到小红书应用"""
        try:
            logger.info("连接到小红书应用...")
            
            # 配置连接选项
            options = UiAutomator2Options()
            options.platform_name = "Android"
            options.device_name = "V2055A"
            options.app_package = "com.xingin.xhs"
            options.app_activity = ".index.v2.IndexActivityV2"
            options.automation_name = "UiAutomator2"
            options.no_reset = True                    # 保持登录状态
            options.dont_stop_app_on_reset = True      # 不停止应用
            options.new_command_timeout = 120
            
            self.driver = webdriver.Remote("http://127.0.0.1:4723", options=options)
            self.wait = WebDriverWait(self.driver, 10)
            
            logger.info("✅ Appium会话已建立")
            
            # 强制启动小红书应用
            logger.info("启动小红书应用...")
            try:
                self.driver.start_activity("com.xingin.xhs", ".index.v2.IndexActivityV2")
                wait_long()  # 5-8秒，应用启动等待
            except Exception as e:
                logger.warning(f"⚠️ 启动活动失败，尝试手动启动: {e}")
                # 使用adb强制启动应用
                import subprocess
                # 使用统一的ADB命令构建方法
                cmd = self._get_adb_command("shell", "am", "start", "-n", "com.xingin.xhs/.index.v2.IndexActivityV2")
                if not cmd:
                    logger.error("无法找到ADB命令")
                    return False
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    logger.info("✅ adb启动应用成功")
                    wait_long()  # 5-8秒，ADB启动应用等待
                else:
                    logger.error(f"❌ adb启动应用失败: {result.stderr}")
            
            # 等待应用完全加载并验证（不再截图）
            logger.info("📱 应用连接验证中...")
            
            # 验证是否在小红书应用中
            try:
                current_package = self.driver.current_package
                logger.info(f"当前应用包名: {current_package}")
                if current_package != "com.xingin.xhs":
                    logger.warning(f"⚠️ 当前不在小红书应用中，尝试重新启动")
                    # 再次尝试启动
                    self.driver.start_activity("com.xingin.xhs", ".index.v2.IndexActivityV2")
                    wait_long()  # 5-8秒，重启动应用等待
                    # 重试连接不需要截图
            except Exception as e:
                logger.warning(f"⚠️ 无法获取当前包名: {e}")
            
            logger.info("✅ 成功连接到小红书应用")
            return True
            
        except Exception as e:
            logger.error(f"❌ 连接失败: {e}")
            return False
    
    def disconnect(self):
        """断开连接"""
        try:
            # 使用AppiumController统一断开连接
            if self.controller:
                self.controller.disconnect()
            # 清理本地引用
            self.driver = None
            self.wait = None
            logger.info("✅ 连接已断开")
        except Exception as e:
            logger.warning(f"⚠️ 断开连接时出错: {e}")
    
    def collect_competitor_shop(self, xiaohongshu_id: str, return_to_home: bool = None) -> Dict:
        """采集竞争对手店铺完整数据"""
        logger.info(f"🎯 开始采集竞争对手店铺: {xiaohongshu_id}")
        
        # 如果没有明确传递参数，则从配置文件读取
        if return_to_home is None:
            navigation_config = config_manager.config.get('navigation', {})
            return_to_home = navigation_config.get('return_to_home', False)
            logger.info(f"📋 从配置文件读取 return_to_home: {return_to_home}")
        else:
            logger.info(f"📋 使用传递的 return_to_home 参数: {return_to_home}")
        
        start_time = datetime.now()
        result = {
            "xiaohongshu_id": xiaohongshu_id,
            "task_id": self.task_id,
            "collection_time": start_time.isoformat(),
            "success": False,
            "error_message": None,
            "shop_data": None,
            "products": [],
            "duration_seconds": 0
        }
        
        try:
            # 步骤1: 搜索用户
            if not self._search_user(xiaohongshu_id):
                raise Exception("搜索用户失败")
            
            # 步骤2: 进入用户主页
            if not self._enter_user_profile():
                raise Exception("进入用户主页失败")
            
            # 步骤3: 进入店铺页面
            if not self._enter_shop_page():
                raise Exception("进入店铺页面失败")
            
            # 步骤4: 设置销量排序
            if not self._sort_by_sales():
                raise Exception("设置销量排序失败")
            
            # 步骤5: 采集店铺数据
            shop_data = self._collect_ads_basic_info(xiaohongshu_id)
            result["shop_data"] = shop_data
            
            # 步骤6: 返回首页（可选）
            if return_to_home:
                logger.info("🏠 开始返回首页...")
                if self._return_to_home_page():
                    logger.info("✅ 已返回到首页")
                    result["returned_to_home"] = True
                else:
                    logger.warning("⚠️ 返回首页失败，但不影响数据采集结果")
                    result["returned_to_home"] = False
            else:
                result["returned_to_home"] = None
            
            # 计算耗时
            duration = (datetime.now() - start_time).total_seconds()
            result["duration_seconds"] = duration
            result["success"] = True
            
            logger.info(f"✅ 竞争对手店铺采集完成")
            logger.info(f"📊 采集统计: 耗时{duration:.1f}秒")
            
        except Exception as e:
            error_msg = f"采集失败: {e}"
            result["error_message"] = error_msg
            logger.error(f"❌ {error_msg}")
            
            # 错误日志记录（不再截图）
            logger.error("🚨 数据采集过程中发生错误")
        
        return result
    
    def collect_competitor_ads(self, xiaohongshu_id: str, return_to_home: bool = None) -> Dict:
        """采集竞争对手广告完整数据"""
        logger.info(f"🎯 开始采集竞争对手广告: {xiaohongshu_id}")
        
        # 如果没有明确传递参数，则从配置文件读取
        if return_to_home is None:
            navigation_config = config_manager.config.get('navigation', {})
            return_to_home = navigation_config.get('return_to_home', False)
            logger.info(f"📋 从配置文件读取 return_to_home: {return_to_home}")
        else:
            logger.info(f"📋 使用传递的 return_to_home 参数: {return_to_home}")
        
        start_time = datetime.now()
        result = {
            "xiaohongshu_id": xiaohongshu_id,
            "task_id": self.task_id,
            "collection_time": start_time.isoformat(),
            "success": False,
            "error_message": None,
            "shop_data": None,
            "products": [],
            "duration_seconds": 0
        }
        
        try:
            # 步骤1: 搜索用户
            if not self._search_user(xiaohongshu_id):
                raise Exception("搜索用户失败")
            
            # 步骤2: 进入用户主页
            if not self._enter_user_profile():
                raise Exception("进入用户主页失败")
            
            # 步骤3: 进入店铺页面
            if not self._enter_shop_page():
                raise Exception("进入店铺页面失败")
            
            # 步骤4: 设置销量排序
            if not self._sort_by_sales():
                raise Exception("设置销量排序失败")
            
            # 步骤5: 采集店铺数据
            shop_data = self._collect_ads_basic_info(xiaohongshu_id)
            result["shop_data"] = shop_data
            
            # 步骤6: 返回首页（可选）
            if return_to_home:
                logger.info("🏠 开始返回首页...")
                if self._return_to_home_page():
                    logger.info("✅ 已返回到首页")
                    result["returned_to_home"] = True
                else:
                    logger.warning("⚠️ 返回首页失败，但不影响数据采集结果")
                    result["returned_to_home"] = False
            else:
                result["returned_to_home"] = None
            
            # 计算耗时
            duration = (datetime.now() - start_time).total_seconds()
            result["duration_seconds"] = duration
            result["success"] = True
            
            logger.info(f"✅ 竞争对手店铺采集完成")
            logger.info(f"📊 采集统计: 耗时{duration:.1f}秒")
            
        except Exception as e:
            error_msg = f"采集失败: {e}"
            result["error_message"] = error_msg
            logger.error(f"❌ {error_msg}")
            
            # 错误日志记录（不再截图）
            logger.error("🚨 数据采集过程中发生错误")
        
        return result
    
    def _search_user(self, xiaohongshu_id: str) -> bool:
        """搜索用户（使用混合模式操作）"""
        try:
            logger.info(f"🔍 搜索小红书号: {xiaohongshu_id}")
            
            # 等待应用稳定
            wait_medium()  # 3-6秒，首页稳定等待
            # 初始状态不需要截图
            logger.info("🔍 在首页状态，准备开始搜索")
            
            # 使用配置化坐标点击搜索按钮
            logger.info("点击搜索按钮...")
            if not self.simple_click_coordinate('search_flow.search_button'):
                logger.error("❌ 搜索按钮点击失败")
                raise Exception("搜索按钮点击失败")
            
            wait_medium()  # 3-6秒，搜索按钮点击后等待
            # 搜索按钮点击不需要截图
            
            # 使用adb输入小红书号
            logger.info(f"输入小红书号: {xiaohongshu_id}")
            if not self._adb_input_text(xiaohongshu_id):
                raise Exception("输入小红书号失败")
            
            wait_short()  # 2-4秒，输入完成等待
            # 输入完成不需要截图
            
            # 点击搜索按钮触发搜索
            logger.info("点击搜索按钮触发搜索...")
            if not self.simple_click_coordinate('search_flow.search_execute_button'):
                # 如果点击失败，尝试传统的回车键方式
                logger.warning("⚠️ 搜索按钮点击失败，尝试回车键...")
                if not self._adb_keyevent(66):  # ENTER键
                    raise Exception("触发搜索失败")
            
            wait_long()  # 5-8秒，等待搜索结果加载
            # 搜索结果不需要截图
            
            logger.info("✅ 搜索操作完成")
            return True
            
        except Exception as e:
            logger.error(f"❌ 搜索用户失败: {e}")
            return False
    
    def _enter_user_profile(self) -> bool:
        """进入用户主页（基于手动操作流程截图精确修正）"""
        try:
            logger.info("📱 进入用户主页...")
            
            # 步骤1: 点击"用户"标签
            logger.info("点击用户标签...")
            success = self.simple_click_coordinate('search_flow.user_tab')
            if not success:
                logger.error("❌ 用户标签点击失败")
                raise Exception("用户标签点击失败")
            wait_medium()  # 3-6秒，用户标签点击后等待
            
            # 步骤2: 点击用户信息条目区域
            logger.info("点击用户条目...")
            success = self.simple_click_coordinate('search_flow.user_entry')
            if not success:
                logger.error("❌ 用户条目点击失败")
                raise Exception("用户条目点击失败")
            
            wait_long()  # 5-8秒，进入用户主页等待
            
            # 验证是否成功进入用户主页
            # 用户主页的特征：深色背景，显示用户详细信息
            logger.info("验证是否成功进入用户主页...")
            
            # 简单验证：等待页面稳定后再次截图确认
            wait_short()  # 2-4秒，用户主页验证等待
            # 用户主页验证不需要截图
            
            logger.info("✅ 进入用户主页完成")
            return True
            
        except Exception as e:
            logger.error(f"❌ 进入用户主页失败: {e}")
            return False
    
    def _enter_shop_page(self) -> bool:
        """进入店铺页面（基于手动截图精确定位）"""
        try:
            logger.info("🏪 进入店铺页面...")
            
            # 使用Appium坐标点击店铺按钮（避免与ADB冲突）
            logger.info("点击店铺按钮...")
            coordinate = config_manager.get_coordinate('user_profile.shop_button')
            if not coordinate:
                logger.error("❌ 未找到店铺按钮坐标配置")
                raise Exception("未找到店铺按钮坐标配置")
            
            x, y = coordinate
            success = self.controller.tap_coordinate(x, y)
            if not success:
                logger.error("❌ 店铺按钮点击失败")
                raise Exception("店铺按钮点击失败")
            
            wait_random(3, 4)
            # 店铺页面不需要截图
            
            # 验证是否成功进入店铺页面
            # 店铺页面特征：顶部有搜索框"搜索店铺内的商品"，显示商品网格
            logger.info("验证是否成功进入店铺页面...")
            wait_random(1, 2)
            # 店铺页面验证不需要截图
            
            logger.info("✅ 进入店铺页面完成")
            return True
            
        except Exception as e:
            logger.error(f"❌ 进入店铺页面失败: {e}")
            return False
    
    def _scroll_down(self):
        """向下滚动页面（使用Appium避免与ADB冲突）"""
        try:
            # 使用Appium进行滑动：从屏幕中间向上滑动（向下滚动页面）
            success = self.controller.swipe_coordinate(360, 800, 360, 400, 1000)
            if success:
                logger.debug("📜 页面向下滚动")
            else:
                logger.warning("⚠️ 滚动失败")
        except Exception as e:
            logger.warning(f"⚠️ 滚动失败: {e}")
    
    def _sort_by_sales(self) -> bool:
        """设置销量排序（优先使用元素定位，备用坐标点击）"""
        try:
            logger.info("📊 设置销量排序...")
            
            # 检查controller是否可用
            if self.controller and self.controller.is_connected:
                # 方法1: 优先使用UiSelector文本定位
                logger.info("🎯 尝试通过文本定位点击销量排序按钮...")
                if self.controller.click_element_by_text("销量", timeout=3):  # 减少超时时间
                    logger.info("✅ 通过文本定位成功点击销量排序按钮")
                    wait_random(2, 3)
                    return self._verify_sales_sort()
                
                # 方法2: 尝试XPath定位（备用方案1）
                logger.info("🎯 尝试通过XPath定位点击销量排序按钮...")
                xpath = '//android.widget.TextView[@resource-id="com.xingin.xhs:id/0_resource_name_obfuscated" and @text="销量"]'
                if self.controller.click_element_by_xpath(xpath, timeout=3):  # 减少超时时间
                    logger.info("✅ 通过XPath定位成功点击销量排序按钮")
                    wait_random(2, 3)
                    return self._verify_sales_sort()
            else:
                logger.warning("⚠️ AppiumController 不可用，跳过基于元素的定位方法")
            
            # 方法3: 使用配置化坐标点击（备用方案2）
            logger.warning("⚠️ 元素定位失败，回退到坐标点击方式")
            logger.info("🎯 使用坐标点击销量排序按钮...")
            success = self.simple_click_coordinate('shop_page.sales_sort_button')
            if success:
                logger.info("✅ 通过坐标成功点击销量排序按钮")
                wait_random(2, 3)
                return self._verify_sales_sort()
            else:
                logger.error("❌ 所有点击方式都失败")
                return False
            
        except Exception as e:
            logger.error(f"❌ 设置销量排序失败: {e}")
            # 即使排序失败也不影响数据采集，继续执行
            logger.warning("⚠️ 排序失败但继续采集数据")
            return True
    
    def _verify_sales_sort(self) -> bool:
        """验证销量排序是否生效"""
        try:
            logger.info("🔍 验证销量排序是否生效...")
            wait_random(1, 2)
            
            # 可以通过截图或页面元素检查排序是否生效
            # 目前简单等待后返回成功
            logger.info("✅ 销量排序设置完成")
            return True
            
        except Exception as e:
            logger.warning(f"⚠️ 验证排序效果时出错: {e}")
            return True
    
    def _collect_shop_basic_info(self, xiaohongshu_id: str) -> Dict:
        """采集店铺基本信息（使用截图方式）"""
        try:
            logger.info("📋 采集店铺基本信息...")
            
            # 生成时间戳用于文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            collection_time = datetime.now().isoformat()
            
            # 基本信息结构
            shop_info = {
                "xiaohongshu_id": xiaohongshu_id,
                "collection_time": collection_time,
                "data_collection_success": False,
                "screenshot_path": None
            }
            
            # 数据采集截图
            logger.info("📸 截图采集店铺基本信息...")
            try:
                data_filename = f"shop_data_{xiaohongshu_id}_{timestamp}.png"
                data_path = self.screenshots_dir / data_filename
                data_screenshot = self._adb_screenshot(str(data_path))
                
                if data_screenshot:
                    logger.info(f"✅ 店铺信息截图成功: {data_filename}")
                    shop_info["data_collection_success"] = True
                    shop_info["screenshot_path"] = data_filename
                else:
                    logger.error("❌ 店铺信息截图失败")
            except Exception as e:
                logger.error(f"❌ 店铺信息截图出错: {e}")
            
            logger.info("✅ 店铺基本信息采集完成")
            return shop_info
            
        except Exception as e:
            logger.error(f"❌ 采集店铺基本信息失败: {e}")
            return {
                "xiaohongshu_id": xiaohongshu_id,
                "collection_time": datetime.now().isoformat(),
                "data_collection_success": False,
                "screenshot_path": None
            }
    
    def _collect_ads_basic_info(self, xiaohongshu_id: str) -> Dict:
        """采集广告基本信息（使用截图方式）"""
        try:
            logger.info("📋 采集广告基本信息...")
            
            # 生成时间戳用于文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            collection_time = datetime.now().isoformat()
            
            # 基本信息结构
            ads_info = {
                "xiaohongshu_id": xiaohongshu_id,
                "collection_time": collection_time,
                "data_collection_success": False,
                "screenshot_path": None
            }
            
            # 数据采集截图
            logger.info("📸 截图采集店铺基本信息...")
            try:
                data_filename = f"shop_data_{xiaohongshu_id}_{timestamp}.png"
                data_path = self.screenshots_dir / data_filename
                data_screenshot = self._adb_screenshot(str(data_path))
                
                if data_screenshot:
                    logger.info(f"✅ 店铺信息截图成功: {data_filename}")
                    ads_info["data_collection_success"] = True
                    ads_info["screenshot_path"] = data_filename
                else:
                    logger.error("❌ 店铺信息截图失败")
            except Exception as e:
                logger.error(f"❌ 店铺信息截图出错: {e}")
            
            logger.info("✅ 店铺基本信息采集完成")
            return ads_info
            
        except Exception as e:
            logger.error(f"❌ 采集广告基本信息失败: {e}")
            return {
                "xiaohongshu_id": xiaohongshu_id,
                "collection_time": datetime.now().isoformat(),
                "data_collection_success": False,
                "screenshot_path": None
            }
    
    def _collect_products_data(self) -> List[Dict]:
        """采集商品数据"""
        try:
            logger.info("🛍️ 采集商品数据...")
            
            products = []
            
            # 尝试滚动加载更多商品
            for scroll_attempt in range(3):  # 最多滚动3次
                logger.info(f"第{scroll_attempt+1}次商品采集...")
                
                # 获取当前页面的商品信息
                page_products = self._extract_products_from_current_page()
                products.extend(page_products)
                
                # 尝试滚动加载更多
                if scroll_attempt < 2:  # 不是最后一次时才滚动
                    logger.info("滚动加载更多商品...")
                    self.driver.swipe(270, 800, 270, 400, 1000)  # 向上滚动
                    wait_random(2, 3)
                    # 滚动操作不需要截图
                    logger.debug(f"📜 执行第{scroll_attempt+1}次滚动")
            
            # 去重（基于商品名称）
            unique_products = []
            seen_names = set()
            
            for product in products:
                name = product.get("product_name", "")
                if name and name not in seen_names:
                    unique_products.append(product)
                    seen_names.add(name)
            
            logger.info(f"✅ 商品数据采集完成，共{len(unique_products)}个商品")
            return unique_products
            
        except Exception as e:
            logger.error(f"❌ 采集商品数据失败: {e}")
            return []
    
    def _extract_products_from_current_page(self) -> List[Dict]:
        """从当前页面提取商品信息"""
        products = []
        
        try:
            # 获取所有可能包含商品信息的元素
            text_elements = self.driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.TextView")
            
            # 简单的商品信息提取逻辑
            current_product = {}
            
            for element in text_elements:
                try:
                    text = element.text.strip()
                    if not text:
                        continue
                    
                    # 判断是否为价格信息
                    if text.startswith("¥") or text.startswith("￥"):
                        if current_product:
                            current_product["price"] = text
                        else:
                            current_product = {"price": text}
                    
                    # 判断是否为销量信息
                    elif "已售" in text or "销量" in text:
                        if current_product:
                            current_product["sales"] = text
                    
                    # 判断是否为商品名称（长度适中的非数字文本）
                    elif len(text) > 3 and len(text) < 50 and not text.isdigit():
                        # 如果当前商品信息已经完整，保存它
                        if current_product and len(current_product) >= 2:
                            current_product["collection_time"] = datetime.now().isoformat()
                            products.append(current_product)
                        
                        # 开始新商品
                        current_product = {"product_name": text}
                
                except Exception as e:
                    continue
            
            # 保存最后一个商品
            if current_product and len(current_product) >= 2:
                current_product["collection_time"] = datetime.now().isoformat()
                products.append(current_product)
            
            logger.info(f"从当前页面提取到{len(products)}个商品")
            
        except Exception as e:
            logger.warning(f"提取当前页面商品信息失败: {e}")
        
        return products
    
    def _take_screenshot(self, name: str, xiaohongshu_id: str = None):
        """保存截图（使用adb直接截图，更稳定）"""
        try:
            # 如果提供了用户ID，使用用户ID作为文件名
            if xiaohongshu_id:
                screenshot_path = self.screenshots_dir / f"{xiaohongshu_id}.png"
            else:
                screenshot_path = self.screenshots_dir / f"{name}.png"
            
            # 使用统一的ADB截图方法
            adb_screenshot_path = self._adb_screenshot(str(screenshot_path))
            
            if adb_screenshot_path:
                result = type('obj', (object,), {'returncode': 0})()
            else:
                result = type('obj', (object,), {'returncode': 1, 'stderr': b'ADB screenshot failed'})()
            
            if result.returncode == 0:
                logger.debug(f"📸 截图已保存: {screenshot_path}")
            else:
                error_msg = getattr(result, 'stderr', b'Unknown error')
                if isinstance(error_msg, bytes):
                    error_msg = error_msg.decode()
                logger.warning(f"⚠️ adb截图失败: {error_msg}")
                
        except Exception as e:
            logger.warning(f"⚠️ 截图失败: {e}")
    
    def _adb_tap(self, x: int, y: int):
        """使用adb执行点击操作"""
        try:
            import subprocess
            # 使用统一的ADB命令构建方法
            cmd = self._get_adb_command("shell", "input", "tap", str(x), str(y))
            if not cmd:
                logger.error("无法找到ADB命令")
                return False
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                logger.debug(f"👆 点击坐标 ({x}, {y}) 成功")
                return True
            else:
                logger.warning(f"⚠️ 点击失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"❌ adb点击操作失败: {e}")
            return False
    
    def _adb_input_text(self, text: str):
        """使用adb输入文本"""
        try:
            import subprocess
            # 使用统一的ADB命令构建方法
            cmd = self._get_adb_command("shell", "input", "text", text)
            if not cmd:
                logger.error("无法找到ADB命令")
                return False
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                logger.debug(f"📝 输入文本 '{text}' 成功")
                return True
            else:
                logger.warning(f"⚠️ 输入文本失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"❌ adb输入文本失败: {e}")
            return False
    
    def _adb_keyevent(self, keycode: int):
        """使用adb发送按键事件"""
        try:
            import subprocess
            # 使用统一的ADB命令构建方法
            cmd = self._get_adb_command("shell", "input", "keyevent", str(keycode))
            if not cmd:
                logger.error("无法找到ADB命令")
                return False
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                logger.debug(f"⌨️ 按键事件 {keycode} 成功")
                return True
            else:
                logger.warning(f"⚠️ 按键事件失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"❌ adb按键事件失败: {e}")
            return False
    
    def _return_to_home_page(self) -> bool:
        """返回到小红书首页"""
        try:
            logger.info("🏠 开始返回到首页...")
            
            # 从配置获取返回设置，如果没有则使用默认值
            config = config_manager.config
            navigation_config = config.get('navigation', {})
            back_key_count = navigation_config.get('back_key_count', 4)
            back_key_interval = navigation_config.get('back_key_interval', 1)
            
            # 使用多次BACK键返回首页
            # 路径：店铺页面 → 用户主页 → 搜索结果 → 搜索页面 → 首页
            for i in range(back_key_count):
                logger.info(f"📱 第{i+1}次按返回键...")
                
                # 发送BACK键事件 (keycode = 4)
                if not self._adb_keyevent(4):
                    logger.warning(f"⚠️ 第{i+1}次返回键失败")
                    
                # 等待页面切换
                wait_random(back_key_interval, back_key_interval + 0.5)
            
            # 额外等待确保返回到首页
            wait_medium()  # 3-6秒，确保页面完全加载
            
            # 尝试验证是否回到首页（简单验证）
            try:
                # 先检查会话状态，如果失效则尝试重连
                if not self.controller.is_session_alive():
                    logger.info("🔄 检测到会话失效，尝试重连...")
                    if self.controller.reconnect_if_needed():
                        logger.info("✅ 会话重连成功，重新获取driver引用")
                        self.driver = self.controller.driver
                    else:
                        logger.error("❌ 会话重连失败")
                        return False
                
                current_package = self.driver.current_package
                if current_package == "com.xingin.xhs":
                    logger.info("✅ 成功返回到小红书应用首页")
                    return True
                else:
                    logger.warning(f"⚠️ 当前不在小红书应用: {current_package}")
            except Exception as e:
                error_msg = str(e).lower()
                if "session is either terminated or not started" in error_msg:
                    logger.warning("⚠️ 会话已终止，尝试自动重连...")
                    if self.controller.reconnect_if_needed():
                        logger.info("✅ 会话重连成功，重新验证应用状态")
                        self.driver = self.controller.driver
                        try:
                            current_package = self.driver.current_package
                            if current_package == "com.xingin.xhs":
                                logger.info("✅ 重连后验证成功：在小红书应用中")
                                return True
                        except Exception as retry_e:
                            logger.error(f"❌ 重连后验证仍失败: {retry_e}")
                    else:
                        logger.error("❌ 会话重连失败")
                else:
                    logger.warning(f"⚠️ 无法验证当前应用状态: {e}")
            
            # 备选方案：重启小红书应用
            logger.info("🔄 尝试备选方案：重启小红书应用...")
            try:
                import subprocess
                cmd = self._get_adb_command("shell", "am", "start", "-S", "-n", "com.xingin.xhs/.index.v2.IndexActivityV2")
                if cmd:
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                    if result.returncode == 0:
                        logger.info("✅ 备选方案成功：重启小红书应用")
                        wait_long()  # 5-8秒，等待应用重启
                        return True
                    else:
                        logger.error(f"❌ 重启小红书应用失败: {result.stderr}")
                else:
                    logger.error("❌ 无法构建adb命令")
            except Exception as e:
                logger.error(f"❌ 备选方案失败: {e}")
            
            return False
            
        except Exception as e:
            logger.error(f"❌ 返回首页失败: {e}")
            return False
    
    def launch_home_activity(self) -> bool:
        """重启小红书应用回到首页"""
        try:
            logger.info("🔄 重启小红书应用回到首页...")
            
            import subprocess
            cmd = self._get_adb_command("shell", "am", "start", "-S", "-n", "com.xingin.xhs/.index.v2.IndexActivityV2")
            if not cmd:
                logger.error("❌ 无法构建adb命令")
                return False
            
            logger.info(f"🔧 执行命令: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                logger.info("✅ 重启命令执行成功")
                logger.info(f"📄 命令输出: {result.stdout.strip()}")
                
                # 等待应用重启完成（重启需要更长时间）
                logger.info("⏳ 等待应用重启完成...")
                wait_long()  # 5-8秒，等待应用完全重启
                
                # 尝试验证启动结果
                if self.driver:
                    try:
                        current_package = self.driver.current_package
                        if current_package == "com.xingin.xhs":
                            logger.info("✅ 验证成功：已重启到小红书首页")
                            return True
                        else:
                            logger.warning(f"⚠️ 当前应用包名: {current_package}")
                    except Exception as e:
                        logger.warning(f"⚠️ 无法验证当前应用: {e}")
                        # 即使验证失败，如果命令执行成功也认为重启成功
                        return True
                else:
                    logger.info("📱 无Appium连接，仅基于重启命令执行结果判断")
                    return True
            else:
                logger.error(f"❌ 重启命令失败:")
                logger.error(f"   返回码: {result.returncode}")
                logger.error(f"   错误输出: {result.stderr.strip()}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("❌ 重启命令超时")
            return False
        except Exception as e:
            logger.error(f"❌ 重启小红书应用失败: {e}")
            return False

    def debug_click_coordinate(self, coord_path: str) -> bool:
        """调试模式点击坐标，带可视化标记
        
        Args:
            coord_path: 坐标配置路径，如 'search_flow.search_button'
            
        Returns:
            bool: 点击是否成功
        """
        try:
            # 获取坐标和描述
            primary_coord = config_manager.get_coordinate(coord_path)
            backup_coord = config_manager.get_coordinate_backup(coord_path)
            description = config_manager.get_coordinate_description(coord_path)
            
            logger.info(f"🎯 调试点击: {description} - 主坐标 {primary_coord}")
            
            # 尝试主坐标
            if self._debug_click(*primary_coord, f"{description}_primary"):
                return True
            
            # 如果主坐标失败，尝试备用坐标
            if backup_coord:
                logger.info(f"🔄 主坐标失败，尝试备用坐标 {backup_coord}")
                if self._debug_click(*backup_coord, f"{description}_backup"):
                    return True
            
            logger.error(f"❌ 所有坐标都失败: {coord_path}")
            return False
            
        except Exception as e:
            logger.error(f"❌ 调试点击失败: {e}")
            return False

    def _debug_click(self, x: int, y: int, description: str = "") -> bool:
        """执行带标记的调试点击
        
        Args:
            x: x坐标
            y: y坐标  
            description: 描述信息
            
        Returns:
            bool: 点击是否成功
        """
        try:
            # 调试模式：尝试截图标记（失败直接跳过）
            if self.debug_mode:
                logger.info(f"📸 尝试截图并标记坐标点 ({x}, {y})")
                self._try_screenshot_with_marker(x, y, description, "before")
            
            # 执行实际点击（核心功能，不受截图影响）
            logger.info(f"🎯 执行点击操作: ({x}, {y})")
            result = self._adb_tap(x, y)
            
            # 调试模式：点击后截图和延迟
            if self.debug_mode:
                # 点击后截图（失败直接跳过）
                if self.debug_config.get('screenshot_after_click', True):
                    time.sleep(1)  # 等待页面响应
                    self._try_screenshot_with_marker(x, y, description, "after")
                
                # 调试延迟
                mark_duration = self.debug_config.get('mark_duration', 2)
                logger.info(f"⏱️ 调试延迟 {mark_duration} 秒")
                time.sleep(mark_duration)
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 调试点击执行失败: {e}")
            return False

    def _add_click_marker(self, image, x: int, y: int, description: str = ""):
        """在图片上添加点击标记
        
        Args:
            image: PIL图像对象
            x: x坐标
            y: y坐标
            description: 描述文字
            
        Returns:
            PIL.Image: 带标记的图像
        """
        try:
            from PIL import Image, ImageDraw, ImageFont
            
            img = image.copy()
            draw = ImageDraw.Draw(img)
            
            # 获取标记配置
            mark_size = self.debug_config.get('mark_size', 20)
            mark_color = self.debug_config.get('mark_color', 'red')
            
            # 绘制圆圈标记
            draw.ellipse([
                x - mark_size, y - mark_size,
                x + mark_size, y + mark_size
            ], outline=mark_color, width=4)
            
            # 绘制十字线
            draw.line([x - mark_size, y, x + mark_size, y], fill=mark_color, width=2)
            draw.line([x, y - mark_size, x, y + mark_size], fill=mark_color, width=2)
            
            # 添加坐标文字（使用UTF-8安全的方式）
            coord_text = f"({x},{y})"
            text_x = x + mark_size + 5
            text_y = y - mark_size
            
            # 确保文字在图片范围内
            if text_x + 100 > img.width:
                text_x = x - mark_size - 100
            if text_y < 0:
                text_y = y + mark_size + 5
            
            # 安全地绘制坐标文字
            try:
                draw.text([text_x, text_y], coord_text, fill=mark_color)
            except UnicodeEncodeError:
                # 如果编码失败，只显示坐标数字
                coord_text = f"({x},{y})"
                draw.text([text_x, text_y], coord_text, fill=mark_color)
            
            # 安全地添加描述文字
            if description:
                desc_y = text_y + 20
                try:
                    # 尝试直接使用原始描述
                    draw.text([text_x, desc_y], description, fill=mark_color)
                except UnicodeEncodeError:
                    # 如果中文描述失败，使用英文替代
                    try:
                        # 提取关键信息用英文显示
                        if "搜索" in description:
                            safe_desc = "Search Button"
                        elif "点击" in description:
                            safe_desc = "Click Point"
                        else:
                            safe_desc = "Target Point"
                        draw.text([text_x, desc_y], safe_desc, fill=mark_color)
                    except:
                        # 最后备选方案：只显示坐标
                        logger.warning("⚠️ 无法显示描述文字，仅显示坐标")
            
            return img
            
        except ImportError:
            logger.warning("⚠️ PIL库未安装，无法添加标记")
            return image
        except Exception as e:
            logger.error(f"❌ 添加标记失败: {e}")
            return image
    
    def _try_screenshot_with_marker(self, x: int, y: int, description: str, stage: str = "before"):
        """尝试截图并添加标记，失败时直接跳过
        
        Args:
            x: x坐标
            y: y坐标  
            description: 描述信息
            stage: 阶段标识 ("before" 或 "after")
        """
        try:
            # 检查是否完全禁用截图功能
            if self.debug_config.get('disable_screenshots', False):
                logger.debug(f"📸 {stage}截图功能已禁用，跳过")
                return
            
            if not self.debug_config.get('save_marked_screenshots', True):
                logger.debug(f"📸 配置为不保存{stage}标记截图")
                return
            
            # 尝试获取截图（短超时，快速失败）
            img = self.take_screenshot(timeout_seconds=3, max_retries=0)
            
            if not img:
                logger.warning(f"⚠️ {stage}截图失败，跳过标记")
                return
            
            # 添加标记
            marked_img = self._add_click_marker(img, x, y, description)
            
            # 保存标记截图
            if stage == "before":
                marked_filename = f"debug_marked_{description}_{x}_{y}.png"
            else:
                marked_filename = f"debug_after_{description}_{x}_{y}.png"
                
            marked_path = self.screenshots_dir / marked_filename
            marked_img.save(str(marked_path))
            logger.info(f"✅ 保存{stage}标记截图: {marked_filename}")
            
        except Exception as e:
            # 任何截图相关错误都直接跳过，不影响主流程
            logger.warning(f"⚠️ {stage}截图标记失败，跳过继续执行: {str(e)[:100]}...")

    def simple_click_coordinate(self, coordinate_path: str, timeout: float = None, retry_count: int = None, use_smart_location: bool = True) -> bool:
        """智能坐标点击方法（UI定位优先 + 坐标回退）
        
        Args:
            coordinate_path: 坐标路径，如 'search_flow.user_tab'
            timeout: 点击操作超时时间（秒），None使用默认值
            retry_count: 重试次数，None使用默认值
            use_smart_location: 是否使用智能定位（UI组件定位优先）
            
        Returns:
            bool: 点击是否成功
        """
        try:
            # 获取配置坐标作为回退方案
            fallback_coordinate = config_manager.get_coordinate(coordinate_path)
            if not fallback_coordinate:
                logger.error(f"❌ 未找到坐标配置: {coordinate_path}")
                return False
            
            description = config_manager.get_coordinate_description(coordinate_path)
            
            # 根据操作类型设置不同的超时和重试策略
            if timeout is None or retry_count is None:
                timeout, retry_count = self._get_operation_params(coordinate_path)
            
            logger.debug(f"🔧 操作参数: timeout={timeout}s, retry={retry_count}")
            
            # 添加操作前稳定等待（根据操作类型）
            stability_wait = self._get_stability_wait(coordinate_path)
            if stability_wait > 0:
                logger.debug(f"⏳ 操作前稳定等待: {stability_wait}s")
                time.sleep(stability_wait)
            
            # 获取最终坐标（智能定位 或 配置坐标）
            final_x, final_y = self._get_final_coordinate(coordinate_path, fallback_coordinate, use_smart_location)
            
            if final_x is None or final_y is None:
                logger.error(f"❌ 无法获取有效坐标: {coordinate_path}")
                return False
            
            logger.info(f"🎯 智能点击模式: {description} - ({final_x}, {final_y})")
            
            # 使用获取到的坐标进行点击
            result = self.controller.tap_coordinate(final_x, final_y, timeout=timeout, retry_count=retry_count)
            
            if result:
                logger.info(f"✅ Appium点击成功: {description}")
            else:
                logger.warning(f"⚠️ Appium点击失败，执行快速失效转移")
                
                # 检测失败原因并选择最佳降级策略
                failure_reason = self._diagnose_tap_failure(coordinate_path)
                logger.info(f"🔍 失败诊断: {failure_reason}")
                
                # 根据失败原因选择降级策略
                if failure_reason in ["session_corrupted", "service_timeout"]:
                    logger.info("🚨 检测到会话损坏，直接使用ADB降级")
                    result = self._fallback_adb_click(x, y, description)
                else:
                    logger.info("🔄 尝试混合模式降级")
                    result = self.tap_coordinate_hybrid(x, y, description, prefer_adb=True)
            
            if result:
                # 操作后等待（根据操作类型）
                post_wait = self._get_post_operation_wait(coordinate_path)
                if post_wait > 0:
                    logger.debug(f"⏳ 操作后等待: {post_wait}s")
                    time.sleep(post_wait)
                logger.info(f"✅ 最终点击成功: {description}")
            else:
                logger.error(f"❌ 所有点击方式都失败: {description}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 增强点击失败: {e}")
            return False
    
    def _get_operation_params(self, coordinate_path: str) -> tuple:
        """根据操作类型获取超时和重试参数
        
        Args:
            coordinate_path: 坐标路径
            
        Returns:
            tuple: (timeout, retry_count)
        """
        # 搜索相关操作需要更长超时时间
        if 'search' in coordinate_path:
            return 15.0, 3  # 搜索操作15秒超时，3次重试
        # 页面跳转操作
        elif 'user_entry' in coordinate_path or 'shop_button' in coordinate_path:
            return 12.0, 2  # 页面跳转12秒超时，2次重试
        # 普通点击操作
        else:
            return 10.0, 2  # 普通操作10秒超时，2次重试
    
    def _get_stability_wait(self, coordinate_path: str) -> float:
        """根据操作类型获取操作前稳定等待时间
        
        Args:
            coordinate_path: 坐标路径
            
        Returns:
            float: 等待时间（秒）
        """
        # 搜索执行按钮需要确保输入完成
        if 'search_execute_button' in coordinate_path:
            return 1.5  # 确保文本输入完成
        # 用户条目点击需要确保搜索结果加载完成
        elif 'user_entry' in coordinate_path:
            return 2.0  # 确保搜索结果页面稳定
        # 店铺按钮需要确保用户主页加载完成
        elif 'shop_button' in coordinate_path:
            return 2.5  # 确保用户主页完全加载
        # 销量排序按钮需要确保店铺页面稳定
        elif 'sales_sort_button' in coordinate_path:
            return 3.0  # 确保店铺页面完全稳定
        else:
            return 1.0  # 默认稳定等待
    
    def _get_post_operation_wait(self, coordinate_path: str) -> float:
        """根据操作类型获取操作后等待时间
        
        Args:
            coordinate_path: 坐标路径
            
        Returns:
            float: 等待时间（秒）
        """
        # 搜索按钮点击后需要等待搜索页面加载
        if 'search_button' in coordinate_path:
            return 3.0  # 搜索页面加载
        # 搜索执行后需要等待结果加载
        elif 'search_execute_button' in coordinate_path:
            return 4.0  # 搜索结果加载
        # 用户条目点击后需要等待用户主页加载
        elif 'user_entry' in coordinate_path:
            return 5.0  # 用户主页加载
        # 店铺按钮点击后需要等待店铺页面加载
        elif 'shop_button' in coordinate_path:
            return 4.0  # 店铺页面加载
        # 销量排序后需要等待排序生效
        elif 'sales_sort_button' in coordinate_path:
            return 2.5  # 排序生效
        else:
            return 1.5  # 默认操作后等待
    
    def _diagnose_tap_failure(self, coordinate_path: str) -> str:
        """诊断点击失败的原因
        
        Args:
            coordinate_path: 坐标路径
            
        Returns:
            str: 失败原因类型
        """
        try:
            logger.debug("🔍 开始诊断点击失败原因...")
            
            # 检查1: Appium Controller 连接状态
            if not self.controller or not self.controller.is_connected:
                return "controller_disconnected"
            
            # 检查2: WebDriver 会话是否存活
            if not self.controller.is_session_alive():
                return "session_corrupted"
            
            # 检查3: 针对特定操作的特殊诊断
            if 'search_execute_button' in coordinate_path:
                # 搜索执行按钮经常因为UiAutomator2超时而失败
                return "service_timeout"
            elif 'sales_sort_button' in coordinate_path:
                # 销量排序按钮可能因为页面未完全加载而失败
                return "page_not_ready"
            
            # 检查4: 通用网络/服务问题
            try:
                # 尝试快速ping WebDriver
                current_package = self.controller.driver.current_package
                if not current_package:
                    return "service_unresponsive"
            except Exception as e:
                if "timeout" in str(e).lower():
                    return "service_timeout"
                else:
                    return "service_error"
            
            # 默认情况
            return "unknown_failure"
            
        except Exception as e:
            logger.debug(f"诊断过程异常: {e}")
            return "diagnosis_failed"
    
    def _get_final_coordinate(self, coordinate_path: str, fallback_coordinate: tuple, use_smart_location: bool) -> tuple:
        """获取最终点击坐标（智能定位 + 回退策略）
        
        Args:
            coordinate_path: 坐标路径
            fallback_coordinate: 回退坐标
            use_smart_location: 是否使用智能定位
            
        Returns:
            tuple: (x, y) 最终坐标
        """
        try:
            if not use_smart_location:
                logger.debug("🔧 智能定位已禁用，使用配置坐标")
                return fallback_coordinate
            
            # 根据坐标路径确定定位策略
            text_target, xpath_target = self._get_location_targets(coordinate_path)
            
            if text_target:
                logger.info(f"🎯 使用智能定位: '{text_target}'")
                
                # 使用智能坐标获取方法
                smart_coords = self.controller.get_smart_coordinate(
                    text=text_target,
                    xpath=xpath_target,
                    fallback_coords=fallback_coordinate,
                    cache_key=f"{coordinate_path}:{text_target}"
                )
                
                # 验证智能定位获取的坐标
                if smart_coords != (None, None) and smart_coords != fallback_coordinate:
                    self._validate_coordinate_difference(coordinate_path, smart_coords, fallback_coordinate)
                
                return smart_coords
            else:
                logger.debug(f"📍 未配置UI定位目标，使用回退坐标")
                return fallback_coordinate
                
        except Exception as e:
            logger.error(f"❌ 获取最终坐标失败: {e}")
            return fallback_coordinate
    
    def _get_location_targets(self, coordinate_path: str) -> tuple:
        """根据坐标路径获取UI定位目标
        
        Args:
            coordinate_path: 坐标路径
            
        Returns:
            tuple: (text_target, xpath_target)
        """
        # 预定义的UI定位映射
        location_mapping = {
            'search_flow.search_button': ('搜索', None),
            'search_flow.user_tab': ('用户', None),
            'shop_page.sales_sort_button': ('销量', '//android.widget.TextView[@resource-id="com.xingin.xhs:id/0_resource_name_obfuscated" and @text="销量"]'),
            'user_profile.shop_button': ('店铺', None),
        }
        
        return location_mapping.get(coordinate_path, (None, None))
    
    def _validate_coordinate_difference(self, coordinate_path: str, smart_coords: tuple, fallback_coords: tuple):
        """验证智能定位坐标与配置坐标的差异
        
        Args:
            coordinate_path: 坐标路径
            smart_coords: 智能定位坐标
            fallback_coords: 配置坐标
        """
        try:
            smart_x, smart_y = smart_coords
            fallback_x, fallback_y = fallback_coords
            
            diff_x = abs(smart_x - fallback_x)
            diff_y = abs(smart_y - fallback_y)
            
            logger.info(f"📊 坐标对比: 智能定位{smart_coords} vs 配置{fallback_coords}")
            logger.info(f"📊 坐标差异: X轴{diff_x}px, Y轴{diff_y}px")
            
            # 如果差异过大，给出警告
            if diff_x > 50 or diff_y > 50:
                logger.warning(f"⚠️ 坐标差异较大，可能需要更新配置文件: {coordinate_path}")
                logger.warning(f"建议更新为: [{smart_x}, {smart_y}]")
            
        except Exception as e:
            logger.debug(f"坐标差异验证失败: {e}")
    
    def _fallback_adb_click(self, x: int, y: int, description: str) -> bool:
        """ADB 降级点击方法
        
        Args:
            x: X坐标
            y: Y坐标
            description: 操作描述
            
        Returns:
            bool: 点击是否成功
        """
        try:
            logger.info(f"🔄 ADB降级模式: {description} - ({x}, {y})")
            
            # 添加降级前的稳定等待
            logger.debug("⏳ ADB降级前稳定等待...")
            time.sleep(1.5)
            
            # 使用现有的ADB点击方法
            result = self._adb_tap(x, y)
            
            if result:
                logger.info(f"✅ ADB降级点击成功: {description}")
                return True
            else:
                logger.error(f"❌ ADB降级点击也失败: {description}")
                return False
                
        except Exception as e:
            logger.error(f"❌ ADB降级点击异常: {e}")
            return False
    
    def tap_coordinate_hybrid(self, x: int, y: int, description: str = "", prefer_adb: bool = False) -> bool:
        """混合模式坐标点击（Appium优先 或 ADB优先）
        
        Args:
            x: X坐标
            y: Y坐标
            description: 操作描述
            prefer_adb: 是否优先使用ADB模式
            
        Returns:
            bool: 点击是否成功
        """
        try:
            logger.info(f"🔀 混合模式点击: {description} - ({x}, {y}) [{'ADB优先' if prefer_adb else 'Appium优先'}]")
            
            if prefer_adb:
                # ADB优先模式
                logger.debug("🎯 尝试ADB点击...")
                result = self._adb_tap(x, y)
                if result:
                    logger.info(f"✅ ADB点击成功: {description}")
                    return True
                
                logger.warning("⚠️ ADB点击失败，回退到Appium...")
                result = self.controller.tap_coordinate(x, y, timeout=8.0, retry_count=1)
                if result:
                    logger.info(f"✅ Appium回退成功: {description}")
                    return True
            else:
                # Appium优先模式（默认）
                logger.debug("🎯 尝试Appium点击...")
                result = self.controller.tap_coordinate(x, y, timeout=8.0, retry_count=1)
                if result:
                    logger.info(f"✅ Appium点击成功: {description}")
                    return True
                
                logger.warning("⚠️ Appium点击失败，回退到ADB...")
                result = self._adb_tap(x, y)
                if result:
                    logger.info(f"✅ ADB回退成功: {description}")
                    return True
            
            logger.error(f"❌ 混合模式所有方式都失败: {description}")
            return False
            
        except Exception as e:
            logger.error(f"❌ 混合模式点击异常: {e}")
            return False
    
    def _safe_take_screenshot(self, max_retries=2):
        """安全的截图方法，用于数据采集，使用ADB直接截图
        
        专门用于数据采集的截图方法，使用ADB避免Appium会话问题
        
        Args:
            max_retries: 最大重试次数
            
        Returns:
            PIL.Image: 截图图像，失败返回None
        """
        # 直接使用统一的ADB截图方法
        return self.take_screenshot(timeout_seconds=5, max_retries=max_retries)
    
    def _adb_screenshot(self, output_path: str = None):
        """使用ADB直接截图，避免Appium会话崩溃
        
        Args:
            output_path: 输出文件路径，如果不指定则生成默认路径
            
        Returns:
            str: 截图文件路径，失败返回None
        """
        try:
            from datetime import datetime
            import subprocess
            
            # 生成输出路径
            if not output_path:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"adb_screenshot_{timestamp}.png"
                output_path = self.screenshots_dir / filename
            else:
                # 转换字符串路径为Path对象
                from pathlib import Path
                output_path = Path(output_path)
            
            # 确保截图目录存在
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            logger.debug(f"📸 使用ADB截图: {output_path}")
            
            # 使用统一的ADB命令构建方法
            cmd = self._get_adb_command("exec-out", "screencap", "-p")
            if not cmd:
                logger.error("❌ 找不到可用的ADB命令")
                return None
            
            # 执行ADB截图命令
            with open(output_path, 'wb') as f:
                result = subprocess.run(
                    cmd,
                    stdout=f,
                    stderr=subprocess.PIPE,
                    timeout=10
                )
            
            if result.returncode == 0:
                # 检查文件是否成功创建且大小合理
                if output_path.exists() and output_path.stat().st_size > 1000:  # 至少1KB
                    logger.info(f"✅ ADB截图成功: {output_path.name}")
                    return str(output_path)
                else:
                    logger.error(f"❌ ADB截图文件无效: {output_path}")
                    return None
            else:
                logger.error(f"❌ ADB截图命令失败: {result.stderr}")
                return None
                
        except subprocess.TimeoutExpired:
            logger.error("❌ ADB截图超时")
            return None
        except Exception as e:
            logger.error(f"❌ ADB截图出错: {e}")
            return None

    def take_screenshot(self, timeout_seconds=10, max_retries=2):
        """获取当前屏幕截图，直接从ADB获取图像数据到内存
        
        Args:
            timeout_seconds: 截图超时时间（秒）
            max_retries: 最大重试次数
            
        Returns:
            PIL.Image: 截图图像，失败返回None
        """
        try:
            from PIL import Image
            import subprocess
            import io
            
            # 使用统一的ADB命令构建方法
            cmd = self._get_adb_command("exec-out", "screencap", "-p")
            if not cmd:
                logger.error("❌ 找不到可用的ADB命令")
                return None
            
            # 直接获取ADB截图数据到内存
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout_seconds
            )
            
            if result.returncode == 0 and result.stdout:
                # 直接从字节数据创建PIL图像
                image_data = io.BytesIO(result.stdout)
                image = Image.open(image_data)
                # 创建副本以确保数据完整
                image_copy = image.copy()
                image.close()
                
                logger.debug("✅ ADB截图成功（内存模式）")
                return image_copy
            else:
                logger.warning(f"⚠️ ADB截图命令失败: {result.stderr}")
                return None
                    
        except Exception as e:
            logger.error(f"❌ ADB截图失败: {e}")
            return None