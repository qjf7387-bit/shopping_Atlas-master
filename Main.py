import os

# 下面代码是用来关闭占用端口的程序，注意处理意外关闭程序导致的，后台进程无法关闭，占用端口问题
with os.popen('netstat -aon|findstr "23334"') as res:
	res = res.read().split('\n')
	result = []
	try:
		for line in res:
			temp = [i for i in line.split(' ') if i != '']
			if len(temp) > 4:
				print({'pid': temp[4], 'address': temp[1], 'state': temp[3]})
				os.popen(f"taskkill -pid {temp[4]} -f")
	except:
		pass

import socket
import threading
import time
import serial
import Contorller
#from lists_confirm.code.ocr_utlis import *
import re
#from LightGlue.tzpymain import *
from enhanced_shelf_recognition import EnhancedShelfRecognition
import arm
import cv2
from API import analyze_shelf_with_details, extract_shopping_list, match_user_id
import API
import sys # 导入 sys 模块
import ast # 导入 ast 模块

# 存储货架和购物清单信息
shelf1_items = []  # 货架1商品列表: [商品及特点, 层数, 位数]
shelf2_items = []  # 货架2商品列表: [商品及特点, 层数, 位数]
shopping_list = [] # 购物清单列表: [物品, 品牌, 数量]
ocr_config={
    "widthImg":640,
    "heightImg":480,
    "paperPoints":([283.0, 283.0], [514.0, 282.0], [288.0, 409.0], [523.0, 408.0]),
    "rotation":False,
    "sharpness":1,
    "Brightness":1.5,
    "Contrast":-70,
    "imgPath" : ".\list_img",
    "saveImgPath":".\list_img\imgFinal.png",
    "saveImgPathWithIndex": ".\list_img\imgFinal_{}.png"  # 新增格式化路径
}

# 设置图像路径
LightGlue_config = {
    "imgGiven": r"LightGlue/target/given.png",
    "imgJudge": r"LightGlue/target/judge.png",
    "saveGivenFinal": r"LightGlue/target/givenFinal.png",
    "saveJudgeFinal": r"LightGlue/target/judgeFinal.png",
    "saveJudgeFinalWithIndex": r"LightGlue/target/judgeFinal_{}.png",  # 新增格式化路径
    "paperPointsGiven":([218.0, 55.0], [473.0, 395.0], [218.0, 395.0], [473.0, 55.0]),
    "paperPointsJudge":([300.0, 59.0], [500.0, 326.0], [300.0, 326.0], [500.0, 59.0]),
    "widthImg": 480,
    "heightImg": 640,
}
lightglue_ismatch_value = 145

# object_name_orderA = ["红色方块","旺仔牛奶","可口可乐","东鹏特饮","乐事薯片","蒙牛牛奶"]

# object_name_ch =["红色方砖", "绿色方砖", "黄色方砖", "蓝色方砖", "旺仔牛奶", 
#                  "AD 钙奶", "李子园", "养乐多", "可口可乐", "百事可乐",
#                  "芬达", "雪碧", "东鹏特饮", "加多宝", "红牛",
#                  "王老吉", "乐事薯片", "品客薯片", "薯愿薯片", "可比克", 
#                 "蒙牛牛奶", "金典牛奶", "伊利牛奶", "特仑苏",
#                 "物品名称","物品数量"]

# object_map_num = [[29],[30],[31],[32],[24,27],
#                   [28],[8],[9],[19,34],[18,20],
#                   [22],[25],[21],[33],[26],
#                   [23],[2,3,4],[36,35],[5,6,7],[0,1,15,16,17],
#                   [12],[13,14],[11],[10]]       #当前最后一个标签为36
global SHOULDER_CAMERA
global GRIB_CAMERA 
GRIB_CAMERA=2
SHOULDER_CAMERA=0


class SocketHandler:
    def __init__(self, port, handler):
        # 创建socket对象
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # 绑定到本地主机和指定端口
        self.sock.bind(('localhost', port))
        # 开始监听连接
        self.sock.listen(1)
        # 创建并启动处理连接的线程
        self.thread = threading.Thread(target=handler, args=(self.sock, port))
        self.thread.daemon = True
        self.thread.start()
def location_handle(sock, port): #处理定位用的回调程序
    conn, addr = sock.accept()
    while True:
        data = conn.recv(1024)
        if data:
            try:
                global Cur_x, Cur_y, Cur_theta
                data_str = data.decode()  # 将数据解码为字符串
                data_str = data_str.replace('Position: (', '').replace(')', '')  # 去除不需要的字符
                Cur_x, Cur_y, Cur_theta = map(float, data_str.split(',')[:3])  # 提取前三个坐标值并转换为浮点数
                #print(f'Received from {port}: ', data)
            except:
                pass

def yolo_handle(sock, port):  #处理大模型识别的回调程序
    conn, addr = sock.accept()
    global yolo_data_ready,photo_taken
    global goods_num
    global goods_poseX
    global goods_poseY
    while True:
        data = conn.recv(1024)
        if data:
            data_str = data.decode('utf-8')  # 将字节串解码为字符串
            if data_str.strip()=="photo_taken":
                photo_taken.set()
            if data_str.strip() == "empty":
                goods_num = -1
                yolo_data_ready.set()
                continue  # 跳过后续处理

            # 处理大模型识别结果
            items = re.split(r'Name:', data_str)
            for item in items:
                if item:  # 忽略空字符串
                    # 解析物品名称和位置
                    if re.match(r'^[\w\s\-\(\)]+,.*', item):
                        parts = item.split(',')
                        if len(parts) >= 2:
                            item_name = parts[0].strip()
                            position_info = parts[1].strip()

                            # 根据物品名称设置goods_num（这里需要根据实际情况映射）
                            goods_num = hash(item_name) % 100
                            goods_poseX = 320  # 默认中心位置
                            goods_poseY = 240  # 默认中心位置

                            print(f"识别到物品: {item_name}, 位置: {position_info}")

            yolo_data_ready.set()  # 标记数据已更新



def send_to_location(client_socket, text): #发送给定位程序的数据，例如自旋180°
    try:
        client_socket.send(text.encode())
    except (BrokenPipeError, OSError):
        print(f"Send data error in port 23334")


def llm_recognition(image_path):
    """直接调用大模型识别程序"""
    try:
        # 导入大模型识别模块
        from API import analyze_shelf_with_details

        # 调用大模型识别
        result = analyze_shelf_with_details(image_path)

        if result is None:
            print("大模型识别失败或未识别到物品")
            return "empty"

        # 从结果中提取物品信息
        parsed_items = result.get('parsed_items', [])

        # 转换为兼容YOLO格式的输出
        output = ""
        for item in parsed_items:
            item_id = hash(item['name']) % 100
            output += f"Name:{item['name']},num:{item_id},x:{item['position']},y:{item['layer']}\n"

        return output.strip()

    except Exception as e:
        print(f"大模型识别错误: {e}")
        return "empty"

def llm_recognition(image_path):
    """直接调用大模型识别程序"""
    try:
        # 导入大模型识别模块
        from API import analyze_shelf_with_details

        # 调用大模型识别
        result = analyze_shelf_with_details(image_path)

        if result is None:
            print("大模型识别失败或未识别到物品")
            return "empty"

        # 从结果中提取物品信息
        parsed_items = result.get('parsed_items', [])

        # 转换为兼容YOLO格式的输出
        output = ""
        for item in parsed_items:
            item_id = hash(item['name']) % 100
            output += f"Name:{item['name']},num:{item_id},x:{item['position']},y:{item['layer']}\n"

        return output.strip()

    except Exception as e:
        print(f"大模型识别错误: {e}")
        return "empty"

def llm_recognition_handler(sock, port):
    """大模型识别处理程序"""
    conn, addr = sock.accept()
    global yolo_data_ready, photo_taken
    global goods_num, goods_poseX, goods_poseY

    while True:
        data = conn.recv(1024)
        if data:
            data_str = data.decode('utf-8').strip()

            if data_str == "photo_taken":
                photo_taken.set()
                continue

            if data_str == "empty":
                goods_num = -1
                yolo_data_ready.set()
                continue

            # 处理大模型识别请求
            if data_str.startswith("recognize:"):
                # 获取图片路径
                image_path = data_str.split(":", 1)[1].strip()

                # 触发大模型识别
                recognition_result = trigger_llm_recognition(image_path)

                # 发送识别结果
                conn.send(recognition_result.encode())
                print(f"发送大模型识别结果: {recognition_result}")

            elif data_str == "get_status":
                # 返回当前状态
                status = f"goods_num:{goods_num},goods_poseX:{goods_poseX},goods_poseY:{goods_poseY}"
                conn.send(status.encode())

def trigger_llm_recognition(image_path):
    """触发大模型识别，返回识别结果"""
    global shelf_recognizer

    try:
        # 分析货架
        shelf_result = shelf_recognizer.analyze_shelf_items_enhanced(image_path)

        if shelf_result == "[]":
            print("警告: 未识别到任何物品")
            return "empty"

        # 解析结果
        parsed_items = shelf_recognizer.parse_shelf_positions(shelf_result)

        # 转换为兼容YOLO格式的输出
        output = ""
        for item in parsed_items:
            # 将物品名称映射为数字ID（简化处理）
            item_id = hash(item['name']) % 100
            output += f"Name:{item['name']},num:{item_id},x:{item['position']},y:{item['layer']}\n"

        return output.strip()

    except Exception as e:
        print(f"大模型识别失败: {e}")
        return "empty"

def connect_to_location(): #死循环连接定位程序socket，主要用于给定位程序发送反馈，例如自旋180°
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client_socket.setblocking(True)#阻塞模式
    connected = False
    while not connected:
        try:
            client_socket.connect(('localhost', 23334))
            connected = True
            print("connect to location success")
        except :
            time.sleep(1)
    return client_socket


Cur_x = 18 #机器人当前X坐标
Cur_y = 233 #机器人当前Y坐标
Cur_theta = 180 #机器人当前角度

Is_Finish = False #全部是否抓完
Is_Finish_firstseeA = False #A货架初见物品是否完成
Is_Finish_firstseeB = False #B货架初见物品是否完成
ShelvesAocr_Finish = False #A货架ocr上架是否完成
ShelvesBocr_Finish = False #B货架ocr上架是否完成


yolo_data_ready = threading.Event()
photo_taken=threading.Event()
ocr_worker_end = threading.Event()
stepper_motor_end = threading.Event()  #步进电机上升到第三层，多线程挂起时使用



goods_Aocr_num = [1, 1]
goods_Aocr_name = [[33], [38]]   
good_Aocr_points = [[110,265], [146,265]]
goods_Bocr_num = [1, 1]
goods_Bocr_name = [[21,48], [42]] 
good_Bocr_points = [[146,265], [110,265]]

goods_num = 0  #识别物品的标号，例如0表示薯片，1表示牛奶
goods_poseX = 0 #识别物品的X坐标
goods_poseY = 0 #识别物品的Y坐标

# 大模型识别相关配置
LLM_API_KEY = "ark-0c62b385-e65c-4fc9-ad0e-0c66d770009f-044c6"
LLM_IMAGE_PATH = "./shelf_images"  # 照片存储路径
# 任务2指定的查找商品列表（方便在此修改）
TASK2_SPECIFIC_ITEMS = ["RIO水蜜桃", "百事可乐", "维他奶", "旺仔牛奶"]

# ======================== 补货配置区 ========================
# 在此修改指定物品的目标货架和目标位置（第三层）
# 格式: "物品名称": {"shelf": "A"或"B", "target_index": 1-5}
RESTOCK_CONFIG = {
    "RIO水蜜桃": {"shelf": "B", "target_index": 2},
    "百事可乐":  {"shelf": "A", "target_index": 2},
    "维他奶":    {"shelf": "A", "target_index": 4},
    "旺仔牛奶":  {"shelf": "B", "target_index": 4}
}
# ============================================================

if not os.path.exists(LLM_IMAGE_PATH):
    os.makedirs(LLM_IMAGE_PATH)

# 初始化大模型识别器
shelf_recognizer = EnhancedShelfRecognition(LLM_API_KEY, task2_items=TASK2_SPECIFIC_ITEMS)
Target_goods_center = 400 #目标物品的中心坐标
diff_goods_center = 12 #目标物品的中心坐标运行误差
diff_last_x = 7
# goods_put_1 = [2,3,4,35,36,5,6,7,0,1,39,41,43,44,45,46]


#0-离家点、1-小桌点、2-货架1起点、3-货架1终点、4-货架2起点、5-货架2终点、6-回家点、7-B货架拍照点位、8-A货架拍照点位 9-人像识别点 10-购物清单识别点
points=[[25,235],[155,225],[85,180],[75,80],[235,80],[235,180],[25,235],[210,138],[95,123],[155,110],[155,235]]
#货架1的7个商品位置坐标
points_goods1=[[75,165.5],[75,151.5],[75,140.5],[75,128],[75,115.5],[75,103],[75,90.5]]
# 货架1抓取准备位置：y不变，x增大15
points_goods1_ready = [[p[0] + 15, p[1]] for p in points_goods1]

points_goods2=[[225,90.5],[225,103],[225,115.5],[225,128],[225,140.5],[225,151.5],[225,165.5]]#改了倒数第二个点
# 货架2抓取准备位置：y不变，x减小15
points_goods2_ready = [[p[0] - 15, p[1]] for p in points_goods2]
#货架1的五个商品位置坐标
points_goods1_3=[[75,165],[75,147.5],[75,130],[75,112.5],[75,95]]#点xy反了
# 货架1(5位)抓取准备位置：y不变，x增大15
points_goods1_3_ready = [[p[0] + 15, p[1]] for p in points_goods1_3]

points_goods2_3=[[230,97],[230,114.5],[230,132],[230,149.5],[230,167]]
# 货架2(5位)抓取准备位置：y不变，x减小15
points_goods2_3_ready = [[p[0] - 15, p[1]] for p in points_goods2_3]

point_start=[18, 233] #起点坐标
point_end=[290, 22] #终点坐标
points_turn=[[40,265],[220,265],[40,45],[220,45]] #过渡点
points_put=[[196,25],[166,25],[136,25],[106,25]]#放物品点从右到左，依次为4，3，2，1
def go_pose_fast(point,theta,Is_detecting):
    print('开始去点')
    angle_dif = 5
    if(Is_detecting == 0):
        while (abs(Cur_x - point[0]) > 3 or abs(Cur_y - point[1]) > 3):
            angle_dif = Contorller.robot_sendgoal_fast(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 150, Is_detecting)
        while (angle_dif > 3.1): # 确保自转角度到位
            angle_dif = Contorller.robot_sendgoal_fast(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 0, Is_detecting)
        Contorller.robot_stop()
    elif(Is_detecting == 1):
        Contorller.robot_sendgoal(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 50, Is_detecting)
def go_pose(point,theta,Is_detecting):
    print('开始去点')
    angle_dif = 5
    if(Is_detecting == 0):
        while (abs(Cur_x - point[0]) > 2 or abs(Cur_y - point[1]) > 2):
            angle_dif = Contorller.robot_sendgoal(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 100, Is_detecting)
        while (angle_dif > 3.1): # 确保自转角度到位
            angle_dif = Contorller.robot_sendgoal(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 0, Is_detecting)
        Contorller.robot_stop()
    elif(Is_detecting == 1):
        Contorller.robot_sendgoal(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 50, Is_detecting)
def go_pose_accurate(point,theta,Is_detecting):
    print('开始去点')
    angle_dif = 5
    if(Is_detecting == 0):
        while (abs(Cur_x - point[0]) > 1.5 or abs(Cur_y - point[1]) > 1.5):
            angle_dif = Contorller.robot_sendgoal(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 50, Is_detecting)
        while (angle_dif > 3.1): # 确保自转角度到位
            angle_dif = Contorller.robot_sendgoal(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 0, Is_detecting)
        Contorller.robot_stop()
    elif(Is_detecting == 1):
        Contorller.robot_sendgoal(Cur_x, Cur_y, Cur_theta, point[0], point[1], theta, 50, Is_detecting)


def test_movement():
    """
    测试程序：让机器人从起点出发，维持90度的方向运动到小桌点，向右旋转90度，再到货架1起点，向右旋转90度，然后依次移动到7个商品的位置然后运动到人像识别点，向右旋转90度，最后运动到终点
    """
    global Cur_x, Cur_y, Cur_theta
    print("=== 开始底盘运动测试程序 ===")

    # 1. 从起点出发，维持90度的方向运动到小桌点
    print(f"从起点({point_start})到小桌点({points[1]})...")
    time.sleep(2)
    go_pose(points[1], 180, 0) # 移动到小桌点，并面朝 180 度 (面向小桌)
    time.sleep(2)
    go_pose(points[10], 180, 0) # 移动到购物清单识别点，并面朝 180 度 (面向小桌)
    time.sleep(2)
    print(f"到达购物清单识别点，当前位置: ({Cur_x:.2f}, {Cur_y:.2f}, {Cur_theta:.2f})")


    # 3. 再到货架1起点
    print(f"到货架1起点({points[2]})...")
    go_pose(points[2], 270, 0) # 移动到货架1起点，并面朝 270 度 (面向货架)
    time.sleep(2)
    print(f"到达货架1起点，当前位置: ({Cur_x:.2f}, {Cur_y:.2f}, {Cur_theta:.2f})")



    # 5. 依次移动到7个商品的位置
    print("依次移动到7个商品位置...")
    for i, item_point in enumerate(points_goods1):
        print(f"移动到货架1商品位置 {i+1}: {item_point}...")
        go_pose_accurate(item_point, 270, 0) # 移动到商品位置，并面朝 270 度 (面向商品)
        time.sleep(2)
        print(f"到达商品位置 {i+1}，当前位置: ({Cur_x:.2f}, {Cur_y:.2f}, {Cur_theta:.2f})")

    # 6. 运动到人像识别点
    print(f"运动到人像识别点({points[9]})...")
    go_pose(points[9], 0, 0) # 移动到人像识别点，并面朝 0 度
    time.sleep(2)
    print(f"到达人像识别点，当前位置: ({Cur_x:.2f}, {Cur_y:.2f}, {Cur_theta:.2f})")


    # 8. 最后运动到终点
    print(f"运动到终点({point_end})...")
    go_pose(point_end, 0, 0) # 移动到终点，并面朝 0 度
    time.sleep(2)
    print(f"到达终点，当前位置: ({Cur_x:.2f}, {Cur_y:.2f}, {Cur_theta:.2f})")

    print("=== 底盘运动测试程序完成 ======")


def go_home():
    go_pose(points[11],0,0)
    Contorller.robot_detect(2)
    go_pose(points[12],0,0)
    Contorller.robot_posecorrect(3)

def identify_shelf(save_path="shelf_photo.jpg", camera_index=SHOULDER_CAMERA, shopping_list_path=None):
    """
    全能货架识别：一次性完成通用识别、购物清单匹配和指定物品查找
    """
    # 拍照前确保步进电机处于拍照高度 (第4层通常为预设的拍照观察高度)
    print("⚙️ 正在将步进电机移至拍照位置...")
    Contorller.robot_detect(4, 0)
    time.sleep(1.5) # 等待电机到位

    start_time = time.time()
    cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_BRIGHTNESS, 110)    # 降低亮度防止边缘过曝
    cap.set(cv2.CAP_PROP_AUTO_WB, 0)
    cap.set(cv2.CAP_PROP_WB_TEMPERATURE, 4000)
    
    time.sleep(1.5)
    for _ in range(20): cap.read()
    ret, frame = cap.read()
    if ret:
        cv2.imwrite(save_path, frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        print(f"📸 拍照完成 (已应用冷色调和亮度修正): {save_path}")
    cap.release()
    
    if not ret:
        print("❌ 拍照失败")
        return [], "[]", "[]"

    # 调用 API.py 中的大模型识别函数，传入购物清单路径
    result = analyze_shelf_with_details(save_path, shopping_list_path)
    end_time = time.time()
    duration = end_time - start_time
    print(f"⏱️ 本次大模型识别耗时: {duration:.2f} 秒")
    
    items = []
    result_need = "[]"
    result_up = "[]"
    
    if result:
        if 'parsed_items' in result:
            for item in result['parsed_items']:
                items.append([item['name'], item['layer'], item['position']])
        result_need = result.get('result_need', "[]")
        result_up = result.get('result_up', "[]")
        
    return items, result_need, result_up

def photo_shopping_list(save_path="shopping_list.jpg", camera_index=GRIB_CAMERA):
    """
    拍照并识别购物清单：使用 API.py 中的第一个识别函数
    """
    # 拍照前确保步进电机处于拍照高度


    # start_time = time.time()
    cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_BRIGHTNESS, 120)    # 稍微提高亮度以便看清文字
    
    time.sleep(1.5)
    for _ in range(20): cap.read()
    ret, frame = cap.read()
    if ret:
        cv2.imwrite(save_path, frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        print(f"📸 购物清单拍照完成: {save_path}")
    cap.release()
    
    if not ret:
        print("❌ 拍照失败")
        return "[]"

    # 调用 API.py 中的 extract_shopping_list 函数
    # print("正在解析购物清单图片...")
    # result = extract_shopping_list(save_path)
    # end_time = time.time()
    # duration = end_time - start_time
    # print(f"⏱️ 购物清单识别耗时: {duration:.2f} 秒")
    # return result

def identify_user_id(target_save_path="captured_person.jpg", ref_image_path=None, camera_index=SHOULDER_CAMERA):
    """
    匹配用户ID：将【购物清单图片】（包含4个头像）与【现场拍摄的用户照片】进行比对
    target_save_path: 现场拍摄的用户照片保存路径
    ref_image_path: 购物清单图片的路径（包含1-4号候选头像）
    """
    if not ref_image_path or not os.path.exists(ref_image_path):
        print(f"❌ 错误：找不到参考图片（清单图）: {ref_image_path}")
        return "None"

    # 0. 拍照前确保步进电机处于拍照高度
    print("⚙️ 正在将步进电机移至拍照位置...")
    Contorller.robot_detect(6, 0)
    time.sleep(1)

    # 1. 拍摄现场用户的照片
    print("正在拍摄现场用户照片...")
    start_time = time.time()
    cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    
    time.sleep(1.5)
    for _ in range(20): cap.read()
    ret, frame = cap.read()
    if ret:
        cv2.imwrite(target_save_path, frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        print(f"📸 现场用户拍照完成: {target_save_path}")
    cap.release()
    
    if not ret:
        print("❌ 拍照失败")
        return "None"

    # 2. 调用 API.py 中的 match_user_id 函数进行比对
    # API.py 的 match_user_id(ref, target) 要求：
    # ref (第一张图) 是有4个头像的图
    # target (第二张图) 是目标用户图
    print(f"正在将现场照片与清单图 {ref_image_path} 进行比对...")
    shopping_list_result, result = API.process_shopping_and_user(ref_image_path, target_save_path)
    end_time = time.time()
    duration = end_time - start_time
    print(f"⏱️ 用户ID匹配耗时: {duration:.2f} 秒")
    return shopping_list_result, result

def test_identify_shelf(test_image_path="shelf1.jpg", shopping_list_path=None):
    """
    测试全能识别：使用现有图片进行测试
    """
    print(f"🧪 开始识别测试，使用图片: {test_image_path}")
    start_time = time.time()
    
    # 直接调用 API.py 中的大模型识别函数
    result = analyze_shelf_with_details(test_image_path, shopping_list_path)
    
    end_time = time.time()
    duration = end_time - start_time
    
    items = []
    result_need = "[]"
    result_up = "[]"
    
    if result:
        if 'parsed_items' in result:
            for item in result['parsed_items']:
                items.append([item['name'], item['layer'], item['position']])
        result_need = result.get('result_need', "[]")
        result_up = result.get('result_up', "[]")
    
    print(f"✅ 测试完成，识别到 {len(items)} 个物品")
    print(f"任务1结果: {result_need}")
    print(f"任务2结果: {result_up}")
    print(f"⏱️ 本次大模型识别耗时: {duration:.2f} 秒")
    return items, result_need, result_up

global SHOPPING_LIST_SAVE_PATH

def goods():
    # 2. 传入刚才拍到的清单图片进行货架全能识别
    print("\n--- 步骤2：识别货架商品 ---")
    shelf1_items, result_need, result_up = identify_shelf("shelf1.jpg", camera_index=SHOULDER_CAMERA, shopping_list_path=SHOPPING_LIST_SAVE_PATH)
    print("\n--- 最终识别汇总 ---")
    print(f"购物清单匹配 (result_need): {result_need}")
    print(f"固定物品查找 (result_up): {result_up}")
    for item in shelf1_items:
        print(f"通用识别结果 -> 物品: {item[0]}, 位置: 第{item[1]}层第{item[2]}位")
def execute_restocking_tasks(result_up_str):
    """
    根据识别到的 result_up 执行补货任务
    result_up_str: 字符串格式的列表，如 "[[商品,1,位置], ...]"
    """
    import ast
    try:
        print(f"execute_restocking_tasks 接收到的 result_up_str: {result_up_str}") # 添加调试信息
        # 将字符串解析为 Python 列表
        # 如果 LLM 返回的是 result_up = [[...]] 这种形式，需要处理一下
        if "result_up =" in result_up_str:
            result_up_str = result_up_str.split("result_up =")[1].strip()
            print(f"execute_restocking_tasks 处理后的 result_up_str: {result_up_str}") # 添加调试信息
        
        # 在 ast.literal_eval() 之前，将所有未加引号的 '无' 替换为带引号的字符串 '无'
        result_up_str = result_up_str.replace(",无,", ",'无',")
        result_up_str = result_up_str.replace("[无,", "['无',")
        result_up_str = result_up_str.replace(",无]", ",'无']")
        print(f"execute_restocking_tasks 替换'无'后的 result_up_str: {result_up_str}") # 添加调试信息
        
        items_to_restock = ast.literal_eval(result_up_str)
        
        print(f"\n🚀 开始执行补货流程，共 {len(items_to_restock)} 项任务")
        
        for task in items_to_restock:
            if len(task) < 3: continue
            
            # 统一转换为字符串处理，避免类型不匹配
            name = str(task[0]).strip()
            layer = str(task[1]).strip()
            pos = str(task[2]).strip()
            
            # 检查是否在第一层找到（兼容字符串 '1' 和数字 1）
            if layer != "1" or pos == "无":
                print(f"⏩ 跳过 {name}: 不在第一层 (实际层: {layer}) 或未找到 (实际位: {pos})")
                continue
            
            # 从 pos 字符串中提取数字部分
            match = re.match(r'(\d+)', pos)
            if not match:
                print(f"❌ 无法从位置信息中提取数字: {pos}，跳过 {name}")
                continue
            
            source_index_str = match.group(1)
            
            # 检查该商品是否在补货配置中
            if name in RESTOCK_CONFIG:
                config = RESTOCK_CONFIG[name]
                target_shelf = config["shelf"]
                target_pos = config["target_index"]
                
                print(f"📦 正在补货: {name} (从1层{pos}位 -> {target_shelf}货架3层{target_pos}位)")
                
                if target_shelf == "A":
                    Contorller.restock_shelf_A(
                        go_pose_accurate,
                        source_index=int(source_index_str),
                        source_layer=1,
                        target_index=target_pos,
                        points_goods=points_goods1,
                        points_ready=points_goods1_ready,
                        points_restock=points_goods1_3,
                        points_restock_ready=points_goods1_3_ready
                    )
                elif target_shelf == "B":
                    Contorller.restock_shelf_B(
                        go_pose_accurate,
                        source_index=int(source_index_str),
                        source_layer=1,
                        target_index=target_pos,
                        points_goods=points_goods2,
                        points_ready=points_goods2_ready,
                        points_restock=points_goods2_3,
                        points_restock_ready=points_goods2_3_ready
                    )
                time.sleep(1)
            else:
                print(f"❓ 商品 {name} 不在补货配置中，跳过")
    except Exception as e:
        print(f"❌ 执行补货任务时发生错误: {e}")

def put_item_to_user_box(go_pose_accurate_func, user_box_index, target_theta, points_put):
    """
    将物品放置到指定的用户框中
    :param go_pose_accurate_func: 用于精准移动的函数
    :param user_box_index: 用户框的索引 (0-3), 对应 points_put 中的位置
    :param target_theta: 放置时的机器人朝向
    :param points_put: 放置点坐标列表
    """
    print(f"📦 正在将物品放置到用户框 {user_box_index + 1}...")
    
    if not (0 <= user_box_index < len(points_put)):
        print(f"❌ 用户框索引 {user_box_index} 无效。")
        return False

    put_point = points_put[user_box_index]

    # 1. 运动到放置点
    print(f"步骤1: 运动到放置点 {put_point}...")
    go_pose_accurate_func(put_point, target_theta, 0)
    time.sleep(0.5)

    # 2. 降低机械臂并松开爪子
    print("步骤2: 降低机械臂并松开爪子...")
    global arm
    if arm:
        # 假设需要将手腕放平并降低到一定角度以便放置
        arm.move_joint('wrist_flex', -90) # 摆平手腕
        time.sleep(1)
        arm.move_joint('gripper', 27) # 松开爪子
        time.sleep(1)
        # 抬起机械臂，准备离开
        arm.move_joint('wrist_flex', 0)
        time.sleep(0.5)
    else:
        print("❌ 机械臂未连接，无法执行放置操作。")
        return False
    
    print(f"✅ 物品已放置到用户框 {user_box_index + 1}。")
    return True

def execute_shopping_tasks_shelf_A(matched_shopping_list_items):
    """
    根据匹配到的购物清单商品，执行购物任务（抓取并放置到用户框）
    :param matched_shopping_list_items: 匹配到的购物清单商品列表 (result_need_parsed)
                                        格式：[{'name': str, 'layer': int, 'row_numeric': int, 'position': int}, ...]
    """
    print("\n--- 步骤5：执行货架A购物任务 ---")

    if not matched_shopping_list_items:
        print("🛒 购物清单为空或未匹配到任何商品，无需购物。")
        return

    user_box_counter = 0
    target_theta_for_put = 0 # 假设放置时机器人面向0度

    for item_data in matched_shopping_list_items:
        item_name = item_data['name']
        layer = item_data['layer']
        row_numeric = item_data['row_numeric']
        position = item_data['position']

        print(f"🛍️ 正在处理购物清单商品: {item_name} (位于层:{layer}, 排:{'前排' if row_numeric == 0 else '后排'}, 位:{position})")

        # 映射逻辑：将 layer, row_numeric, position 映射到 grab_item_shelf_A 的 position_index (1-7)
        # 假设：
        # 第二层前排1 -> position_index 1
        # 第二层前排2 -> position_index 2
        # 第二层后排1 -> position_index 3
        # 其他层直接使用 position 作为 position_index
        if layer == 2:
            if row_numeric == 0 and position == 1:
                shelf_position_index = 1
            elif row_numeric == 0 and position == 2:
                shelf_position_index = 2
            elif row_numeric == 1 and position == 1:
                shelf_position_index = 3
            else:
                print(f"⚠️ 无法将 {item_name} 的位置 (层:{layer}, 排:{row_numeric}, 位:{position}) 映射到货架抓取索引，跳过。")
                continue
        elif layer == 1: # 假设第一层直接使用 position 作为 position_index
            shelf_position_index = position
        else:
            print(f"⚠️ 无法处理商品 {item_name} 的层数 {layer}，跳过。")
            continue

        # 抓取物品
        grab_success = Contorller.grab_item_shelf_A(
            go_pose_accurate,
            position_index=shelf_position_index,
            layer=layer,
            points_goods=points_goods1, # 假设所有商品都在货架A
            points_ready=points_goods1_ready
        )

        if grab_success:
            # 放置物品到用户框
            put_success = put_item_to_user_box(
                go_pose_accurate,
                user_box_index=user_box_counter,
                target_theta=target_theta_for_put,
                points_put=points_put
            )
            if put_success:
                user_box_counter = (user_box_counter + 1) % len(points_put) # 循环使用用户框
            else:
                print(f"❌ 放置商品 {item_name} 到用户框失败。")
        else:
            print(f"❌ 抓取商品 {item_name} 失败。")

    print("✅ 货架A购物任务执行完毕。")


def execute_shopping_tasks_shelf_B(matched_shopping_list_items):
    """
    根据匹配到的购物清单商品，执行购物任务（抓取并放置到用户框）
    :param matched_shopping_list_items: 匹配到的购物清单商品列表 (result_need_parsed)
                                        格式：[{'name': str, 'layer': int, 'row_numeric': int, 'position': int}, ...]
    """
    print("\n--- 步骤5：执行货架B购物任务 ---")

    if not matched_shopping_list_items:
        print("🛒 购物清单为空或未匹配到任何商品，无需购物。")
        return

    user_box_counter = 0
    target_theta_for_put = 0 # 假设放置时机器人面向0度

    for item_data in matched_shopping_list_items:
        item_name = item_data['name']
        layer = item_data['layer']
        row_numeric = item_data['row_numeric']
        position = item_data['position']

        print(f"🛍️ 正在处理购物清单商品: {item_name} (位于层:{layer}, 排:{'前排' if row_numeric == 0 else '后排'}, 位:{position})")

        # 映射逻辑：将 layer, row_numeric, position 映射到 grab_item_shelf_A 的 position_index (1-7)
        # 假设：
        # 第二层前排1 -> position_index 1
        # 第二层前排2 -> position_index 2
        # 第二层后排1 -> position_index 3
        # 其他层直接使用 position 作为 position_index
        if layer == 2:
            if row_numeric == 0 and position == 1:
                shelf_position_index = 1
            elif row_numeric == 0 and position == 2:
                shelf_position_index = 2
            elif row_numeric == 1 and position == 1:
                shelf_position_index = 3
            else:
                print(f"⚠️ 无法将 {item_name} 的位置 (层:{layer}, 排:{row_numeric}, 位:{position}) 映射到货架抓取索引，跳过。")
                continue
        elif layer == 1: # 假设第一层直接使用 position 作为 position_index
            shelf_position_index = position
        else:
            print(f"⚠️ 无法处理商品 {item_name} 的层数 {layer}，跳过。")
            continue

        # 抓取物品
        grab_success = Contorller.grab_item_shelf_B(
            go_pose_accurate,
            position_index=shelf_position_index,
            layer=layer,
            points_goods=points_goods2, # 假设所有商品都在货架B
            points_ready=points_goods2_ready
        )

        if grab_success:
            # 放置物品到用户框
            put_success = put_item_to_user_box(
                go_pose_accurate,
                user_box_index=user_box_counter,
                target_theta=target_theta_for_put,
                points_put=points_put
            )
            if put_success:
                user_box_counter = (user_box_counter + 1) % len(points_put) # 循环使用用户框
            else:
                print(f"❌ 放置商品 {item_name} 到用户框失败。")
        else:
            print(f"❌ 抓取商品 {item_name} 失败。")

    print("✅ 货架B购物任务执行完毕。")

def test_restock_flow_B():
    """
    专门测试货架B补货的流程：
    使用固定的清单图片，只拍货架B照片并执行补货
    """
    print("\n=== 🧪 开始货架B补货测试流程 ===")
    
    # 1. 准备机械臂姿态
    print("步骤1: 机械臂准备拍照姿态...")
    Contorller.arm_ready_photo()
    
    # 2. 移动到货架B拍照点位
    print(f"步骤2: 移动到货架B拍照点 {points[7]}...")
    go_pose(points[7], 90, 0) # 货架B朝向通常为 90 度
    time.sleep(1)
    
    # 3. 拍照并识别（清单使用固定路径）
    print("步骤3: 拍摄货架B照片并结合清单进行识别...")
    FIXED_LIST_PATH = "C:\\Users\\qjf12\\Desktop\\1.png"
    shelf_items, result_need, result_up = identify_shelf("shelf_B_test.jpg", camera_index=0, shopping_list_path=FIXED_LIST_PATH)
    
    print(f"识别完成。原始任务2(补货)结果 result_up: {result_up}")
    time.sleep(1)
    # 4. 执行补货
    if result_up != "[]":
        print("步骤4: 开始执行自动补货...")
        print(f"execute_restocking_tasks 传入的 result_up_str (处理前): {result_up}") # 添加调试信息
        execute_restocking_tasks(result_up)
    else:
        print("⚠️ 未在第一层识别到需要补货的商品，补货停止。")
    print("=== 🧪 货架B补货测试流程结束 ===")

#=============主程序=================
if  __name__ == '__main__':
#=========自动连接下位机============
#=========自动连接下位机结束=========
#=========初始化定位===========
    location_socket = SocketHandler(23333, location_handle) # 创建定位程序数据接收socket
    client_socket = connect_to_location() # 连接定位程序反馈socket
#========初始化定位结束=========

#========初始化机械臂===========
    try:
        Contorller.arm = arm.ARM101(port="COM3", robot_id="my_follower_arm") # 假设机械臂连接在COM3端口
        if not Contorller.arm.connect():
            print("❌ 机械臂连接失败，请检查端口和设备，程序退出。")
            sys.exit(1) # 连接失败时退出程序
        print("✅ 机械臂连接成功。")
    except Exception as e:
        print(f"❌ 机械臂初始化失败: {e}")
        print("程序退出。")
        sys.exit(1) # 初始化失败时退出程序
#========初始化机械臂结束=========
    time.sleep(7)
#=======初始化步进电机==========
    print('初始化步进电机')
    Contorller.robot_detect(5,0)
    time.sleep(4)
#=======初始化步进电机结束=======

#==========购物清单识别和用户匹配==========
    go_pose_fast(points[1], 180, 0) # 前往小桌点
    time.sleep(0.5)
    go_pose(points[10], 180, 0) # 前往购物清单识别点
    print("\n--- 步骤1：拍摄购物清单 ---")
    time.sleep(1)
    Contorller.arm_ready_shopping_list() # 切换到拍清单姿态
    SHOPPING_LIST_SAVE_PATH = "captured_shopping_list.jpg"
    #拍摄购物清单图片
    photo_shopping_list(SHOPPING_LIST_SAVE_PATH, camera_index=GRIB_CAMERA)
    go_pose_fast(points[1],180,0)
    Contorller.robot_turn(180,200,1)
    time.sleep(1)
    go_pose_fast(points[9],0,0)
    # 2. 拍摄现场用户并与清单图进行比对
    print("\n--- 步骤2：用户身份比对 ---")
    # 这里可以根据需要调整姿态，目前沿用拍清单姿态或切换
    Contorller.arm_ready_photo()
    shopping_list_result, user_id = identify_user_id(target_save_path="captured_actual_user.jpg", ref_image_path=SHOPPING_LIST_SAVE_PATH)
#=======购物清单识别和用户匹配结束=======

#==========货架A任务===========
    print("\n--- 步骤3：识别货架商品 ---")
    go_pose(points[7],90,0)#运动到货架B拍照点位
    Contorller.arm_ready_photo() # 切换到拍货架姿态
    shelf1_items, result_need, result_up = identify_shelf("shelf1.jpg", camera_index=SHOULDER_CAMERA, shopping_list_path=SHOPPING_LIST_SAVE_PATH)
    # 4. 执行补货任务
    print("\n--- 步骤4：执行补货任务 ---")
    execute_restocking_tasks(result_up)
    # 5. 执行购物任务
    print("\n--- 步骤5：执行货架A购物任务 ---")
    execute_shopping_tasks_shelf_B(result_need)

#==============补货测试=================  
    # 补货测试：将 A 货架第 1 层第 1 位的物品，补到第 3 层第 2 位
    # Contorller.restock_shelf_A(
    #     go_pose_accurate,
    #     source_index=1,        # 初始位号
    #     source_layer=1,        # 初始层数
    #     target_index=2,        # 目标补货位号 (1-5)
    #     points_goods=points_goods1,
    #     points_ready=points_goods1_ready,
    #     points_restock=points_goods1_3,
    #     points_restock_ready=points_goods1_3_ready
    # )
 #==============抓取测试=================  
    # 抓取测试：抓取 A 货架第 1 层第 1 位的物品
    # Contorller.grab_item_shelf_A(
    #     go_pose_accurate, 
    #     position_index=1, 
    #     layer=1, 
    #     points_goods=points_goods1, 
    #     points_ready=points_goods1_ready
    # )
    
    # Contorller.test_grab_flow()
    print("输出完成")
    

