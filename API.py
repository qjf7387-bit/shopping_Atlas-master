from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import base64
import re

# ======================== 配置项 ========================
# 豆包API密钥
YOUR_API_KEY = "ark-0c62b385-e65c-4fc9-ad0e-0c66d770009f-044c6"
# 购物清单图片路径（聊天截图，包含用户发送的购物需求）
IMAGE_GOODS_PATH = "C:\\Users\\qjf12\\Desktop\\1.png"
# 目标用户头像图片路径（用于匹配是哪个用户发的清单）
IMAGE_CUS_PATH = "C:\\Users\\qjf12\\Desktop\\2.png"


def image_to_base64(image_path):
    """将本地图片文件读取并转为base64编码字符串，供视觉模型识别使用"""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


# 初始化LangChain OpenAI客户端（豆包Seed 2.0 Mini）
llm = ChatOpenAI(
    api_key=YOUR_API_KEY,
    base_url="https://ark.cn-beijing.volces.com/api/v3",  # 豆包API端点
    model="doubao-seed-2-0-mini-260215",
    temperature=0  # 关闭随机性，保证输出稳定
)

# 初始化增强版货架识别器（使用同一个API密钥）
from enhanced_shelf_recognition import EnhancedShelfRecognition
shelf_recognizer = EnhancedShelfRecognition(YOUR_API_KEY)

def extract_shopping_list(image_path):
    """从聊天截图提取购物清单"""
    base64_image = image_to_base64(image_path)
    system_prompt = SystemMessage(content="你是严格的格式输出助手，仅输出指定列表格式，无任何解释、说明、代码块标记！品牌未明确填无，数量为数字。")
    human_msg = HumanMessage(
        content=[
            {"type": "text", "text": "识别图片中聊天框文字，按[['物品','品牌',数量]]格式输出，仅输出该列表！"},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
        ]
    )
    response = llm.invoke([system_prompt, human_msg])
    result = response.content.strip()
    match = re.search(r'\[\[.*\]\]', result, re.DOTALL)
    return match.group() if match else result

def match_user_id(cus_image_path, goods_image_path):
    """匹配用户ID"""
    base64_cus = image_to_base64(cus_image_path)
    base64_goods = image_to_base64(goods_image_path)
    system_prompt = SystemMessage(content="你是严格的格式输出助手，仅输出指定列表格式，无 any 解释、说明、代码块标记！品牌未明确填无，数量为数字。")
    human_msg = HumanMessage(
        content=[
            {"type":"text", "text": "第一张图片有4个用户头像（从左到右1/2/3/4号），第二张图片的用户是目标用户，仅输出匹配的数字ID，无任何文字！"},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_cus}"}},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_goods}"}}
        ]
    )
    response = llm.invoke([system_prompt, human_msg])
    result = response.content.strip()
    match = re.search(r'\d+', result)
    return match.group() if match else result

def process_shopping_and_user(shopping_list_image_path, user_photo_path):
    """
    融合购物清单识别和用户身份匹配功能。
    输入两张图片路径，输出购物清单内容和匹配到的用户ID。

    :param shopping_list_image_path: 购物清单图片文件的路径
    :param user_photo_path: 用户头像图片文件的路径
    :return: (shopping_list_result, user_id)
             shopping_list_result: 解析后的购物清单列表（字符串形式，可能需要进一步 ast.literal_eval）
             user_id: 匹配到的用户ID（字符串形式，如果未匹配到可能为 None 或空字符串）
    """
    print(f"开始处理购物清单图片: {shopping_list_image_path}")
    shopping_list_result = extract_shopping_list(shopping_list_image_path)
    print(f"购物清单识别结果: {shopping_list_result}")

    print(f"开始匹配用户身份，使用用户照片: {user_photo_path}")
    # match_user_id 要求第一个参数是包含4个头像的清单图，第二个参数是目标用户图
    user_id = match_user_id(shopping_list_image_path, user_photo_path)
    print(f"用户ID匹配结果: {user_id}")

    return shopping_list_result, user_id

def analyze_shelf_with_details(shelf_image_path, shopping_list_result_str=None):
    """
    分析货架照片，返回识别到的商品列表、位置信息和统计数据
    流程：调用视觉模型识别 -> 解析结构化数据 -> 统计信息
    返回: dict（raw_result, parsed_items, statistics, result_need, result_up）或 None
    """
    try:
        print(f"正在分析货架图片: {shelf_image_path}")

        # 如果提供了购物清单字符串，则更新 shelf_recognizer 中的购物清单数据
        if shopping_list_result_str:
            try:
                shopping_list_data = ast.literal_eval(shopping_list_result_str)
                shelf_recognizer.set_shopping_list_data(shopping_list_data)
                print("已更新 shelf_recognizer 中的购物清单数据。")
            except Exception as e:
                print(f"解析购物清单字符串时发生错误: {e}")

        # 调用全能识别函数
        all_results = shelf_recognizer.analyze_shelf_items_enhanced(shelf_image_path)
        
        # 分隔结果
        parts = all_results.split('====')
        shelf_analysis = parts[0].strip() if len(parts) > 0 else "[]"
        result_need = parts[1].strip() if len(parts) > 1 else "[]"
        result_up = parts[2].strip() if len(parts) > 2 else "[]"

        # 尝试从 shelf_analysis 中提取列表部分 (处理可能存在的 result_total = 前缀)
        if 'result_total =' in shelf_analysis:
            shelf_analysis = shelf_analysis.split('result_total =')[1].strip()

        # 将原始列表字符串解析为结构化数据（名称、层数、位号）
        parsed_items = shelf_recognizer.parse_shelf_positions(shelf_analysis)
        # 统计货架信息（总商品数、层数、每层商品数）
        stats = shelf_recognizer.get_shelf_statistics(shelf_analysis)

        return {
            'raw_result': shelf_analysis,
            'parsed_items': parsed_items,
            'statistics': stats,
            'result_need': result_need,
            'result_up': result_up
        }

    except Exception as e:
        print(f"货架分析过程中发生错误: {e}")
        return None



if __name__ == "__main__":
    # ======================== 第一步：从聊天截图提取购物清单 ========================
    print("正在提取购物清单...")
    goods_result = extract_shopping_list(IMAGE_GOODS_PATH)
    print("购物清单结果：", goods_result)

    # ======================== 第二步：匹配用户ID ========================
    print("正在匹配用户ID...")
    id_result = match_user_id(IMAGE_CUS_PATH, IMAGE_GOODS_PATH)
    print("用户ID结果：", id_result)

    # ======================== 主流程：分析货架 + 查找购物清单中商品的位置 ========================
    SHELF_IMAGE_PATH = "C:\\Users\\qjf12\\Desktop\\3.jpg"  # 货架图片路径
    try:
        # 1. 调用全能识别函数 (一次性完成通用识别、任务1、任务2)
        shelf_result = analyze_shelf_with_details(SHELF_IMAGE_PATH, IMAGE_GOODS_PATH)
        
        if shelf_result:
            print("\n=== 全能识别结果 ===")
            print("通用识别列表:", shelf_result['raw_result'])
            print("任务1 (购物清单) 匹配结果:", shelf_result['result_need'])
            print("任务2 (固定物品) 匹配结果:", shelf_result['result_up'])
            
            print("\n=== 购物清单物品位置查询 (基于通用识别) ===")

            # 从第一步提取的购物清单中取出物品名称列表
            import ast
            target_items_with_brands = []
            try:
                goods_list = ast.literal_eval(goods_result)
                for item in goods_list:
                    if len(item) >= 1:
                        item_name = item[0]
                        brand_keyword = item[1] if len(item) >= 2 else None
                        target_items_with_brands.append({'name': item_name, 'brand': brand_keyword})
            except Exception as e:
                print(f"解析购物清单时发生错误: {e}")
                target_items_with_brands = [] 

            # 逐个在货架结果中查找购物清单中的商品
            for target_item_info in target_items_with_brands:
                target_name = target_item_info['name']
                target_brand = target_item_info['brand']

                # 使用 shelf_recognizer 查找位置
                location = shelf_recognizer.find_item_location(
                    shelf_result['raw_result'], target_name, target_brand
                )
                if location:
                    print(f"[OK] {target_name}: 位于 第{location['layer']}层第{location['position']}位")
                else:
                    # 精确匹配失败，尝试模糊匹配（查找名称中包含目标关键字的相似商品）
                    similar_items = shelf_recognizer.find_similar_items(
                        shelf_result['raw_result'], target_name, target_brand
                    )
                    if similar_items:
                        print(f"[OK] 找到 {target_name} 的相似商品:")
                        for item in similar_items:
                            print(f"  - {item['name']}: 位于 第{item['layer']}层第{item['position']}位")
                    else:
                        print(f"[X] 未找到 {target_name} 或相似商品")

    except Exception as e:
        print(f"货架分析失败: {e}")
