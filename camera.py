import cv2

index = 0
while True:
    cap = cv2.VideoCapture(index)
    if cap.isOpened():
        print(f"摄像头 {index} 打开成功，请看画面，按 q 换下一个")
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            cv2.imshow(f"Camera {index}", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        cap.release()
        cv2.destroyAllWindows()
    else:
        print(f"摄像头 {index} 不存在")
    index += 1
    if index > 5:  # 最多查5个
        break
    