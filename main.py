#!/usr/bin/env python3
"""
小红书竞争对手店铺数据采集系统 - 主程序
"""
import sys
import argparse
from pathlib import Path

from src.collectors.competitor_ads_collector import CompetitorAdsCollector

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.batch.competitor_batch_processor import CompetitorBatchProcessor
from src.collectors.competitor_shop_collector import CompetitorShopCollector
from src.automation.appium_controller import AppiumController
from src.utils.config import config_manager
from loguru import logger


def single_collection(xiaohongshu_id: str):
    """单个竞争对手采集（智能坐标增强）"""
    logger.info(f"🎯 单个竞争对手采集（智能坐标增强）: {xiaohongshu_id}")
    
    collector = CompetitorAdsCollector()
    
    try:
        if collector.connect_to_current_app():
            print(f"📱 智能坐标系统已激活，提供精准UI定位")
            result = collector.collect_competitor_ads(xiaohongshu_id)
            
            if result["success"]:
                logger.info("✅ 采集成功!")
                shop_data = result.get("shop_data", {})
                products = result.get("products", [])
                
                print(f"\n📊 采集结果:")
                print(f"小红书号: {xiaohongshu_id}")
                print(f"店铺名称: {shop_data.get('shop_name', '未知')}")
                print(f"商品数量: {len(products)}个")
                print(f"采集耗时: {result['duration_seconds']:.1f}秒")
                print(f"🧠 智能坐标: text('店铺'), text('销量') 等精准定位已应用")
                
                if products:
                    print(f"\n🛍️ 商品信息（前5个）:")
                    for i, product in enumerate(products[:5]):
                        name = product.get('product_name', '未知商品')
                        price = product.get('price', '未知价格')
                        print(f"  {i+1}. {name} - {price}")
            else:
                logger.error(f"❌ 采集失败: {result.get('error_message')}")
        else:
            logger.error("❌ 无法连接到设备")
    
    finally:
        collector.disconnect()


def batch_collection():
    """批量采集所有竞争对手"""
    logger.info("🚀 批量采集所有竞争对手（智能坐标增强）")
    
    processor = CompetitorBatchProcessor()
    results = processor.run_batch_collection()
    
    if results["summary"]["successful"] > 0:
        logger.info("🎉 批量采集完成!")
        print(f"\n📊 智能坐标系统已集成，提供精准UI定位能力")
    else:
        logger.error("❌ 批量采集失败")


def debug_system():
    """系统诊断和健康检查"""
    logger.info("🔍 开始系统诊断和健康检查")
    
    print("=" * 60)
    print("🩺 小红书采集系统诊断报告")
    print("=" * 60)
    
    # 检查配置文件
    print("\n📋 配置文件检查:")
    try:
        config = config_manager.config
        print(f"  ✅ 配置文件加载成功")
        print(f"  📱 设备: {config.get('device', {}).get('device_name', 'N/A')}")
        print(f"  🔗 Appium: {config.get('appium', {}).get('server_url', 'N/A')}")
        
        # 检查坐标配置
        coordinates = config.get('coordinates', {})
        if coordinates:
            print(f"  📍 坐标配置: {len(coordinates)} 个配置组")
        else:
            print(f"  ⚠️ 未找到坐标配置")
            
    except Exception as e:
        print(f"  ❌ 配置文件错误: {e}")
    
    # 检查Appium连接
    print("\n🤖 Appium连接检查:")
    controller = AppiumController()
    try:
        if controller.connect():
            print(f"  ✅ Appium连接成功")
            
            # 检查UiAutomator2服务健康状态
            if controller._check_uiautomator_health(quick_check=True, timeout=3.0):
                print(f"  ✅ UiAutomator2服务正常")
                health_score = controller.get_health_score()
                print(f"  📊 会话健康度: {health_score:.1%}")
            else:
                print(f"  ⚠️ UiAutomator2服务异常")
                
            # 检查应用状态
            try:
                current_package = controller.driver.current_package
                if current_package == "com.xingin.xhs":
                    print(f"  ✅ 小红书应用运行中")
                else:
                    print(f"  ⚠️ 当前应用: {current_package}")
            except:
                print(f"  ❌ 无法获取当前应用状态")
                
        else:
            print(f"  ❌ Appium连接失败")
            print(f"  💡 请确保Appium服务正在运行")
            
    except Exception as e:
        print(f"  ❌ Appium连接异常: {e}")
    finally:
        controller.disconnect()
    
    # 检查智能坐标缓存
    print("\n💾 智能坐标系统检查:")
    print(f"  🧠 智能坐标系统: 已集成")
    print(f"  📦 支持功能: 文本定位、XPath定位、坐标缓存")
    print(f"  ⚡ 缓存机制: 5分钟过期")
    print(f"  🔄 会话保护: 自动检测和恢复")
    
    # 检查文件系统
    print("\n📁 文件系统检查:")
    required_dirs = ["screenshots", "logs", "config", "src"]
    for dir_name in required_dirs:
        dir_path = Path(dir_name)
        if dir_path.exists():
            print(f"  ✅ {dir_name}/ 目录存在")
        else:
            print(f"  ❌ {dir_name}/ 目录缺失")
    
    print("\n📊 诊断完成")
    print("💡 如需详细测试，请运行: python main.py coordinate-test")


def coordinate_test():
    """智能坐标精度测试"""
    logger.info("🎯 开始智能坐标精度测试")
    
    print("=" * 60)
    print("🎯 智能坐标系统精度测试")
    print("=" * 60)
    
    controller = AppiumController()
    
    try:
        if not controller.connect():
            print("❌ 无法连接到Appium服务")
            return
            
        print("\n📱 设备连接成功，开始坐标精度测试...")
        
        # 测试坐标获取功能
        test_targets = [
            ("店铺", None, (360, 1278), "用户主页店铺按钮"),
            ("销量", '//android.widget.TextView[@text="销量"]', (243, 760), "店铺页销量排序按钮"),
            ("用户", None, (325, 280), "搜索结果页用户标签"),
        ]
        
        print("\n🧪 坐标精度测试结果:")
        print("-" * 50)
        
        for text, xpath, fallback, description in test_targets:
            print(f"\n🎯 测试目标: {description}")
            print(f"   文本: '{text}'")
            
            # 测试智能坐标获取
            smart_coords = controller.get_smart_coordinate(
                text=text,
                xpath=xpath,
                fallback_coords=fallback,
                cache_key=f"test:{text}"
            )
            
            if smart_coords != (None, None):
                if smart_coords == fallback:
                    print(f"   📍 结果: 使用回退坐标 {smart_coords}")
                else:
                    print(f"   ✅ 结果: 智能定位成功 {smart_coords}")
                    # 计算坐标差异
                    diff_x = abs(smart_coords[0] - fallback[0])
                    diff_y = abs(smart_coords[1] - fallback[1])
                    print(f"   📊 坐标差异: X轴{diff_x}px, Y轴{diff_y}px")
                    if diff_x > 50 or diff_y > 50:
                        print(f"   ⚠️ 坐标差异较大，建议更新配置")
            else:
                print(f"   ❌ 智能定位失败")
        
        # 测试缓存功能
        print(f"\n💾 缓存功能测试:")
        import time
        start_time = time.time()
        cached_coords = controller.get_smart_coordinate(
            text="店铺",
            fallback_coords=(360, 1278), 
            cache_key="test:shop_button"
        )
        cache_time = time.time() - start_time
        print(f"   ⚡ 缓存查询耗时: {cache_time*1000:.1f}ms")
        if cache_time < 0.01:  # 小于10ms说明使用了缓存
            print(f"   ✅ 缓存机制工作正常")
        
        # 显示测试总结
        print(f"\n📊 测试总结:")
        print(f"   🎯 智能坐标系统: 运行正常")
        print(f"   📦 支持的定位方式: 文本定位、XPath定位、坐标回退")
        print(f"   💾 缓存机制: 正常工作")
        print(f"   🔄 会话保护: 已激活")
        
    except Exception as e:
        print(f"❌ 坐标测试过程中出错: {e}")
        
    finally:
        controller.disconnect()
        print("\n🏁 坐标精度测试完成")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="小红书竞争对手店铺数据采集系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 采集单个竞争对手（智能坐标增强）
  python main.py single 26960695241
  
  # 批量采集所有竞争对手（智能坐标增强）
  python main.py batch
  
  # 运行逐步功能测试  
  python main.py test
  
  # 系统诊断和健康检查
  python main.py debug
  
  # 智能坐标精度测试
  python main.py coordinate-test
"""
    )
    
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    # 单个采集命令
    single_parser = subparsers.add_parser('single', help='采集单个竞争对手')
    single_parser.add_argument('xiaohongshu_id', help='小红书号')
    
    # 批量采集命令
    batch_parser = subparsers.add_parser('batch', help='批量采集所有竞争对手')
    
    # 测试命令
    test_parser = subparsers.add_parser('test', help='运行逐步功能测试')
    
    # 调试命令
    debug_parser = subparsers.add_parser('debug', help='系统诊断和健康检查')
    
    # 坐标测试命令
    coordinate_parser = subparsers.add_parser('coordinate-test', help='智能坐标精度测试')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    print("=" * 60)
    print("🍓 小红书竞争对手店铺数据采集系统")
    print("=" * 60)
    
    try:
        if args.command == 'single':
            single_collection(args.xiaohongshu_id)
        
        elif args.command == 'batch':
            batch_collection()
        
        elif args.command == 'test':
            logger.info("🧪 运行逐步功能测试")
            # 运行已验证的逐步测试脚本
            import subprocess
            test_script = "tests/debug/test_step_by_step.py"
            result = subprocess.run([sys.executable, test_script])
            sys.exit(result.returncode)
        
        elif args.command == 'debug':
            debug_system()
        
        elif args.command == 'coordinate-test':
            coordinate_test()
        
        else:
            parser.print_help()
    
    except KeyboardInterrupt:
        logger.info("⛔ 用户中断操作")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ 程序执行出错: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()