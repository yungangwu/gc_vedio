#!/usr/bin/env python3
"""
段落选择功能演示脚本
演示各种输入格式和相应的处理结果
"""

import sys
import os

# 添加路径
sys.path.insert(0, '/home/yg/code/AIGC/ai_for_gcvideo')

class DemoGenerator:
    def __init__(self):
        self.demo_segments = [
            "第一章：引言 - 本文介绍了一个创新的AI图片生成系统，能够自动将文本内容转换为高质量的配图。",
            "第二章：系统架构 - 该系统采用模块化设计，包含文本处理模块、AI生成模块和图像优化模块。",
            "第三章：文本处理 - 文本处理模块负责将输入的文档进行智能分段，确保每个段落都有适当的长度。",
            "第四章：AI生成 - AI生成模块使用先进的语言模型和图像生成API，将文本描述转换为视觉内容。",
            "第五章：图像优化 - 图像优化模块对生成的图片进行质量提升，确保最终输出符合专业标准。",
            "第六章：用户交互 - 系统提供了友好的用户界面，支持多种选择方式和实时反馈。",
            "第七章：性能优化 - 通过缓存机制和批量处理，系统实现了高效的性能表现。",
            "第八章：错误处理 - 完善的错误处理机制确保系统在各种异常情况下都能稳定运行。",
            "第九章：扩展性 - 系统设计具有良好的扩展性，可以轻松添加新的功能和模块。",
            "第十章：总结 - 本文介绍的AI图片生成系统为内容创作提供了强大的工具支持。"
        ]
    
    def log_message(self, message, level="INFO"):
        print(f"[{level}] {message}")
    
    def select_start_segment(self, segments):
        """段落选择功能（演示版）"""
        print(f"\n文件已分割成 {len(segments)} 个段落，请选择要处理的段落范围：")
        print("=" * 80)
        
        # 显示所有段落的预览
        for i, segment in enumerate(segments):
            preview = segment[:60].replace('\n', ' ').strip()
            if len(segment) > 60:
                preview += "..."
            print(f"第 {i+1:2d} 段: {preview}")
        
        print("=" * 80)
        print("\n选择方式：")
        print("1. 输入单个段落编号（如：5 表示只处理第5段）")
        print("2. 输入范围（如：3-8 表示处理第3段到第8段）")
        print("3. 输入 '5+' 表示从第5段开始处理到最后")
        print("4. 输入 'all' 处理所有段落")
        print("5. 输入 'q' 取消处理")
        
        while True:
            choice = input(f"\n请选择段落范围 (1-{len(segments)}, 或输入其他选项): ").strip().lower()
            
            # 退出选项
            if choice == 'q':
                return None, None
            
            # 处理所有段落
            if choice == 'all':
                return 0, len(segments) - 1
            
            # 处理从某段开始到结束的情况（如：5+）
            if choice.endswith('+'):
                try:
                    start_num = int(choice[:-1])
                    if 1 <= start_num <= len(segments):
                        self.log_message(f"将从第 {start_num} 段开始处理到最后")
                        return start_num - 1, len(segments) - 1
                    else:
                        print(f"段落编号超出范围，请输入 1-{len(segments)} 之间的数字")
                except ValueError:
                    print("格式错误，请使用 '数字+' 格式，如：5+")
            
            # 处理范围选择（如：3-8）
            elif '-' in choice:
                try:
                    start_part, end_part = choice.split('-')
                    start_num = int(start_part.strip())
                    end_num = int(end_part.strip())
                    
                    # 验证范围
                    if 1 <= start_num <= len(segments) and 1 <= end_num <= len(segments):
                        if start_num <= end_num:
                            self.log_message(f"将处理第 {start_num} 段到第 {end_num} 段")
                            return start_num - 1, end_num - 1
                        else:
                            print("开始段落不能大于结束段落")
                    else:
                        print(f"段落编号超出范围，请输入 1-{len(segments)} 之间的数字")
                except ValueError:
                    print("格式错误，请使用 '开始-结束' 格式，如：3-8")
            
            # 处理单个段落选择
            else:
                try:
                    segment_num = int(choice)
                    if 1 <= segment_num <= len(segments):
                        self.log_message(f"将只处理第 {segment_num} 段")
                        return segment_num - 1, segment_num - 1
                    else:
                        print(f"段落编号超出范围，请输入 1-{len(segments)} 之间的数字")
                except ValueError:
                    print("请输入有效的数字")
    
    def show_demo_scenarios(self):
        """显示演示场景"""
        print("\n" + "="*80)
        print("段落选择功能演示场景")
        print("="*80)
        
        scenarios = [
            {
                "name": "单个段落处理",
                "input": "4",
                "description": "只处理第4段，适用于测试或处理特定重要段落"
            },
            {
                "name": "段落范围处理",
                "input": "3-6",
                "description": "处理第3到第6段，适用于处理连续的多个段落"
            },
            {
                "name": "从某段开始处理",
                "input": "7+",
                "description": "从第7段开始处理到最后，适用于继续之前的工作"
            },
            {
                "name": "完整文档处理",
                "input": "all",
                "description": "处理所有段落，适用于完整处理新文档"
            }
        ]
        
        print("\n建议测试场景：")
        for i, scenario in enumerate(scenarios, 1):
            print(f"\n场景 {i}: {scenario['name']}")
            print(f"  输入: {scenario['input']}")
            print(f"  说明: {scenario['description']}")
    
    def run_demo(self):
        """运行演示"""
        print("🎯 段落选择功能演示")
        print("这个演示展示了新增的段落选择功能")
        
        # 显示演示场景
        self.show_demo_scenarios()
        
        # 运行交互式演示
        print(f"\n📝 演示文档包含 {len(self.demo_segments)} 个段落")
        print("请尝试不同的输入格式来体验段落选择功能")
        
        try:
            start_segment, end_segment = self.select_start_segment(self.demo_segments)
            
            if start_segment is not None and end_segment is not None:
                print(f"\n✅ 选择成功！")
                print(f"📊 处理范围：第 {start_segment + 1} 段 到 第 {end_segment + 1} 段")
                print(f"📈 处理段落数：{end_segment - start_segment + 1} 段")
                
                # 显示将要处理的段落
                print(f"\n📋 将要处理的段落：")
                for i in range(start_segment, end_segment + 1):
                    segment_preview = self.demo_segments[i][:40] + "..."
                    print(f"   第 {i+1} 段: {segment_preview}")
                
                # 模拟处理结果
                total_images = (end_segment - start_segment + 1) * 2  # 每段生成2张图片
                print(f"\n🎨 预计生成图片数量：{total_images} 张")
                print(f"💰 预计处理成本：${total_images * 0.02:.2f} (估算)")
                
            else:
                print("\n❌ 用户取消了选择")
                
        except KeyboardInterrupt:
            print("\n\n⏹️  演示被用户中断")
        except Exception as e:
            print(f"\n❌ 演示过程中出错：{e}")

def main():
    """主函数"""
    print("🚀 启动段落选择功能演示...")
    
    demo = DemoGenerator()
    demo.run_demo()
    
    print("\n" + "="*80)
    print("演示结束")
    print("感谢体验段落选择功能！")
    print("="*80)

if __name__ == "__main__":
    main()