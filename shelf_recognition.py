"""
货架物品识别模块
功能：通过拍照识别货架上的物品名称和位置
位置格式：第几层第几位（以最下面为第一层，每层7位，以满层为基准对齐）
"""

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import base64
import re
import ast
import os

class ShelfRecognition:
    def __init__(self, api_key, base_url="https://ark.cn-beijing.volces.com/api/v3"):
        """
        初始化货架识别器
        """
        self.llm = ChatOpenAI(
            api_key=api_key,
            base_url=base_url,  # 豆包API端点
            model="doubao-seed-2-0-mini-260215",  # 豆包Seed 2.0 Mini模型
            temperature=0  # 关闭随机性
        )

    def image_to_base64(self, image_path):
        """
        将图片转换为base64编码
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"图片文件不存在: {image_path}")

        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    def analyze_shelf_items(self, shelf_image_path):
        """
        分析货架照片，识别物品名称和位置
        位置格式：第几层第几位（每层7位，以满层为基准对齐）
        返回格式: [['物品名称', '第X层第Y位'], ...]
        """
        try:
            # 转换货架图片为base64
            shelf_base64 = self.image_to_base64(shelf_image_path)

            # 货架分析的system prompt
            shelf_system_prompt = SystemMessage(
                content="你是专业的货架分析助手，严格按照指定格式输出。位置必须使用'第X层第Y位'格式，层数从下往上数(最下面为第1层)，每层固定7个位置从左到右为第1位到第7位，以满7个商品的那层为基准对齐其他层的位置。需要识别商品的品牌、包装颜色等特征来区分相同品牌的不同商品。仅输出列表，无任何其他文字！"
            )

            # 货架分析的用户消息
            human_msg_shelf = HumanMessage(
                content=[
                    {"type": "text", "text": "请仔细分析这张货架图片，完成以下任务：\n1. 识别货架上所有可见的物品，注意区分相同品牌但包装颜色/规格不同的商品\n2. 确定每个物品的具体位置\n3. 对于相同品牌但包装不同的商品，请在名称中包含包装颜色或特征\n4. 按照[['物品名称', '第X层第Y位']]的格式输出结果\n5. 层数从下往上数，最下面一层为第1层\n6. 每层固定7个位置，从左到右为第1位到第7位\n7. 先找到放满7个商品的那层作为基准，其他层的商品根据实际物理位置对齐到1-7位中的对应位号\n8. 只输出最终的列表，不要有任何其他文字或解释！"},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{shelf_base64}"}}
                ]
            )

            # 调用模型分析货架
            shelf_response = self.llm.invoke([shelf_system_prompt, human_msg_shelf])
            shelf_result = shelf_response.content.strip()

            # 提取纯列表
            shelf_match = re.search(r'\[\[.*\]\]', shelf_result, re.DOTALL)
            if shelf_match:
                shelf_result = shelf_match.group()
            else:
                # 如果没有匹配到标准格式，尝试处理其他可能的格式
                if shelf_result.startswith('[[') and shelf_result.endswith(']]'):
                    pass  # 已经是正确格式
                else:
                    print(f"警告: 货架分析结果格式异常: {shelf_result}")
                    shelf_result = "[]"

            return shelf_result

        except Exception as e:
            print(f"货架分析过程中发生错误: {e}")
            return "[]"

    def parse_shelf_positions(self, shelf_result):
        """
        解析货架分析结果，提取结构化的位置信息
        """
        try:
            # 尝试解析列表格式的结果
            items_list = ast.literal_eval(shelf_result)
            parsed_items = []

            for item in items_list:
                if len(item) >= 2:
                    item_name = str(item[0])
                    position_str = str(item[1])

                    # 解析位置字符串 "第X层第Y位"
                    layer_match = re.search(r'第(\d+)层', position_str)
                    position_match = re.search(r'第(\d+)位', position_str)

                    layer = int(layer_match.group(1)) if layer_match else 0
                    position = int(position_match.group(1)) if position_match else 0

                    parsed_items.append({
                        'name': item_name,
                        'layer': layer,
                        'position': position,
                        'position_str': position_str
                    })

            # 按层数和位置排序
            parsed_items.sort(key=lambda x: (x['layer'], x['position']))
            return parsed_items
        except Exception as e:
            print(f"解析货架位置时发生错误: {e}")
            return []

    def find_item_location(self, shelf_result, target_item):
        """
        在货架分析结果中查找特定物品的位置
        """
        parsed_items = self.parse_shelf_positions(shelf_result)

        for item in parsed_items:
            if target_item.lower() in item['name'].lower():
                return item

        return None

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
        for item in parsed_items:
            layer = item['layer']
            if layer not in items_per_layer:
                items_per_layer[layer] = 0
            items_per_layer[layer] += 1

        return {
            "total_items": len(parsed_items),
            "layers": max(items_per_layer.keys()) if items_per_layer else 0,
            "items_per_layer": items_per_layer
        }


def main():
    """
    示例使用
    """
    # 配置API密钥
    API_KEY = "sk-81f12e47e10442a3a6ba23c970680a88"

    # 创建货架识别器
    shelf_recognizer = ShelfRecognition(API_KEY)

    # 货架图片路径
    SHELF_IMAGE_PATH = "C:\\Users\\qjf12\\Desktop\\3.jpg"

    try:
        # 分析货架
        print("正在分析货架...")
        shelf_analysis = shelf_recognizer.analyze_shelf_items(SHELF_IMAGE_PATH)
        print(f"货架分析结果: {shelf_analysis}")

        # 解析结果
        parsed_items = shelf_recognizer.parse_shelf_positions(shelf_analysis)
        print("\n解析后的货架信息:")
        for item in parsed_items:
            print(f"物品: {item['name']}, 位置: {item['position_str']}")

        # 获取统计信息
        stats = shelf_recognizer.get_shelf_statistics(shelf_analysis)
        print(f"\n货架统计:")
        print(f"总物品数: {stats['total_items']}")
        print(f"总层数: {stats['layers']}")
        print(f"每层物品分布: {stats['items_per_layer']}")

        # 查找特定物品
        target = "苹果"
        location = shelf_recognizer.find_item_location(shelf_analysis, target)
        if location:
            print(f"\n找到 {target}: 位于 {location['position_str']}")
        else:
            print(f"\n未找到 {target}")

    except Exception as e:
        print(f"货架分析失败: {e}")


if __name__ == "__main__":
    main()