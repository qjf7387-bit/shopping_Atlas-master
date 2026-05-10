# arm101_simple.py
from lerobot.robots.so_follower import SOFollower
from lerobot.robots.so_follower.config_so_follower import SOFollowerRobotConfig
import time

class ARM101:
    """ARM101 机械臂基础控制类（最简版）"""
    
    def __init__(self, port="COM3", robot_id="my_follower_arm"):
        self.config = SOFollowerRobotConfig(port=port, id=robot_id)
        self.robot = SOFollower(self.config)
        self.joint_names = ["shoulder_pan", "shoulder_lift", "elbow_flex", 
                           "wrist_flex", "wrist_roll", "gripper"]
        self.connected = False
        
    def connect(self):
        """连接机械臂"""
        try:
            self.robot.connect()
            self.connected = True
            print("✅ 机械臂连接成功")
            return True
        except Exception as e:
            print(f"❌ 连接失败: {e}")
            return False
        
    def disconnect(self):
        """断开连接"""
        if self.connected:
            self.robot.disconnect()
            self.connected = False
            print("🔌 机械臂已断开")
    
    def read_angles(self):
        """读取所有关节角度"""
        obs = self.robot.get_observation()
        angles = {}
        for name in self.joint_names:
            angles[name] = obs[f"{name}.pos"]
        return angles
    
    def print_angles(self):
        """打印当前角度"""
        angles = self.read_angles()
        print("\n📊 当前关节角度:")
        for name in self.joint_names:
            print(f"  {name:15}: {angles[name]:6.1f}°")
    
    def move_joint(self, joint_name, target_angle, wait=True):
        """移动单个关节"""
        # 读取当前位置
        current = self.read_angles()
        
        # 构建动作（必须包含所有关节）
        action = {}
        for name in self.joint_names:
            if name == joint_name:
                action[f"{name}.pos"] = target_angle
            else:
                action[f"{name}.pos"] = current[name]
        
        # 显示信息
        print(f"\n🔄 {joint_name}: {current[joint_name]:.1f}° -> {target_angle:.1f}°")
        
        # 发送指令
        self.robot.send_action(action)
        
        if wait:
            time.sleep(2)
            new = self.read_angles()[joint_name]
            print(f"  现在: {new:.1f}°")
    
    def go_home(self):
        """回到中位（所有关节归中，夹爪30°）"""
        print("\n🏠 回到中位")
        # 依次移动每个关节到中位
        self.move_joint('shoulder_pan', 0)
        self.move_joint('shoulder_lift', 0)
        self.move_joint('elbow_flex', 0)
        self.move_joint('wrist_flex', 0)
        self.move_joint('wrist_roll', 0)
        self.move_joint('gripper', 0)


def main():
    print("=" * 50)
    print("ARM101 最简控制程序")
    print("=" * 50)
    
    arm = ARM101(port="COM3", robot_id="my_follower_arm")
    
    try:
        if not arm.connect():
            return
        
        while True:
            print("\n" + "-" * 30)
            print("1. 读取角度")
            print("2. 回家")
            print("3. 控制夹爪")
            print("4. 控制底座")
            print("5. 控制肩部")
            print("6. 控制肘部")
            print("0. 退出")
            print("-" * 30)
            
            choice = input("请选择: ").strip()
            
            if choice == '1':
                arm.print_angles()
            elif choice == '2':
                arm.go_home()
            elif choice == '3':
                angle = float(input("夹爪角度(0-60): "))
                arm.move_joint('gripper', angle)
            elif choice == '4':
                angle = float(input("底座角度(-180~180): "))
                arm.move_joint('shoulder_pan', angle)
            elif choice == '5':
                angle = float(input("肩部角度(-90~90): "))
                arm.move_joint('shoulder_lift', angle)
            elif choice == '6':
                angle = float(input("肘部角度(-135~135): "))
                arm.move_joint('elbow_flex', angle)
            elif choice == '0':
                break
    
    finally:
        arm.disconnect()


if __name__ == "__main__":
    main()