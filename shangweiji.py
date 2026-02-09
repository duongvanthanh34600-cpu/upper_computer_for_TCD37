import serial
import time
import re

# ================= 配置参数 =================
SERIAL_PORT = 'COM6'  # 请修改为你的实际端口
BAUD_RATE = 921600  # 对应 main.c 的 uart_init(921600)
TIMEOUT = 1

PRESSURE_THRESHOLD_N = 50  # 压力阈值
RAW_TO_NEWTON_SCALE = 0.00765  # 比例系数


# ===========================================

def send_command(ser, cmd_head, padding_bytes=0):
    """
    发送指令，自动处理 \r\n 和 填充字节
    :param cmd_head: 指令头，如 b'MP'
    :param padding_bytes: 需要填充的中间字节数 (0 或 4)
    """
    try:
        # 构造完整指令：头 + 填充 + 结尾
        full_cmd = cmd_head + (b'\x00' * padding_bytes) + b'\r\n'

        ser.write(full_cmd)
        print(f"[发送] Hex: {full_cmd.hex()} | 原文: {cmd_head.decode()} (含{padding_bytes}字节填充)")
    except Exception as e:
        print(f"发送错误: {e}")


def main():
    ser = None
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=TIMEOUT)
        print(f"串口 {SERIAL_PORT} 已连接")

        # 给一点时间让串口稳定
        time.sleep(0.1)

        # ---------------------------------------------------------
        # 1. 发送 MP 启动指令 (关键修改：增加4字节填充)
        # ---------------------------------------------------------
        # 根据 main.c line 247 的逻辑，MP 指令实际上需要 8 字节长
        print("正在启动电机 (MP模式)...")
        send_command(ser, b'MP', padding_bytes=4)

        # 2. 循环监控
        while True:
            if ser.in_waiting:
                try:
                    # 读取并解码，忽略解码错误
                    line = ser.readline().decode('utf-8', errors='ignore').strip()
                except:
                    continue

                if not line:
                    continue

                # 打印原始数据，方便调试
                # print(f"Rx: {line}")

                # 解析压力值: "FS95 temp2_Get = 1234, "
                if "FS95 temp2_Get" in line:
                    match = re.search(r"temp2_Get\s*=\s*(\d+)", line)
                    if match:
                        raw_val = int(match.group(1))
                        pressure = raw_val * RAW_TO_NEWTON_SCALE
                        print(f"当前压力: {pressure:.2f} N (Raw: {raw_val})")

                        # 触发阈值停止
                        if pressure >= PRESSURE_THRESHOLD_N:
                            print(f"!!! 达到阈值 {pressure}N，发送急停 !!!")

                            # SP 指令在 main.c line 187 中处理逻辑不同
                            # 它只读了紧跟的2个字节，所以不需要填充，直接发 SP\r\n
                            send_command(ser, b'\x53\x80', padding_bytes=0)

                            # 防止指令连发，稍作暂停
                            time.sleep(0.5)
                            break

    except KeyboardInterrupt:
        print("\n用户中断，尝试停止...")
        if ser and ser.is_open:
            send_command(ser, b'\x53\x80', padding_bytes=0)
    finally:
        if ser and ser.is_open:
            ser.close()
            print("串口已关闭")


if __name__ == "__main__":
    main()