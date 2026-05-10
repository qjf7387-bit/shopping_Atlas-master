import serial
import time
from math import atan2, pi
import math
from arm import ARM101
# ser = serial.Serial('COM6', 115200)  # 请根据实际情况修改串口号和波特率  \\\\.\\COM12
from serial.tools import list_ports
def find_CH340_port():
    ports = list_ports.comports()
    for port in ports:
        if "CH340" in port.description:
            print(f"打开串口成功{port}")
            return port.device
    # return None

port = find_CH340_port()
if port is not None:
    ser = serial.Serial(port, 115200, timeout=0.1) # 设置超时，防止 readline 永久阻塞
else:
    print("没有找到包含'CH340'的串口")

is_rotation = False
arm = None
#通信格式 0x42(B):数据帧头 0x5A(Z):数据帧尾  M(move):底盘移动  R(revolve)：底盘旋转  A(arm)：机械臂移动  S(stop)：底盘停止  D(detect):探测货架 Z:数据帧尾  
#=======运动到=======
def robot_sendgoal(Cur_x, Cur_y, Cur_theta, x, y, theta, speed, Is_detecting): # Is_detecting 0 :不探测 1：探测
    # theta 取值 [0-360)
    global is_rotation
    rotation_direction = 0 # 0:不自转 1:逆时针 2:顺时针
    # if(Is_detecting == 0):
        # 计算运动方向
    target_theta=atan2((Cur_y-y),(x-Cur_x)) # 计算结果在-pi到pi之间
    Cur_theta=Cur_theta%360
    target_theta += Cur_theta * (pi / 180) # 加上偏移角度
    if target_theta<0:
        target_theta += 2 * pi
    target_theta=(target_theta)%(2*pi) # 计算结果在0到2pi之间
    # 计算自转方向
    theta = theta % 360 # 归一化到0-360之间
    Cur_theta = Cur_theta % 360 # 归一化到0-360之间
    angle_diff = theta - Cur_theta # 计算目标角度与当前角度的差值
    if angle_diff > 180:
        angle_diff -= 360
    elif angle_diff < -180:
        angle_diff += 360
    if is_rotation == False and abs(angle_diff) > 3: # 如果当前没有自转且角度差大于3度，则开始自转
        if angle_diff > 0:
            rotation_direction = 2
        elif angle_diff < 0:
            rotation_direction = 1
        is_rotation = True
    elif is_rotation == True and abs(angle_diff) > 2: # 如果当前正在自转且角度差小于2度，则停止自转
        if angle_diff > 0:
            rotation_direction = 2
        elif angle_diff < 0:
            rotation_direction = 1
    else:
        is_rotation = False
    # 发送数据给下位机
    target_theta_str = "{:.2f}".format(target_theta)  # 使用format函数保留两位小数
    instruction = f'BM{target_theta_str}{str(speed).zfill(3)}{str(Is_detecting).zfill(1)}{str(rotation_direction).zfill(1)}Z'
    ser.write(instruction.encode('utf-8'))
    print("执行指令："+instruction)
    return abs(angle_diff)
    # elif(Is_detecting == 1):
    #     instruction = f'BMTTTTTTT{str(Is_detecting).zfill(1)}{str(direction).zfill(1)}Z'
    #     ser.write(instruction.encode('utf-8'))
    # print(instruction)

def testrun():
    robot_sendgoal(0,0,0,1,1,0,1,0)
#=======快速运动到=======
def robot_sendgoal_fast(Cur_x, Cur_y, Cur_theta, x, y, theta, speed, Is_detecting): # Is_detecting 0 :不探测 1：探测
    # theta 取值 [0-360)
    global is_rotation
    rotation_direction = 0 # 0:不自转 1:逆时针 2:顺时针
    # if(Is_detecting == 0):
        # 计算运动方向
    target_theta=atan2((Cur_y-y),(x-Cur_x)) # 计算结果在-pi到pi之间
    target_theta += Cur_theta * (pi / 180) # 加上偏移角度
    if target_theta<0:
        target_theta += 2 * pi
    target_theta=(target_theta)%(2*pi) # 计算结果在0到2pi之间
    # 计算自转方向
    theta = theta % 360 # 归一化到0-360之间
    Cur_theta = Cur_theta % 360 # 归一化到0-360之间
    angle_diff = theta - Cur_theta # 计算目标角度与当前角度的差值
    if angle_diff > 180:
        angle_diff -= 360
    elif angle_diff < -180:
        angle_diff += 360
    if is_rotation == False and abs(angle_diff) > 3: # 如果当前没有自转且角度差大于3度，则开始自转
        if angle_diff > 0:
            rotation_direction = 2
        elif angle_diff < 0:
            rotation_direction = 1
        is_rotation = True
    elif is_rotation == True and abs(angle_diff) > 2: # 如果当前正在自转且角度差小于2度，则停止自转
        if angle_diff > 0:
            rotation_direction = 2
        elif angle_diff < 0:
            rotation_direction = 1
    else:
        is_rotation = False
    # 发送数据给下位机
    target_theta_str = "{:.2f}".format(target_theta)  # 使用format函数保留两位小数
    instruction = f'BF{target_theta_str}{str(speed).zfill(3)}{str(Is_detecting).zfill(1)}{str(rotation_direction).zfill(1)}Z'
    ser.write(instruction.encode('utf-8'))
    return abs(angle_diff)
    # elif(Is_detecting == 1):
    #     instruction = f'BMTTTTTTT{str(Is_detecting).zfill(1)}{str(direction).zfill(1)}Z'
    #     ser.write(instruction.encode('utf-8'))
    # print(instruction)              
#=======校正角度=======
def robot_posecorrect(times):
    instruction = f'BCTTTTTTTTTZ'
    ser.write(instruction.encode('utf-8'))        
    time.sleep(times)
    robot_stop()
    #print('前进结束\n')
#=======后退=======
def robot_poseback(times):  
    instruction = f'BHTTTTTTTTTZ'   
    ser.write(instruction.encode('utf-8'))
    time.sleep(times)
    robot_stop()
    print('后退结束\n')

def robot_posestright(times):  
    instruction = f'BCTTTTTTTTTZ'   
    ser.write(instruction.encode('utf-8'))
    time.sleep(times)
    robot_stop()
    print('前进结束\n')

#=======探测=======
def read_ok(timeout=15):
    """
    等待下位机返回 ok 信号，增加超时机制，解决阻塞问题
    """
    start_time = time.time()
    print("⏳ 等待 STM32 反馈 'ok'...")
    while time.time() - start_time < timeout:
        if ser.in_waiting > 0:
            try:
                # 使用 strip() 去除换行符和空格，增加鲁棒性
                data = ser.readline().decode('utf-8', errors='ignore').strip()
                if data == 'ok':
                    print("✅ 收到 STM32 反馈: ok")
                    return True
            except Exception as e:
                print(f"读取串口出错: {e}")
        time.sleep(0.01) # 释放 CPU
    
    print(f"❌ 等待 'ok' 信号超时 ({timeout}s)")
    return False    
    
def robot_detect(floor, flag): #探测不同层数 falg 0:不延时 1:延时
    instruction = f'BD{str(floor).zfill(1)}{str(flag).zfill(1)}TTTTTTTZ'
    ser.write(instruction.encode('utf-8'))
    
    
def robot_stop():
    ser.write('BSTTTTTTTTTZ'.encode('utf-8'))
    print('stop\n')
    #print('成功停止\n')


def robot_ready_put(flag): #步进电机flag：0:不延时 1:延时
    instruction = f'BR{str(flag).zfill(1)}TTTTTTTTZ'
    ser.write(instruction.encode('utf-8'))
    read_ok()
    #print('自转结束\n')

def robot_zhixing_lanya():
    instruction = f'BM1.5710000Z' 
    ser.write(instruction.encode('utf-8'))
    print("执行指令：BM1.5710000Z")

def robot_turn(angle, speed, direction): #  angle: 旋转角度 (0-360)
    # direction: 0:右转 1:左转
    angle=(angle/360)*2*pi
    angle = "{:.2f}".format(angle)  # 使用format函数保留两位小数
    instruction = f'BG{angle}{str(speed).zfill(3)}{str(direction).zfill(1)}TZ'
    ser.write(instruction.encode('utf-8'))
    print('自转结束\n')

def grab_item_shelf_A(go_pose_accurate_func, position_index, layer, points_goods, points_ready):
    """
    抓取A货架物品的流程（基于坐标点运动）
    :param go_pose_accurate_func: 传入用于精准移动的函数
    :param position_index: 物品在层中的位号 (1-7)
    :param layer: 物品所在的层数 (1-3)
    :param points_goods: 商品点坐标列表
    :param points_ready: 准备点坐标列表
    """
    print(f"🚀 开始抓取A货架任务: 第{layer}层, 第{position_index}位")
    target_theta = 270 # A货架朝向
    
    # 1. 运动到准备点
    ready_point = points_ready[position_index - 1]
    print(f"步骤1: 运动到准备点 {ready_point}...")
    go_pose_accurate_func(ready_point, target_theta, 0)
    time.sleep(0.5)
    
    # 2. 控制步进电机运动到对应层数并调整机械臂
    print(f"步骤2: 步进电机上升到第 {layer} 层并调整机械臂姿态...")
    robot_detect(layer, 1)
 
    if not arm_ready_grab():
        return False
    time.sleep(1)
    
    # 3. 运动到商品点
    grab_point = points_goods[position_index - 1]
    print(f"步骤3: 运动到商品点 {grab_point}...")
    go_pose_accurate_func(grab_point, target_theta, 0)
    time.sleep(0.5)
    
    # 4. 爪子收缩抓取并抬起手腕
    print("步骤4: 执行抓取并抬起手腕...")
    global arm
    if arm:
        arm.move_joint('gripper', 75)
        time.sleep(1)
        print("步骤4.1: 抬起手腕 (wrist_flex -> -40)...")
        arm.move_joint('wrist_flex', -60
                       )
        time.sleep(0.5)
    
    # 5. 返回准备点
    print(f"步骤5: 返回准备点 {ready_point}...")
    go_pose_accurate_func(ready_point, target_theta, 0)
    
    print("✅ A货架抓取流程完毕")
    return True

def grab_item_shelf_B(go_pose_accurate_func, position_index, layer, points_goods, points_ready):
    """
    抓取B货架物品的流程（基于坐标点运动）
    :param go_pose_accurate_func: 传入用于精准移动的函数
    :param position_index: 物品在层中的位号 (1-7)
    :param layer: 物品所在的层数 (1-3)
    :param points_goods: 商品点坐标列表
    :param points_ready: 准备点坐标列表
    """
    print(f"🚀 开始抓取B货架任务: 第{layer}层, 第{position_index}位")
    target_theta = 90 # B货架朝向
    
    # 1. 运动到准备点
    ready_point = points_ready[position_index - 1]
    print(f"步骤1: 运动到准备点 {ready_point}...")
    go_pose_accurate_func(ready_point, target_theta, 0)
    time.sleep(0.5)
    
    # 2. 控制步进电机运动到对应层数并调整机械臂
    print(f"步骤2: 步进电机上升到第 {layer} 层并调整机械臂姿态...")
    robot_detect(layer, 1)

    if not arm_ready_grab():
        return False
    time.sleep(1)
    
    # 3. 运动到商品点
    grab_point = points_goods[position_index - 1]
    print(f"步骤3: 运动到商品点 {grab_point}...")
    go_pose_accurate_func(grab_point, target_theta, 0)
    time.sleep(0.5)
    
    # 4. 爪子收缩抓取并抬起手腕
    print("步骤4: 执行抓取并抬起手腕...")
    global arm
    if arm:
        arm.move_joint('gripper', 75)
        time.sleep(1)
        print("步骤4.1: 抬起手腕 (wrist_flex -> -40)...")
        arm.move_joint('wrist_flex', -60)
        time.sleep(0.5)
    
    # 5. 返回准备点
    print(f"步骤5: 返回准备点 {ready_point}...")
    go_pose_accurate_func(ready_point, target_theta, 0)
    
    print("✅ B货架抓取流程完毕")
    return True

def restock_shelf_A(go_pose_accurate_func, source_index, source_layer, target_index, points_goods, points_ready, points_restock, points_restock_ready):
    """
    货架A补货流程
    :param go_pose_accurate_func: 移动执行函数
    :param source_index: 补货商品初始位号 (1-7)
    :param source_layer: 补货商品初始层数 (1-3)
    :param target_index: 目标补货位号 (1-5, 位于第三层)
    """
    print(f"📦 开始A货架补货: 从{source_layer}层{source_index}位 -> 抓取并补到3层{target_index}位")
    target_theta = 270

    # 1. 在此货架抓取一个物品
    if not grab_item_shelf_A(go_pose_accurate_func, source_index, source_layer, points_goods, points_ready):
        print("❌ 补货抓取阶段失败")
        return False

    # 2. 前往补货点准备位置
    print(f"步骤2: 前往A货架补货准备点 {points_restock_ready[target_index-1]}...")
    go_pose_accurate_func(points_restock_ready[target_index-1], target_theta, 0)
    
    # 3. 升降到第三层
    print("步骤3: 步进电机上升到第 3 层...")
    robot_detect(3, 1)
    time.sleep(2)

    # 4. 前往补货点商品位置
    print(f"步骤4: 运动到补货点 {points_restock[target_index-1]}...")
    go_pose_accurate_func(points_restock[target_index-1], target_theta, 0)
    time.sleep(0.5)

    # 5. 将手腕摆平并松开爪子
    print("步骤5: 摆平手腕并松开爪子...")
    global arm
    if arm:
        arm.move_joint('wrist_flex', -90) # 摆平手腕
        time.sleep(1)
        arm.move_joint('gripper', 27) # 松开爪子到27度
        time.sleep(1)
    
    # 6. 回退到准备点
    print("步骤6: 返回补货准备点...")
    go_pose_accurate_func(points_restock_ready[target_index-1], target_theta, 0)
    
    print("✅ A货架补货任务完成")
    return True

def restock_shelf_B(go_pose_accurate_func, source_index, source_layer, target_index, points_goods, points_ready, points_restock, points_restock_ready):
    """
    货架B补货流程
    :param go_pose_accurate_func: 移动执行函数
    :param source_index: 补货商品初始位号 (1-7)
    :param source_layer: 补货商品初始层数 (1-3)
    :param target_index: 目标补货位号 (1-5, 位于第三层)
    """
    print(f"📦 开始B货架补货: 从{source_layer}层{source_index}位 -> 抓取并补到3层{target_index}位")
    target_theta = 90

    # 1. 在此货架抓取一个物品
    if not grab_item_shelf_B(go_pose_accurate_func, source_index, source_layer, points_goods, points_ready):
        print("❌ 补货抓取阶段失败")
        return False

    # 2. 前往补货点准备位置
    print(f"步骤2: 前往B货架补货准备点 {points_restock_ready[target_index-1]}...")
    go_pose_accurate_func(points_restock_ready[target_index-1], target_theta, 0)
    
    # 3. 升降到第三层
    print("步骤3: 步进电机上升到第 3 层...")
    robot_detect(3, 1)
    time.sleep(2)

    # 4. 前往补货点商品位置
    print(f"步骤4: 运动到补货点 {points_restock[target_index-1]}...")
    go_pose_accurate_func(points_restock[target_index-1], target_theta, 0)
    time.sleep(0.5)

    # 5. 将手腕摆平并松开爪子
    print("步骤5: 摆平手腕并松开爪子...")
    global arm
    if arm:
        arm.move_joint('wrist_flex', -90) # 摆平手腕
        time.sleep(1)
        arm.move_joint('gripper', 27) # 松开爪子到27度
        time.sleep(1)
    
    # 6. 回退到准备点
    print("步骤6: 返回补货准备点...")
    go_pose_accurate_func(points_restock_ready[target_index-1], target_theta, 0)
    
    print("✅ B货架补货任务完成")
    return True


def arm_ready_grab():
    """
    准备抓取物品的函数，控制机械臂到指定姿态。
    """
    global arm
    if arm is None:
        print("机械臂未连接，无法执行准备抓取操作。")
        return False

    print("机械臂：正在准备抓取姿态...")
    
    joint_positions = {
        'shoulder_lift': -84.8,
        'shoulder_pan': -2.5,
        'elbow_flex': 97.4,
        'wrist_flex': -91,
        'wrist_roll': -2.5,
        'gripper': 27.7
    }
    
    current_angles = arm.read_angles()
    
    for joint_name, target_angle in joint_positions.items():
        if joint_name in current_angles:
            current_angle = current_angles[joint_name]
            if abs(current_angle - target_angle) > 1:
                print(f"移动关节 {joint_name}: {current_angle:.1f}° -> {target_angle:.1f}°")
                arm.move_joint(joint_name, target_angle)
                time.sleep(0.5) # 增加延迟以确保机械臂有足够时间移动
            else:
                print(f"关节 {joint_name} 角度接近目标 ({target_angle:.1f}°)，跳过移动。")
        else:
            print(f"警告: 未知关节 {joint_name}，无法控制。")

    print("机械臂：准备抓取姿态完成。")
    return True

def arm_ready_photo():
    """
    准备拍照的函数，控制机械臂到指定姿态。
    """
    global arm
    if arm is None:
        print("机械臂未连接，无法执行准备拍照操作。")
        return False

    print("机械臂：正在准备拍照姿态...")
    
    joint_positions = {
        'shoulder_pan': -93.5,
        'shoulder_lift': 62.2,
        'elbow_flex': 80,
        'wrist_flex': -90,
        'wrist_roll': -2.5,
        'gripper': 27.7
    }
    
    current_angles = arm.read_angles()
    
    for joint_name, target_angle in joint_positions.items():
        if joint_name in current_angles:
            current_angle = current_angles[joint_name]
            if abs(current_angle - target_angle) > 1:
                print(f"移动关节 {joint_name}: {current_angle:.1f}° -> {target_angle:.1f}°")
                arm.move_joint(joint_name, target_angle)
                time.sleep(0.5) # 增加延迟以确保机械臂有足够时间移动
            else:
                print(f"关节 {joint_name} 角度接近目标 ({target_angle:.1f}°)，跳过移动。")
        else:
            print(f"警告: 未知关节 {joint_name}，无法控制。")

    print("机械臂：准备拍照姿态完成。")
    return True

def arm_ready_shopping_list():
    """
    准备拍购物清单的函数，控制机械臂到指定姿态。
    """
    global arm
    if arm is None:
        print("机械臂未连接，无法执行准备拍购物清单操作。")
        return False

    print("机械臂：正在切换至拍购物清单姿态...")
    
    joint_positions = {
        'shoulder_pan': -2.1,
        'elbow_flex': -79,
        'shoulder_lift': 33,
        'wrist_flex': -88,
        'wrist_roll': -2.8,
        'gripper': 8.2
    }
    
    current_angles = arm.read_angles()
    
    for joint_name, target_angle in joint_positions.items():
        if joint_name in current_angles:
            current_angle = current_angles[joint_name]
            if abs(current_angle - target_angle) > 0.5: # 提高精度判断
                print(f"移动关节 {joint_name}: {current_angle:.1f}° -> {target_angle:.1f}°")
                arm.move_joint(joint_name, target_angle)
            else:
                print(f"关节 {joint_name} 角度已到位 ({target_angle:.1f}°)。")
        else:
            print(f"警告: 未知关节 {joint_name}，尝试直接控制。")
            arm.move_joint(joint_name, target_angle)
            time.sleep(0.5)

    print("机械臂：拍购物清单姿态准备就绪。")
    return True
   

