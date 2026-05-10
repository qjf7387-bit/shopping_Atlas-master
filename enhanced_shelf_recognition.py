"""
增强版货架物品识别模块
功能：通过拍照识别货架上的物品名称和位置，改进商品区分和位置准确性
位置格式：第几层第几位（以最下面为第一层，每层7位，以满层为基准对齐）
"""

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import base64
import re
import ast
import os

class EnhancedShelfRecognition:
    def __init__(self, api_key, base_url="https://ark.cn-beijing.volces.com/api/v3", task2_items=None):
        """
        初始化增强版货架识别器
        task2_items: 任务2需要查找的固定商品列表
        """
        self.llm = ChatOpenAI(
            api_key=api_key,
            base_url=base_url,  # 豆包API端点
            model="doubao-seed-2-0-mini-260215",  # 豆包Seed 2.0 Mini模型
            temperature=0  # 关闭随机性
        )
        # 任务2指定的查找商品列表
        self.task2_items = task2_items if task2_items else ["RIO水蜜桃", "百事可乐", "维他奶", "旺仔牛奶"]

    def image_to_base64(self, image_path):
        """
        降噪锐化版：双边滤波降噪 + USM 锐化，显著提升图像纯净度与可辨识度
        """
        import cv2
        import numpy as np
        if not os.path.exists(image_path): return ""
        img = cv2.imread(image_path)
        
        # 1. 降噪处理 (双边滤波：在平滑区域降噪的同时保护边缘)
        # d=9: 邻域直径; sigmaColor=75: 颜色空间标准差; sigmaSpace=75: 坐标空间标准差
        denoised = cv2.bilateralFilter(img, 9, 75, 75)

        # 2. 图像锐化 (基于降噪后的图进行 USM 锐化)
        gaussian_blur = cv2.GaussianBlur(denoised, (0, 0), 3)
        img_final = cv2.addWeighted(denoised, 1.8, gaussian_blur, -0.8, 0)

        # 3. 保持 1080P 原始细节，高质量压缩
        _, buffer = cv2.imencode('.jpg', img_final, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        return base64.b64encode(buffer).decode("utf-8")

    def analyze_shelf_items_enhanced(self, shelf_image_path, shopping_list_image_path=None):
        """
        全能识别函数：一次性完成通用识别、购物清单匹配（任务1）和指定物品查找（任务2）
        """
        try:
            shelf_base64 = self.image_to_base64(shelf_image_path)
            
            # 构建基础提示词
            system_content = f"""你是一个专业的货架识别助手。请严格按照以下规则执行识别任务。

货架规则： 
共2层，从下到上为第1层、第2层。每层从左到右有1-7号位置。 
注意：第二层有前后两排，请忽略所有后排的物品，只考虑第二层前排的物品进行匹配。 

识别要求：
必须精确区分商品的【品牌】和【口味/规格】。
- 特别注意：对于乐事薯片，必须通过包装颜色和文字区分口味（如：绿色为黄瓜味，黄色为原味，蓝色为纯真番茄味等）。

请执行以下任务，输出用====分隔：

任务0：识别货架所有商品并标注位置（通用识别）。
输出格式：result_total = [['商品全名', '层-位'], ...]

任务1：识别购物清单图片（如果提供）里的所有商品， 
只在第二层的前排查找（忽略第二层后排以及第一层）， 
如果在第二层前排找到，输出[商品,2,位置] 
如果在第二层前排没有找到（包括在第二层后排、第一层或没有），输出[商品,无,无] 
结果保存为 result_need，格式：[[商品,层,位置], ...] 

任务2：只查找以下商品： 
{', '.join(self.task2_items)}
只在第一层查找（忽略第二层）， 
如果在第一层找到，输出[商品,1,位置] 
如果没有（包括在第二层或没有），输出[商品,无,无] 
结果保存为 result_up，格式：[[商品,层,位置], ...]

禁止任何解释，直接输出上述三个结果，中间用====分隔。"""

            shelf_system_prompt = SystemMessage(content=system_content)
            
            content_list = [
                {"type": "text", "text": "分析货架图片并执行任务。"},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{shelf_base64}"}}
            ]
            
            # 如果提供了购物清单图片，则加入到 HumanMessage 中
            if shopping_list_image_path:
                list_base64 = self.image_to_base64(shopping_list_image_path)
                content_list.insert(0, {"type": "text", "text": "第一张图是购物清单，第二张图是货架图片。"})
                content_list.insert(1, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{list_base64}"}})

            human_msg_shelf = HumanMessage(content=content_list)
            
            shelf_response = self.llm.invoke([shelf_system_prompt, human_msg_shelf])
            return shelf_response.content.strip()
        except Exception as e:
            print(f"全能识别过程中发生错误: {e}")
            return "result_total = []\n====\nresult_need = []\n====\nresult_up = []"


    def _clean_shelf_result(self, result):
        """
        清理和验证货架分析结果
        """
        try:
            # 如果结果包含换行符和额外空格，先清理
            result = result.strip()

            # 处理豆包模型的多行格式：[\n[...]\n]
            if result.startswith('[\n[') and result.endswith(']\n]'):
                # 移除开头和结尾的[\n 和 \n]
                result = result[2:-2]  # 移除开头的[\n和结尾的\n]
                result = '[' + result + ']'  # 重新添加[]

            # 尝试多种格式匹配
            patterns = [
                r'\[\[[\s\S]*\]\]',  # 标准二维列表
                r'\[\s*\[.*?\]\s*\]',  # 带空格的二维列表
            ]

            for pattern in patterns:
                shelf_match = re.search(pattern, result, re.DOTALL)
                if shelf_match:
                    cleaned_result = shelf_match.group()

                    # 进一步清理：移除多余的换行符和空格
                    cleaned_result = re.sub(r'\n\s*', '', cleaned_result)

                    # 验证结果是否为空或无效
                    if cleaned_result == "[]" or cleaned_result == "[[]]":
                        print("警告: 未识别到任何商品")
                        return "[]"

                    return cleaned_result

            print(f"警告: 无法提取有效的列表格式")
            return "[]"

        except Exception as e:
            print(f"清理货架结果时发生错误: {e}")
            return "[]"

    def parse_shelf_positions(self, shelf_result):
        """
        解析货架分析结果，提取结构化的位置信息
        位置格式：层-位（每层7位，以满层为基准对齐）
        """
        try:
            # 尝试解析列表格式的结果
            items_list = ast.literal_eval(shelf_result)
            parsed_items = []

            for item in items_list:
                if len(item) >= 2:
                    item_name = str(item[0]).strip()
                    position_str = str(item[1]).strip()

                    # 解析位置字符串 "层-位" 或 "第X层第Y位"
                    if '-' in position_str:
                        parts = position_str.split('-')
                        layer = int(parts[0]) if parts[0].isdigit() else 0
                        position = int(parts[1]) if parts[1].isdigit() else 0
                    else:
                        layer_match = re.search(r'第(\d+)层', position_str)
                        position_match = re.search(r'第(\d+)位', position_str)
                        layer = int(layer_match.group(1)) if layer_match else 0
                        position = int(position_match.group(1)) if position_match else 0

                    # 验证层数和位置的有效性
                    if layer > 0 and position > 0:
                        # 返回字典格式以匹配 main 函数的使用
                        parsed_items.append({
                            'name': item_name,
                            'layer': layer,
                            'position': position,
                            'position_str': f"第{layer}层第{position}位"
                        })
                    else:
                        print(f"警告: 忽略无效位置信息 - {item_name}: {position_str}")

            # 按层数和位置排序
            parsed_items.sort(key=lambda x: (x['layer'], x['position']))
            return parsed_items
        except Exception as e:
            print(f"解析货架位置时发生错误: {e}")
            return []

    def find_item_location(self, shelf_result, target_item, brand_keyword=None):
        """
        在货架分析结果中查找特定物品的位置
        支持模糊匹配，可以匹配商品名称的部分内容
        """
        parsed_items = self.parse_shelf_positions(shelf_result)

        # 首先尝试精确匹配商品名称
        for item_data in parsed_items:
            item_name = item_data['name']
            if target_item.lower() == item_name.lower():
                return item_data

        # 如果提供了品牌关键词且不为“无”，尝试更智能的匹配
        if brand_keyword and brand_keyword != "无":
            # 尝试精确匹配商品名称中包含目标物品名和品牌关键词
            for item_data in parsed_items:
                item_name = item_data['name']
                if target_item.lower() in item_name.lower() and brand_keyword.lower() in item_name.lower():
                    return item_data
            # 如果没有找到同时包含目标物品名和品牌关键词的，尝试只匹配品牌关键词
            for item_data in parsed_items:
                item_name = item_data['name']
                if brand_keyword.lower() in item_name.lower():
                    return item_data

        # 如果没有精确匹配，尝试模糊匹配（目标物品名是商品名称的子串）
        for item_data in parsed_items:
            item_name = item_data['name']
            if target_item.lower() in item_name.lower():
                return item_data

        return None

    def find_similar_items(self, shelf_result, target_item, brand_keyword=None):
        """
        查找与目标商品相似的所有商品（相同品牌不同包装等）
        """
        parsed_items = self.parse_shelf_positions(shelf_result)
        similar_items = []

        for item_data in parsed_items:
            item_name = item_data['name']
            # 如果商品名称包含目标商品的关键字，则认为是相似商品
            # 优先检查 target_item 是否在 item_name 中
            if target_item.lower() in item_name.lower():
                similar_items.append(item_data)
            # 如果提供了品牌关键词且不为“无”，并且品牌关键词在 item_name 中，也认为是相似商品
            elif brand_keyword and brand_keyword != "无" and brand_keyword.lower() in item_name.lower():
                similar_items.append(item_data)

        return similar_items

    def get_items_by_layer(self, shelf_result, layer_num):
        """
        获取指定层数的所有物品
        """
        parsed_items = self.parse_shelf_positions(shelf_result)
        return [item for item in parsed_items if item['layer'] == layer_num]

    def get_shelf_statistics(self, shelf_result):
        """
        获取货架统计信息
        """
        parsed_items = self.parse_shelf_positions(shelf_result)

        if not parsed_items:
            return {"total_items": 0, "layers": 0, "items_per_layer": {}}

        # 统计每层的物品数量
        items_per_layer = {}
        for item_data in parsed_items:
            layer = item_data['layer']
            if layer not in items_per_layer:
                items_per_layer[layer] = 0
            items_per_layer[layer] += 1

        return {
            "total_items": len(parsed_items),
            "layers": max(items_per_layer.keys()) if items_per_layer else 0,
            "items_per_layer": items_per_layer
        }
